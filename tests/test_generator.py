import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from nixos_configurator.check import parse_errors  # noqa: E402
from nixos_configurator.generator import (  # noqa: E402
    MARKER,
    PrefsError,
    apply_command,
    generate,
    merge_defaults,
    write_files,
)
from nixos_configurator.options import ALL_FIELDS, CATALOG, pkg_key  # noqa: E402

HAS_NIX = shutil.which("nix-instantiate") is not None


def files_dict(prefs):
    return {f.path: f.content for f in generate(prefs)}


def write_tree(prefs, root):
    for f in generate(prefs):
        target = Path(root) / f.path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(f.content, encoding="utf-8")


@unittest.skipUnless(HAS_NIX, "nix-instantiate ontbreekt")
class SyntaxTests(unittest.TestCase):
    def assert_parses(self, prefs):
        with tempfile.TemporaryDirectory() as td:
            write_tree(prefs, td)
            self.assertEqual(parse_errors(Path(td)), [])

    def test_defaults(self):
        self.assert_parses({})

    def test_every_choice_value(self):
        for f in ALL_FIELDS:
            if f.kind != "choice":
                continue
            for value, _label in f.choices:
                with self.subTest(field=f.key, value=value):
                    self.assert_parses({f.key: value})

    def test_everything_on(self):
        prefs = {f.key: True for f in ALL_FIELDS if f.kind == "bool"}
        prefs.update(
            gpu="nvidia",
            desktop="hyprland",
            bootloader="grub-bios",
            user_shell="zsh",
            regional_locale="en_GB.UTF-8",
            extra_packages="blender, python3Packages.requests",
            extra_users=[{"name": "kind", "description": "Kind", "shell": "fish"}],
        )
        self.assert_parses(prefs)

    def test_flake_off(self):
        self.assert_parses({"flake": False})

    def test_nasty_free_text_is_escaped_and_parses(self):
        nasty = 'Jan "de" ${builtins.readFile "/etc/shadow"} \\ \n regel'
        prefs = {"user_fullname": nasty}
        self.assert_parses(prefs)
        users = files_dict(prefs)["modules/users.nix"]
        self.assertIn("\\${builtins", users)
        self.assertNotIn(' ${builtins', users)


class ContentTests(unittest.TestCase):
    def test_flake_toggle(self):
        self.assertIn("flake.nix", files_dict({"flake": True}))
        self.assertNotIn("flake.nix", files_dict({"flake": False}))
        self.assertIn('nixosConfigurations."mijnpc"', files_dict({"hostname": "mijnpc"})["flake.nix"])

    def test_empty_modules_are_skipped(self):
        prefs = {"desktop": "none", "zram": False, "bluetooth": False, "audio": False}
        names = files_dict(prefs)
        self.assertNotIn("modules/desktop.nix", names)
        self.assertNotIn("modules/hardware.nix", names)
        self.assertNotIn("./modules/desktop.nix", names["configuration.nix"])

    def test_unfree_enabled_automatically(self):
        nix = files_dict({"pkg.steam": True})["modules/nix.nix"]
        self.assertIn("allowUnfree = true", nix)
        self.assertIn("steam", nix)
        self.assertNotIn("allowUnfree", files_dict({"auto_gc": True}).get("modules/nix.nix", ""))

    def test_groups_follow_services(self):
        users = files_dict({"docker": True, "libvirt": True, "networkmanager": True})["modules/users.nix"]
        for group in ("wheel", "networkmanager", "docker", "libvirtd"):
            self.assertIn(f'"{group}"', users)

    def test_programs_vs_packages(self):
        packages = files_dict({"pkg.firefox": True, "pkg.vlc": True, "pkg.steam": True})["modules/packages.nix"]
        self.assertIn("programs.firefox.enable = true;", packages)
        self.assertIn("programs.steam.enable = true;", packages)
        self.assertIn("  vlc", packages)
        self.assertNotIn("  firefox\n", packages)

    def test_custom_is_last_import(self):
        imports = files_dict({})["configuration.nix"]
        self.assertLess(imports.index("./hardware-configuration.nix"), imports.index("./custom.nix"))
        self.assertGreater(imports.index("./custom.nix"), imports.index("./modules/nix.nix"))

    def test_regional_locale(self):
        locale = files_dict({"regional_locale": "en_GB.UTF-8"})["modules/locale.nix"]
        self.assertIn('LC_TIME = "en_GB.UTF-8";', locale)
        self.assertNotIn("extraLocaleSettings", files_dict({})["modules/locale.nix"])

    def test_apply_command(self):
        self.assertEqual(
            apply_command(Path("/home/x/cfg"), {"hostname": "pc"}),
            "sudo nixos-rebuild switch --flake '/home/x/cfg#pc'",
        )
        self.assertIn("-I", apply_command(Path("/c"), {"flake": False}))

    def test_every_catalog_package_has_a_switch(self):
        keys = {f.key for f in ALL_FIELDS}
        for _c, pkgs in CATALOG:
            for pk in pkgs:
                self.assertIn(pkg_key(pk.attr), keys)


