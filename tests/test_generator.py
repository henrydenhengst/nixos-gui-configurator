import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from nixos_configurator import docs  # noqa: E402
from nixos_configurator.check import parse_errors  # noqa: E402
from nixos_configurator.generator import (  # noqa: E402
    MARKER,
    PrefsError,
    apply_command,
    generate,
    merge_defaults,
    next_steps,
    write_files,
)
from nixos_configurator.options import ALL_FIELDS, CATALOG, TOOL_SETS, pkg_key  # noqa: E402

HAS_NIX = shutil.which("nix-instantiate") is not None
ROOT = Path(__file__).resolve().parent.parent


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
            dotfiles_tool="home-manager",
            dotfiles_repo="https://github.com/jij/dotfiles",
            bootloader="grub-bios",
            user_shell="zsh",
            regional_locale="en_GB.UTF-8",
            extra_packages="blender, python3Packages.requests",
            extra_users=[{"name": "kind", "description": "Kind", "shell": "fish"}],
        )
        self.assert_parses(prefs)

    def test_flake_off(self):
        self.assert_parses({"flake": False})

    def test_niri_with_everything(self):
        prefs = {f.key: True for f in ALL_FIELDS if f.kind == "bool"}
        prefs.update(desktop="niri", dotfiles_tool="home-manager", dotfiles_repo="git@github.com:jij/dotfiles.git")
        self.assert_parses(prefs)

    def test_each_dotfile_tool_with_and_without_repo(self):
        for tool in ("none", "home-manager", "chezmoi", "yadm", "stow"):
            for repo in ("", "https://codeberg.org/jij/dotfiles.git"):
                with self.subTest(tool=tool, repo=repo):
                    self.assert_parses({"dotfiles_tool": tool, "dotfiles_repo": repo})

    def test_every_tool_set_parses(self):
        for key, *_rest in TOOL_SETS:
            with self.subTest(key=key):
                self.assert_parses({key: True})

    def test_auto_upgrade_parses(self):
        self.assert_parses({"auto_upgrade": True, "auto_upgrade_reboot": True, "auto_upgrade_when": "04:40"})
        self.assert_parses({"auto_upgrade": True, "dotfiles_tool": "home-manager"})

    def test_home_manager_on_unstable(self):
        self.assert_parses({"dotfiles_tool": "home-manager", "nixpkgs_branch": "nixos-unstable"})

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

    def test_one_system_packages_per_module(self):
        # Nix weigert dubbele attributen in één bestand.
        for desktop in ("hyprland", "niri"):
            for name, text in files_dict({"desktop": desktop}).items():
                with self.subTest(desktop=desktop, file=name):
                    self.assertLessEqual(text.count("environment.systemPackages ="), 1)

    def test_niri(self):
        nix = files_dict({"desktop": "niri"})["modules/desktop.nix"]
        for needle in ("programs.niri.enable = true;", "alacritty", "xwayland-satellite", "waybar", "fuzzel", "swaylock"):
            self.assertIn(needle, nix)
        self.assertNotIn("kitty", nix)

    def test_hyprland_extras(self):
        nix = files_dict({"desktop": "hyprland", "hypr_uwsm": True})["modules/desktop.nix"]
        for needle in ("programs.hyprland.withUWSM = true;", "programs.hyprlock.enable = true;", "kitty", "waybar"):
            self.assertIn(needle, nix)
        plain = files_dict({"desktop": "hyprland"})["modules/desktop.nix"]
        self.assertNotIn("withUWSM", plain)

    def test_wm_switches_turn_things_off(self):
        off = {k: False for k in ("wm_bar", "wm_launcher", "wm_notifications", "wm_screenshots", "wm_clipboard")}
        nix = files_dict({"desktop": "niri", **off})["modules/desktop.nix"]
        for gone in ("waybar", "fuzzel", "mako", "grim", "wl-clipboard"):
            self.assertNotIn(gone, nix)

    def test_wm_options_ignored_for_other_desktops(self):
        nix = files_dict({"desktop": "gnome"})["modules/desktop.nix"]
        self.assertNotIn("waybar", nix)

    def test_home_manager_files(self):
        files = files_dict({"dotfiles_tool": "home-manager", "hostname": "pc", "user_name": "jan"})
        self.assertIn("home-manager.nixosModules.home-manager", files["flake.nix"])
        self.assertIn("release-26.05", files["flake.nix"])
        self.assertNotIn("dotfiles", files["flake.nix"])
        self.assertIn('home-manager.users."jan" = import ../home.nix;', files["modules/dotfiles.nix"])
        self.assertIn("./modules/dotfiles.nix", files["configuration.nix"])
        self.assertIn("home.stateVersion", files["home.nix"])
        self.assertIn("home-custom.nix", files["home.nix"])
        self.assertIn("home-custom.nix", files)

    def test_home_manager_with_repo(self):
        files = files_dict({"dotfiles_tool": "home-manager", "dotfiles_repo": "git@github.com:jij/dotfiles.git"})
        self.assertIn('url = "git+ssh://git@github.com/jij/dotfiles.git";', files["flake.nix"])
        self.assertIn("flake = false;", files["flake.nix"])
        self.assertIn("specialArgs = { inherit dotfiles; };", files["flake.nix"])
        self.assertIn("{ dotfiles, ... }:", files["modules/dotfiles.nix"])
        self.assertIn("{ dotfiles, ... }:", files["home.nix"])

    def test_home_manager_branch_follows_nixpkgs(self):
        unstable = files_dict({"dotfiles_tool": "home-manager", "nixpkgs_branch": "nixos-unstable"})["flake.nix"]
        self.assertIn("home-manager/master", unstable)
        older = files_dict({"dotfiles_tool": "home-manager", "nixpkgs_branch": "nixos-25.11"})["flake.nix"]
        self.assertIn("home-manager/release-25.11", older)

    def test_no_home_files_without_home_manager(self):
        for tool in ("none", "chezmoi", "yadm", "stow"):
            files = files_dict({"dotfiles_tool": tool})
            self.assertNotIn("home.nix", files)
            self.assertNotIn("home-manager", files["flake.nix"])

    def test_dotfile_tools_install_package_and_explain_first_run(self):
        for tool, command in (("chezmoi", "chezmoi init --apply"), ("yadm", "yadm clone"), ("stow", "stow */")):
            files = files_dict({"dotfiles_tool": tool})
            self.assertIn(f" {tool}", files["modules/dotfiles.nix"])
            steps = " ".join(next_steps({"dotfiles_tool": tool, "dotfiles_repo": "https://x.org/a/b"}))
            self.assertIn(command, steps)
            self.assertIn("https://x.org/a/b", steps)

    def test_next_steps_empty_by_default(self):
        self.assertEqual(next_steps({}), [])

    def test_ai_agents_land_in_packages(self):
        prefs = {"pkg.claude-code": True, "pkg.codex": True, "pkg.nodejs": True, "pkg.uv": True}
        files = files_dict(prefs)
        for name in ("claude-code", "codex", "nodejs", "uv"):
            self.assertIn(f"  {name}\n", files["modules/packages.nix"])
        self.assertIn("claude-code", files["modules/nix.nix"])  # niet-vrij: allowUnfree gaat vanzelf aan
        self.assertIn("allowUnfree = true", files["modules/nix.nix"])
        self.assertTrue(any("claude" in step for step in next_steps(prefs)))

    def test_free_agents_do_not_need_unfree(self):
        nix = files_dict({"pkg.codex": True, "pkg.gemini-cli": True}).get("modules/nix.nix", "")
        self.assertNotIn("allowUnfree", nix)

    def test_ollama_and_open_webui(self):
        both = files_dict({"ollama": True, "open_webui": True})["modules/services.nix"]
        self.assertIn("services.ollama.enable = true;", both)
        self.assertIn("services.open-webui.enable = true;", both)
        only = files_dict({"ollama": True})["modules/services.nix"]
        self.assertNotIn("open-webui", only)
        orphan = files_dict({"open_webui": True}).get("modules/services.nix", "")
        self.assertNotIn("open-webui", orphan)
        self.assertTrue(any("ollama pull" in step for step in next_steps({"ollama": True})))

    def test_tools_module_follows_switches(self):
        files = files_dict({})
        self.assertIn('[ "btop" ]', files["modules/tools.nix"])
        self.assertIn('[ "fd" "fd-find" ]', files["modules/tools.nix"])
        self.assertNotIn("nikto", files["modules/tools.nix"])  # beveiliging staat standaard uit
        self.assertNotIn("nethack", files["modules/tools.nix"])
        self.assertIn("./modules/tools.nix", files["configuration.nix"])
        everything_off = {key: False for key, *_r in TOOL_SETS}
        self.assertNotIn("modules/tools.nix", files_dict(everything_off))

    def test_user_tool_list_is_covered(self):
        wanted = (
            "angband arp-scan arping bastet bat binwalk bsdgames btop calcurse cataclysm-dda crawl dnsenum dnsmap "
            "dnsrecon dnstracer dnswalk dmitry enum4linux exploitdb fierce file feroxbuster ffuf fping foremost fzf "
            "glow greed hashdeep iftop iperf3 jq kitty lsof lynis masscan mc micro moon-buggy ncdu netdiscover "
            "netmask netsniff-ng newsboat ninvaders nload nmap nbtscan nsnake nudoku pandoc radare2 ripgrep rsync "
            "sc-im shellcheck socat steghide strace taskwarrior tcpdump terminator tmux traceroute tree "
            "tty-solitaire wafw00f whatweb whois wget wordgrinder yara netexec nikto"
        ).split()
        everything = files_dict({key: True for key, *_r in TOOL_SETS})["modules/tools.nix"]
        for name in wanted:
            with self.subTest(tool=name):
                self.assertTrue(f'"{name}"' in everything or f'"{name}3"' in everything, name)
        # Debian-namen die in nixpkgs anders heten staan als alternatief of onder een andere naam
        for debian, nixpkgs in (("dnsutils", "dnsutils"), ("fd-find", "fd"), ("openssh-client", "openssh"),
                                ("mtr-tiny", "mtr"), ("hping3", "hping"), ("tshark", "wireshark-cli"),
                                ("searchsploit", "exploitdb"), ("ncat", "ncat"), ("nethack-console", "nethack")):
            with self.subTest(debian=debian):
                self.assertIn(f'"{nixpkgs}"', everything)

    def test_ntfs_and_smartcard(self):
        hw = files_dict({"tools_ntfs_exfat": True, "tools_smartcard": True})["modules/hardware.nix"]
        self.assertIn('boot.supportedFilesystems = [ "ntfs" "exfat" ];', hw)
        self.assertIn("services.pcscd.enable = true;", hw)
        tools = files_dict({"tools_ntfs_exfat": True, "tools_smartcard": True})["modules/tools.nix"]
        for name in ("ntfs3g", "exfatprogs", "pcsc-tools", "opensc"):
            self.assertIn(f'"{name}"', tools)
        plain = files_dict({})["modules/hardware.nix"]
        self.assertNotIn("supportedFilesystems", plain)
        self.assertNotIn("pcscd", plain)

    def test_webcam(self):
        self.assertIn('"v4l-utils"', files_dict({"tools_webcam": True})["modules/tools.nix"])
        self.assertNotIn("v4l-utils", files_dict({})["modules/tools.nix"])

    def test_auto_upgrade(self):
        off = files_dict({})["modules/nix.nix"]
        self.assertNotIn("autoUpgrade", off)
        on = files_dict({"auto_upgrade": True, "hostname": "pc", "user_name": "jan", "output_dir": "~/cfg"})["modules/nix.nix"]
        self.assertIn('flake = "path:/home/jan/cfg#pc";', on)
        self.assertIn('"--no-write-lock-file"', on)
        self.assertIn('dates = "Sun 04:40";', on)
        self.assertIn("allowReboot = false;", on)
        self.assertNotIn("home-manager", on)
        reboot = files_dict({"auto_upgrade": True, "auto_upgrade_reboot": True, "auto_upgrade_when": "04:40"})["modules/nix.nix"]
        self.assertIn("allowReboot = true;", reboot)
        self.assertIn('dates = "04:40";', reboot)
        hm = files_dict({"auto_upgrade": True, "dotfiles_tool": "home-manager"})["modules/nix.nix"]
        self.assertIn('"--update-input" "home-manager"', hm)

    def test_absolute_output_dir_is_kept(self):
        nix = files_dict({"auto_upgrade": True, "output_dir": "/srv/nixos"})["modules/nix.nix"]
        self.assertIn("path:/srv/nixos#", nix)

    def test_browsers_media_and_emulation(self):
        files = files_dict({"pkg.brave": True, "pkg.kodi": True, "pkg.retroarch-free": True})
        for name in ("  brave\n", "  kodi\n", "  retroarch-free\n"):
            self.assertIn(name, files["modules/packages.nix"])
        self.assertIn("programs.firefox.enable = true;", files["modules/packages.nix"])  # firefox staat standaard aan
        self.assertNotIn("allowUnfree", files["modules/nix.nix"])
        full = files_dict({"pkg.retroarch-full": True})
        self.assertIn("allowUnfree = true", full["modules/nix.nix"])

    def test_security_tools_note(self):
        self.assertTrue(any("toestemming" in step for step in next_steps({"tools_security": True})))
        self.assertFalse(any("toestemming" in step for step in next_steps({})))

    def test_every_catalog_package_has_a_switch(self):
        keys = {f.key for f in ALL_FIELDS}
        for _c, pkgs in CATALOG:
            for pk in pkgs:
                self.assertIn(pkg_key(pk.attr), keys)


@unittest.skipUnless(HAS_NIX, "nix-instantiate ontbreekt")
class ToolsEvaluationTests(unittest.TestCase):
    """Laat tools.nix echt evalueren tegen een nagemaakte pkgs."""

    FAKE_PKGS = """{
      goed = { name = "goed"; meta.available = true; };
      onbruikbaar = { name = "onbruikbaar"; meta.available = false; };
      verwijderd = throw "verwijderd uit nixpkgs";
      zonder-meta = { name = "zonder-meta"; };
      nieuw = { name = "nieuw"; meta.available = true; };
    }"""

    def evaluate(self, packages):
        with tempfile.TemporaryDirectory() as td:
            body = "\n".join("    [ " + " ".join(f'"{n}"' for n in group) + " ]" for group in packages)
            module = files_dict({"tools_system": True})["modules/tools.nix"]
            start = module.index("builtins.concatMap pick [\n") + len("builtins.concatMap pick [\n")
            end = module.index("  ];\n}\n")
            path = Path(td) / "tools.nix"
            path.write_text(module[:start] + body + "\n" + module[end:], encoding="utf-8")
            expr = f"map (p: p.name) ((import {path} {{ pkgs = {self.FAKE_PKGS}; }}).environment.systemPackages)"
            proc = subprocess.run(
                ["nix-instantiate", "--eval", "--strict", "--json", "-E", expr],
                capture_output=True,
                text=True,
                timeout=60,
            )
            self.assertEqual(proc.returncode, 0, proc.stderr)
            import json

            return json.loads(proc.stdout)

    def test_missing_unusable_and_removed_packages_are_skipped(self):
        names = self.evaluate([["goed"], ["bestaat-niet"], ["onbruikbaar"], ["verwijderd"], ["zonder-meta"]])
        self.assertEqual(names, ["goed", "zonder-meta"])

    def test_alternative_names(self):
        self.assertEqual(self.evaluate([["oud", "nieuw"]]), ["nieuw"])
        self.assertEqual(self.evaluate([["verwijderd", "oud", "goed", "nieuw"]]), ["goed"])
        self.assertEqual(self.evaluate([["oud", "ook-oud"]]), [])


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

    def test_dotfiles_repo(self):
        for bad in ('https://x.org/a"; evil', "https://x.org/a b", "ftp://x.org/a", "https://x.org/$(id)", "-x"):
            with self.subTest(repo=bad):
                self.assert_rejected({"dotfiles_tool": "chezmoi", "dotfiles_repo": bad}, "Git-adres")

    def test_auto_upgrade_needs_flake_and_absolute_dir(self):
        self.assert_rejected({"auto_upgrade": True, "flake": False}, "Automatisch updaten")
        self.assert_rejected({"auto_upgrade": True, "output_dir": "relatief/pad"}, "absoluut pad")
        self.assert_rejected({"auto_upgrade": True, "output_dir": "/pad met spaties"}, "absoluut pad")
        generate({"auto_upgrade": False, "output_dir": "relatief/pad"})  # zonder updates is dit prima

    def test_home_manager_needs_flake(self):
        self.assert_rejected({"dotfiles_tool": "home-manager", "flake": False}, "Home Manager")

    def test_home_manager_needs_known_branch(self):
        self.assert_rejected({"dotfiles_tool": "home-manager", "nixpkgs_branch": "mijn-tak"}, "bijpassende tak")
        # zonder Home Manager is elke tak goed
        generate({"nixpkgs_branch": "mijn-tak"})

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