class ValidationTests(unittest.TestCase):
    def assert_rejected(self, prefs, fragment):
        with self.assertRaises(PrefsError) as ctx:
            generate(prefs)
        self.assertTrue(any(fragment in e for e in ctx.exception.errors), ctx.exception.errors)

    def test_hostname(self):
        self.assert_rejected({"hostname": 'a"; evil'}, "Computernaam")
        self.assert_rejected({"hostname": "-x"}, "Computernaam")

    def test_username(self):
        self.assert_rejected({"user_name": 'root" = {};'}, "Gebruikersnaam")
        self.assert_rejected({"user_name": ""}, "Gebruikersnaam")

    def test_duplicate_users(self):
        self.assert_rejected({"user_name": "jan", "extra_users": [{"name": "jan"}]}, "dubbel")

    def test_extra_packages(self):
        self.assert_rejected({"extra_packages": 'foo" bar'}, "geen geldige pakketnaam")
        self.assert_rejected({"extra_packages": "with"}, "geen geldige pakketnaam")
        self.assert_rejected({"extra_packages": "a;b"}, "geen geldige pakketnaam")

    def test_choice_and_types(self):
        self.assert_rejected({"desktop": "windowmaker"}, "onbekende keuze")
        self.assert_rejected({"docker": "ja"}, "aan of uit")

    def test_branch_and_version(self):
        self.assert_rejected({"nixpkgs_branch": "x\"y"}, "Nixpkgs-tak")
        self.assert_rejected({"state_version": "abc"}, "Installatieversie")

    def test_unknown_keys_are_ignored_by_merge(self):
        self.assertNotIn("bogus", merge_defaults({"bogus": 1}))


class WriteTests(unittest.TestCase):
    def setUp(self):
        self._td = tempfile.TemporaryDirectory()
        self.out = Path(self._td.name) / "cfg"
        self.hw = Path(self._td.name) / "hw.nix"
        self.hw.write_text("{ }\n")

    def tearDown(self):
        self._td.cleanup()

    def write(self, prefs=None):
        return write_files(generate(prefs), self.out, prefs or {}, hardware_source=self.hw)

    def test_custom_nix_is_never_overwritten(self):
        self.write()
        custom = self.out / "custom.nix"
        custom.write_text("# mijn eigen spullen\n{ }: { }\n")
        report = self.write()
        self.assertIn("custom.nix", report.kept)
        self.assertEqual(custom.read_text(), "# mijn eigen spullen\n{ }: { }\n")

    def test_second_write_changes_nothing(self):
        self.write()
        report = self.write()
        self.assertEqual(report.changed, [])
        self.assertIn("configuration.nix", report.unchanged)

    def test_stale_generated_modules_are_removed_but_user_files_stay(self):
        self.write({"desktop": "gnome"})
        self.assertTrue((self.out / "modules" / "desktop.nix").exists())
        (self.out / "modules" / "mijn.nix").write_text("{ }: { }\n")
        report = self.write({"desktop": "none"})
        self.assertIn("modules/desktop.nix", report.removed)
        self.assertFalse((self.out / "modules" / "desktop.nix").exists())
        self.assertTrue((self.out / "modules" / "mijn.nix").exists())

    def test_hardware_config_copied_once(self):
        self.write()
        self.assertEqual((self.out / "hardware-configuration.nix").read_text(), "{ }\n")
        (self.out / "hardware-configuration.nix").write_text("# aangepast\n")
        self.write()
        self.assertEqual((self.out / "hardware-configuration.nix").read_text(), "# aangepast\n")

    def test_missing_hardware_config_warns(self):
        self.hw.unlink()
        report = self.write()
        self.assertTrue(any("hardware-configuration.nix" in w for w in report.warnings))

    def test_manifest_roundtrip(self):
        self.write({"hostname": "terugles"})
        self.assertIn("terugles", (self.out / ".nixos-configurator.json").read_text())

    def test_managed_files_carry_marker(self):
        self.write()
        for path in (self.out / "modules").glob("*.nix"):
            self.assertIn(MARKER, path.read_text())


class CliTests(unittest.TestCase):
    def run_cli(self, *args):
        return subprocess.run(
            [sys.executable, "-m", "nixos_configurator", *args],
            cwd=Path(__file__).resolve().parent.parent,
            capture_output=True,
            text=True,
        )

    def test_defaults_and_stdout(self):
        self.assertEqual(self.run_cli("defaults").returncode, 0)
        proc = self.run_cli("generate", "--stdout")
        self.assertEqual(proc.returncode, 0)
        self.assertIn("===== configuration.nix =====", proc.stdout)

    def test_invalid_prefs_exit_code(self):
        with tempfile.TemporaryDirectory() as td:
            prefs = Path(td) / "p.json"
            prefs.write_text('{"hostname": "bad name"}')
            proc = self.run_cli("generate", "--prefs", str(prefs), "--stdout")
            self.assertEqual(proc.returncode, 2)
            self.assertIn("Computernaam", proc.stderr)


if __name__ == "__main__":
    unittest.main()