class DocsTests(unittest.TestCase):
    def test_readme_options_block_is_current(self):
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        start = readme.index(docs.BEGIN)
        end = readme.index(docs.END) + len(docs.END)
        self.assertEqual(
            readme[start:end],
            docs.block(),
            "De optielijst in README.md is verouderd. Draai: "
            "python3 -m nixos_configurator options --update-readme README.md",
        )

    def test_every_option_is_documented(self):
        text = docs.options_markdown()
        for f in ALL_FIELDS:
            if not f.key.startswith("pkg."):
                self.assertIn(f"**{f.label}**", text, f.key)
        for _category, packages in CATALOG:
            for pk in packages:
                self.assertIn(pk.label, text)

    def test_update_readme_is_idempotent(self):
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / "R.md"
            path.write_text(f"voor\n{docs.BEGIN}\nVEROUDERDE-PLAATSHOUDER\n{docs.END}\nna\n", encoding="utf-8")
            self.assertTrue(docs.update_readme(path))
            self.assertFalse(docs.update_readme(path))
            text = path.read_text(encoding="utf-8")
            self.assertTrue(text.startswith("voor\n") and text.endswith("\nna\n"))
            self.assertNotIn("VEROUDERDE-PLAATSHOUDER", text)


@unittest.skipUnless(HAS_NIX, "nix-instantiate ontbreekt")
class RepoFilesTests(unittest.TestCase):
    def test_flake_and_shell_parse(self):
        for name in ("flake.nix", "shell.nix"):
            with self.subTest(file=name):
                proc = subprocess.run(
                    ["nix-instantiate", "--parse", str(ROOT / name)], capture_output=True, text=True, timeout=60
                )
                self.assertEqual(proc.returncode, 0, proc.stderr)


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

    def test_options_command(self):
        proc = self.run_cli("options")
        self.assertEqual(proc.returncode, 0)
        self.assertIn("### Systeem", proc.stdout)
        self.assertIn("**Computernaam**", proc.stdout)

    def test_invalid_prefs_exit_code(self):
        with tempfile.TemporaryDirectory() as td:
            prefs = Path(td) / "p.json"
            prefs.write_text('{"hostname": "bad name"}')
            proc = self.run_cli("generate", "--prefs", str(prefs), "--stdout")
            self.assertEqual(proc.returncode, 2)
            self.assertIn("Computernaam", proc.stderr)


if __name__ == "__main__":
    unittest.main()
