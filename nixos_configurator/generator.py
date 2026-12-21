"""Zet voorkeuren om in een nette, modulaire NixOS-configuratie.

Uitvoer:

    flake.nix                (alleen in flake-modus)
    configuration.nix        (alleen imports + stateVersion)
    modules/*.nix            (één bestand per onderwerp, alleen als er iets in staat)
    custom.nix               (van de gebruiker; wordt nooit overschreven)
    hardware-configuration.nix (blijft ongemoeid; wordt gekopieerd als die ontbreekt)
"""

from __future__ import annotations

import json
import re
import shlex
import shutil
from dataclasses import dataclass, field
from pathlib import Path

from .options import ALL_FIELDS, CATALOG, FIELDS_BY_KEY, SHELLS, TILING, TOOL_SETS, default_prefs, pkg_key

MARKER = "Gegenereerd door nixos-configurator"
HEADER = (
    f"# {MARKER}. NIET met de hand bewerken:\n"
    "# wijzigingen gaan verloren bij het volgende uitschrijven.\n"
    "# Eigen aanpassingen horen in custom.nix.\n"
)
MANIFEST = ".nixos-configurator.json"

_HOST = re.compile(r"^[A-Za-z0-9]([A-Za-z0-9-]{0,61}[A-Za-z0-9])?$")
_USER = re.compile(r"^[a-z_][a-z0-9_-]{0,31}$")
_TZ = re.compile(r"^[A-Za-z0-9_+-]+(/[A-Za-z0-9_+-]+){0,2}$")
_VERSION = re.compile(r"^\d{2}\.\d{2}$")
_BRANCH = re.compile(r"^[A-Za-z0-9._-]+$")
_VARIANT = re.compile(r"^[A-Za-z0-9_-]*$")
_GRUB_DEV = re.compile(r"^/dev/[A-Za-z0-9/_-]+$")
_ATTR = re.compile(r"^[A-Za-z_][A-Za-z0-9_'-]*(\.[A-Za-z_][A-Za-z0-9_'-]*)*$")
_REPO = re.compile(r"^(https://|ssh://git@|git@)[A-Za-z0-9._~%+@:/-]+$")
_HM_BRANCH = re.compile(r"^nixos-(\d{2}\.\d{2})$")
_AUTO_DIR = re.compile(r"^/[A-Za-z0-9._/@+-]+$")
_NIX_KEYWORDS = {"if", "then", "else", "let", "in", "with", "rec", "inherit", "assert", "or"}


class PrefsError(Exception):
    def __init__(self, errors: list[str]):
        super().__init__("; ".join(errors))
        self.errors = errors


@dataclass
class GeneratedFile:
    path: str
    content: str
    managed: bool = True  # False: alleen aanmaken als het nog niet bestaat


# ---------------------------------------------------------------- voorkeuren


def merge_defaults(prefs: dict | None) -> dict:
    """Defaults, overschreven met de bekende sleutels uit prefs."""
    merged = default_prefs()
    for key, value in (prefs or {}).items():
        if key in FIELDS_BY_KEY or key == "extra_users":
            merged[key] = value
    return merged


def unknown_keys(prefs: dict) -> list[str]:
    return sorted(k for k in prefs if k not in FIELDS_BY_KEY and k != "extra_users")


def parse_extra_packages(text: str) -> list[str]:
    seen: list[str] = []
    for name in re.split(r"[\s,]+", text.strip()):
        if name and name not in seen:
            seen.append(name)
    return seen


def selected_packages(p: dict) -> list[tuple[str, list]]:
    """[(categorie, [Package, ...])] met alleen aangevinkte pakketten."""
    out = []
    for category, packages in CATALOG:
        chosen = [pk for pk in packages if p.get(pkg_key(pk.attr))]
        if chosen:
            out.append((category, chosen))
    return out


def unfree_reasons(p: dict) -> list[str]:
    reasons = [pk.attr for _c, pkgs in selected_packages(p) for pk in pkgs if pk.unfree]
    if p["gpu"] == "nvidia":
        reasons.append("NVIDIA-driver")
    return reasons


def absolute_output_dir(p: dict) -> str:
    """De uitvoermap als absoluut pad; ~/ wordt /home/<gebruiker>/ (nodig voor automatische updates)."""
    out = p["output_dir"].strip().rstrip("/")
    if out.startswith("~/"):
        return f"/home/{p['user_name']}/{out[2:]}"
    return out


def validate(p: dict) -> list[str]:
    errors: list[str] = []
    for f in ALL_FIELDS:
        v = p.get(f.key)
        if f.kind == "bool" and not isinstance(v, bool):
            errors.append(f"{f.label}: moet aan of uit zijn")
        elif f.kind == "text" and not isinstance(v, str):
            errors.append(f"{f.label}: moet tekst zijn")
        elif f.kind == "choice" and v not in [c[0] for c in f.choices]:
            errors.append(f"{f.label}: onbekende keuze {v!r}")
    if errors:
        return errors

    if not _HOST.match(p["hostname"]):
        errors.append("Computernaam: alleen letters, cijfers en streepjes (niet beginnen of eindigen met een streepje)")
    if not _TZ.match(p["timezone"]):
        errors.append("Tijdzone: ongeldige naam, bv. Europe/Amsterdam")
    if not _VERSION.match(p["state_version"]):
        errors.append("Installatieversie: verwacht iets als 26.05")
    if not _VARIANT.match(p["keyboard_variant"]):
        errors.append("Toetsenbordvariant: alleen letters, cijfers, _ en -")
    if p["bootloader"] == "grub-bios" and not _GRUB_DEV.match(p["grub_device"]):
        errors.append("Schijf voor GRUB: verwacht iets als /dev/sda")
    if p["flake"] and not _BRANCH.match(p["nixpkgs_branch"]):
        errors.append("Nixpkgs-tak: ongeldige naam, bv. nixos-26.05")
    if not p["output_dir"].strip():
        errors.append("Uitvoermap: mag niet leeg zijn")
    if p["auto_upgrade"]:
        if not p["flake"]:
            errors.append("Automatisch updaten: zet \"Flake gebruiken\" aan (bij Nix en uitvoer)")
        elif not _AUTO_DIR.match(absolute_output_dir(p)):
            errors.append("Automatisch updaten: de uitvoermap moet een absoluut pad zijn (of beginnen met ~/), zonder spaties")
    repo = p["dotfiles_repo"].strip()
    if repo and not _REPO.match(repo):
        errors.append("Git-adres van je dotfiles: verwacht https://..., git@host:pad of ssh://git@host/pad")
    if p["dotfiles_tool"] == "home-manager":
        if not p["flake"]:
            errors.append("Home Manager: zet \"Flake gebruiken\" aan (bij Nix en uitvoer); zo koppelen we Home Manager vast aan jouw nixpkgs")
        elif home_manager_branch(p) is None:
            errors.append("Home Manager: kon geen bijpassende tak afleiden uit de nixpkgs-tak; gebruik nixos-XX.YY of nixos-unstable")

    for name in parse_extra_packages(p["extra_packages"]):
        if not _ATTR.match(name) or name.split(".")[0] in _NIX_KEYWORDS:
            errors.append(f"Extra pakketten: {name!r} is geen geldige pakketnaam")

    users = [
        {
            "name": p["user_name"],
            "description": p["user_fullname"],
            "admin": p["user_admin"],
            "shell": p["user_shell"],
        }
    ]
    extra = p.get("extra_users", [])
    if not isinstance(extra, list):
        errors.append("extra_users: moet een lijst zijn")
    else:
        for i, u in enumerate(extra, 1):
            if not isinstance(u, dict) or "name" not in u:
                errors.append(f"extra_users[{i}]: verwacht een object met minstens 'name'")
                continue
            users.append(
                {
                    "name": u["name"],
                    "description": u.get("description", ""),
                    "admin": u.get("admin", False),
                    "shell": u.get("shell", "bash"),
                }
            )
    shells = [s[0] for s in SHELLS]
    names: list[str] = []
    for u in users:
        if not isinstance(u["name"], str) or not _USER.match(u["name"]):
            errors.append(f"Gebruikersnaam {u['name']!r}: kleine letters, cijfers, _ en -; begin met een letter")
        elif u["name"] in names:
            errors.append(f"Gebruikersnaam {u['name']!r} komt dubbel voor")
        else:
            names.append(u["name"])
        if not isinstance(u["description"], str):
            errors.append(f"Volledige naam van {u['name']!r}: moet tekst zijn")
        if not isinstance(u["admin"], bool):
            errors.append(f"Beheerder voor {u['name']!r}: moet true of false zijn")
        if u["shell"] not in shells:
            errors.append(f"Shell voor {u['name']!r}: kies uit {', '.join(shells)}")
    return errors


# ------------------------------------------------------------ Nix-hulpjes


def nstr(s: str) -> str:
    """Een veilige Nix-string, ook bij aanhalingstekens, ${...} en regeleinden."""
    s = (
        s.replace("\\", "\\\\")
        .replace('"', '\\"')
        .replace("${", "\\${")
        .replace("\n", "\\n")
        .replace("\r", "\\r")
        .replace("\t", "\\t")
    )
    return f'"{s}"'


def nbool(b: bool) -> str:
    return "true" if b else "false"


def nlist(items: list[str]) -> str:
    return "[ " + " ".join(nstr(i) for i in items) + " ]" if items else "[ ]"


class Module:
    """Bouwt één .nix-bestand op uit secties met een commentaarkop."""

    def __init__(self, extra_args: tuple[str, ...] = ()) -> None:
        self.sections: list[tuple[str, list[str]]] = []
        self.extra_args = extra_args

    def add(self, comment: str, *lines: str | None) -> None:
        kept = [ln for ln in lines if ln is not None]
        if kept:
            self.sections.append((comment, kept))

    @property
    def empty(self) -> bool:
        return not self.sections

    def render(self) -> str:
        blocks = []
        uses_pkgs = False
        for comment, lines in self.sections:
            block = [f"  # {comment}"]
            for line in lines:
                for sub in line.split("\n"):
                    block.append(f"  {sub}" if sub else "")
                    if re.search(r"\bpkgs\b", sub):
                        uses_pkgs = True
            blocks.append("\n".join(block))
        names = (["pkgs"] if uses_pkgs else []) + list(self.extra_args)
        args = "{ " + ", ".join(names + ["..."]) + " }:"
        body = "\n\n".join(blocks)
        return f"{HEADER}\n{args}\n{{\n{body}\n}}\n"


# --------------------------------------------------------------- modules


def _boot(p: dict) -> Module:
    m = Module()
    bl = p["bootloader"]
    if bl == "systemd-boot":
        m.add(
            "Bootloader (UEFI)",
            "boot.loader.systemd-boot.enable = true;",
            "boot.loader.efi.canTouchEfiVariables = true;",
            "# Bewaar maximaal 10 versies in het bootmenu (voorkomt een volle /boot)",
            "boot.loader.systemd-boot.configurationLimit = 10;",
        )
    elif bl == "grub-efi":
        m.add(
            "Bootloader (GRUB, UEFI)",
            "boot.loader.grub.enable = true;",
            'boot.loader.grub.device = "nodev";',
            "boot.loader.grub.efiSupport = true;",
            "boot.loader.efi.canTouchEfiVariables = true;",
            "boot.loader.grub.configurationLimit = 10;",
        )
    else:
        m.add(
            "Bootloader (GRUB, BIOS)",
            "boot.loader.grub.enable = true;",
            f"boot.loader.grub.device = {nstr(p['grub_device'])};",
            "boot.loader.grub.configurationLimit = 10;",
        )
    if p["kernel"] == "latest":
        m.add("Kernel: de nieuwste", "boot.kernelPackages = pkgs.linuxPackages_latest;")
    elif p["kernel"] == "zen":
        m.add("Kernel: Zen", "boot.kernelPackages = pkgs.linuxPackages_zen;")
    if p["zram"]:
        m.add("Swap in het werkgeheugen", "zramSwap.enable = true;")
    return m


def _locale(p: dict) -> Module:
    m = Module()
    m.add("Tijdzone", f"time.timeZone = {nstr(p['timezone'])};")
    m.add("Taal", f"i18n.defaultLocale = {nstr(p['locale'])};")
    reg = p["regional_locale"]
    if reg and reg != p["locale"]:
        keys = [
            "LC_ADDRESS",
            "LC_IDENTIFICATION",
            "LC_MEASUREMENT",
            "LC_MONETARY",
            "LC_NAME",
            "LC_NUMERIC",
            "LC_PAPER",
            "LC_TELEPHONE",
            "LC_TIME",
        ]
        body = "\n".join(f"  {k} = {nstr(reg)};" for k in keys)
        m.add("Datum, valuta en maten", f"i18n.extraLocaleSettings = {{\n{body}\n}};")
    variant = (
        f"services.xserver.xkb.variant = {nstr(p['keyboard_variant'])};"
        if p["keyboard_variant"]
        else None
    )
    m.add(
        "Toetsenbord",
        f"services.xserver.xkb.layout = {nstr(p['keyboard_layout'])};",
        variant,
        "# Gebruik dezelfde indeling op de console",
        "console.useXkbConfig = true;",
    )
    return m


def _network(p: dict) -> Module:
    m = Module()
    m.add("Computernaam", f"networking.hostName = {nstr(p['hostname'])};")
    if p["networkmanager"]:
        m.add("Netwerkbeheer (wifi en bekabeld)", "networking.networkmanager.enable = true;")
    m.add("Firewall", f"networking.firewall.enable = {nbool(p['firewall'])};")
    if p["ssh"]:
        m.add("SSH-server", "services.openssh.enable = true;")
    if p["tailscale"]:
        m.add("Tailscale (VPN)", "services.tailscale.enable = true;")
    return m


def _desktop(p: dict) -> Module:
    m = Module()
    d = p["desktop"]
    if d == "gnome":
        m.add(
            "Bureaublad: GNOME",
            "services.displayManager.gdm.enable = true;",
            "services.desktopManager.gnome.enable = true;",
        )
    elif d == "plasma":
        m.add(
            "Bureaublad: KDE Plasma",
            "services.displayManager.sddm.enable = true;",
            "services.displayManager.sddm.wayland.enable = true;",
            "services.desktopManager.plasma6.enable = true;",
        )
    elif d in ("cinnamon", "xfce"):
        m.add(
            f"Bureaublad: {'Cinnamon' if d == 'cinnamon' else 'Xfce'}",
            "services.xserver.enable = true;",
            "services.xserver.displayManager.lightdm.enable = true;",
            f"services.xserver.desktopManager.{d}.enable = true;",
        )
    elif d == "cosmic":
        m.add(
            "Bureaublad: COSMIC",
            "services.displayManager.cosmic-greeter.enable = true;",
            "services.desktopManager.cosmic.enable = true;",
        )
    elif d == "hyprland":
        m.add(
            "Bureaublad: Hyprland",
            "programs.hyprland.enable = true;",
            "services.displayManager.sddm.enable = true;",
            "services.displayManager.sddm.wayland.enable = true;",
        )
        if p["hypr_uwsm"]:
            m.add("Hyprland als systemd-sessie (UWSM)", "programs.hyprland.withUWSM = true;")
        if p["hypr_lock"]:
            m.add("Schermvergrendeling", "programs.hyprlock.enable = true;")
    elif d == "niri":
        m.add(
            "Bureaublad: niri",
            "programs.niri.enable = true;",
            "services.displayManager.sddm.enable = true;",
            "services.displayManager.sddm.wayland.enable = true;",
        )
        if p["niri_lock"]:
            m.add(
                "Schermvergrendeling (swaylock moet het wachtwoord kunnen controleren)",
                "security.pam.services.swaylock = { };",
            )

    if d in TILING:
        # Eén lijst: Nix staat maar één keer environment.systemPackages per bestand toe.
        pkgs_list: list[tuple[str, str]] = []  # (commentaar, pakketnaam)
        if d == "hyprland":
            pkgs_list.append(("Terminal (de standaardconfig van Hyprland verwacht kitty)", "kitty"))
        else:
            pkgs_list.append(("Terminal (de standaardconfig van niri verwacht alacritty)", "alacritty"))
            if p["niri_xwayland"]:
                pkgs_list.append(("X11-programma's onder niri", "xwayland-satellite"))
            if p["niri_lock"]:
                pkgs_list.append(("Schermvergrendeling", "swaylock"))
        for key, name, what in (
            ("wm_bar", "waybar", "Statusbalk"),
            ("wm_launcher", "fuzzel", "Programmastarter"),
            ("wm_notifications", "mako", "Meldingen"),
            ("wm_screenshots", "grim", "Schermafdrukken"),
            ("wm_screenshots", "slurp", ""),
            ("wm_clipboard", "wl-clipboard", "Klembord voor de terminal"),
        ):
            if p[key]:
                pkgs_list.append((what, name))
        lines: list[str] = []
        for comment, name in pkgs_list:
            if comment:
                if lines:
                    lines.append("")
                lines.append(f"  # {comment}")
            lines.append(f"  {name}")
        m.add(
            "Programma's voor het tegelende bureaublad",
            "environment.systemPackages = with pkgs; [\n" + "\n".join(lines) + "\n];",
        )
    return m


def _hardware(p: dict) -> Module:
    m = Module()
    if p["desktop"] != "none" or p["gpu"] != "auto":
        m.add("Grafische stack (OpenGL/Vulkan)", "hardware.graphics.enable = true;")
    if p["gpu"] == "nvidia":
        m.add(
            "NVIDIA-videokaart",
            'services.xserver.videoDrivers = [ "nvidia" ];',
            "hardware.nvidia = {\n"
            "  modesetting.enable = true;\n"
            f"  open = {nbool(p['nvidia_open'])};\n"
            "  nvidiaSettings = true;\n"
            "};",
        )
    elif p["gpu"] == "amd":
        m.add("AMD-videokaart", 'services.xserver.videoDrivers = [ "amdgpu" ];')
    if p["audio"]:
        wine32 = p.get("pkg.steam")
        m.add(
            "Geluid via PipeWire",
            "security.rtkit.enable = true;",
            "services.pipewire = {\n"
            "  enable = true;\n"
            "  alsa.enable = true;\n"
            + ("  alsa.support32Bit = true;\n" if wine32 else "")
            + "  pulse.enable = true;\n"
            "};",
        )
    if p["bluetooth"]:
        m.add(
            "Bluetooth",
            "hardware.bluetooth.enable = true;",
            "hardware.bluetooth.powerOnBoot = true;",
        )
    if p["tools_ntfs_exfat"]:
        m.add("NTFS- en exFAT-ondersteuning", 'boot.supportedFilesystems = [ "ntfs" "exfat" ];')
    if p["tools_smartcard"]:
        m.add("Smartcards en kaartlezers", "services.pcscd.enable = true;")
    if p["printing"]:
        m.add(
            "Printers (inclusief ontdekken van netwerkprinters)",
            "services.printing.enable = true;",
            "services.avahi = {\n  enable = true;\n  nssmdns4 = true;\n  openFirewall = true;\n};",
        )
    return m


def _all_users(p: dict) -> list[dict]:
    users = [
        {
            "name": p["user_name"],
            "description": p["user_fullname"],
            "admin": p["user_admin"],
            "shell": p["user_shell"],
        }
    ]
    for u in p.get("extra_users", []):
        users.append(
            {
                "name": u["name"],
                "description": u.get("description", ""),
                "admin": u.get("admin", False),
                "shell": u.get("shell", "bash"),
            }
        )
    return users


def _users(p: dict) -> Module:
    m = Module()
    for u in _all_users(p):
        groups = []
        if u["admin"]:
            groups.append("wheel")
        if p["networkmanager"]:
            groups.append("networkmanager")
        if p["docker"]:
            groups.append("docker")
        if p["libvirt"]:
            groups.append("libvirtd")
        lines = ["isNormalUser = true;"]
        if u["description"]:
            lines.append(f"description = {nstr(u['description'])};")
        lines.append(f"extraGroups = {nlist(groups)};")
        if u["shell"] != "bash":
            lines.append(f"shell = pkgs.{u['shell']};")
        body = "\n".join(f"  {ln}" for ln in lines)
        m.add(
            f"Gebruiker {u['name']} (wachtwoord instellen met: sudo passwd {u['name']})",
            f'users.users.{nstr(u["name"])} = {{\n{body}\n}};',
        )
    for shell in ("zsh", "fish"):
        if any(u["shell"] == shell for u in _all_users(p)):
            m.add(f"{shell} als login-shell mogelijk maken", f"programs.{shell}.enable = true;")
    return m


def _packages(p: dict) -> Module:
    m = Module()
    system_lines: list[str] = []
    programs: list[str] = []
    for category, packages in selected_packages(p):
        names = []
        for pk in packages:
            if pk.program:
                programs.append(f"programs.{pk.program}.enable = true;")
            else:
                names.append(pk.attr)
        if names:
            if system_lines:
                system_lines.append("")
            system_lines.append(f"  # {category}")
            system_lines.extend(f"  {n}" for n in names)
    extra = parse_extra_packages(p["extra_packages"])
    if extra:
        if system_lines:
            system_lines.append("")
        system_lines.append("  # Extra pakketten")
        system_lines.extend(f"  {n}" for n in extra)
    if system_lines:
        m.add(
            "Programma's voor alle gebruikers",
            "environment.systemPackages = with pkgs; [\n" + "\n".join(system_lines) + "\n];",
        )
    if programs:
        m.add("Programma's met eigen NixOS-module", *programs)
    return m


def _services(p: dict) -> Module:
    m = Module()
    if p["docker"]:
        m.add("Docker", "virtualisation.docker.enable = true;")
    if p["flatpak"]:
        m.add("Flatpak (voeg Flathub daarna toe met `flatpak remote-add`)", "services.flatpak.enable = true;")
    if p["libvirt"]:
        m.add(
            "Virtuele machines",
            "virtualisation.libvirtd.enable = true;",
            "programs.virt-manager.enable = true;",
        )
    if p["ollama"]:
        m.add("Ollama (lokale taalmodellen)", "services.ollama.enable = true;")
        if p["open_webui"]:
            m.add("Open WebUI (op http://localhost:8080)", "services.open-webui.enable = true;")
    return m


def _nix(p: dict) -> Module:
    m = Module()
    if p["flake"]:
        m.add(
            "Flakes en het nieuwe nix-commando",
            'nix.settings.experimental-features = [ "nix-command" "flakes" ];',
        )
    reasons = unfree_reasons(p)
    if p["allow_unfree"] or reasons:
        why = f" (nodig voor: {', '.join(reasons)})" if reasons else ""
        m.add(f"Niet-vrije software toestaan{why}", "nixpkgs.config.allowUnfree = true;")
    if p["auto_upgrade"]:
        inputs = ["nixpkgs"] + (["home-manager"] if p["dotfiles_tool"] == "home-manager" else [])
        flags = " ".join(f'"--update-input" {nstr(i)}' for i in inputs)
        target = f"path:{absolute_output_dir(p)}#{p['hostname']}"
        m.add(
            "Automatisch updaten (de lock-file wordt niet aangepast; elke keer de nieuwste nixpkgs)",
            "system.autoUpgrade = {\n"
            "  enable = true;\n"
            f"  flake = {nstr(target)};\n"
            f'  flags = [ {flags} "--no-write-lock-file" ];\n'
            f"  dates = {nstr(p['auto_upgrade_when'])};\n"
            f"  allowReboot = {nbool(p['auto_upgrade_reboot'])};\n"
            "};",
        )
    if p["auto_gc"]:
        m.add(
            "Wekelijks oude versies opruimen",
            "nix.gc = {\n"
            "  automatic = true;\n"
            '  dates = "weekly";\n'
            '  options = "--delete-older-than 14d";\n'
            "};",
        )
    if p["optimise_store"]:
        m.add("Dubbele bestanden in de Nix-opslag samenvoegen", "nix.optimise.automatic = true;")
    return m


class _ToolsModule(Module):
    """Pakketten die alleen worden geïnstalleerd als ze in deze nixpkgs bestaan.

    Per pakket probeert Nix de namen van links naar rechts. Een naam die niet bestaat,
    verwijderd is of hier niet draait (ander platform, niet-vrij zonder toestemming,
    kapot) wordt overgeslagen; de rest wordt gewoon geïnstalleerd.
    """

    def render(self) -> str:
        blocks = []
        for comment, lines in self.sections:
            body = "\n".join(f"    {ln}" for ln in lines)
            blocks.append(f"    # {comment}\n{body}")
        listing = "\n\n".join(blocks)
        return (
            f"{HEADER}\n"
            "{ pkgs, ... }:\n"
            "let\n"
            "  # Het eerste pakket uit de lijst dat hier bestaat en bruikbaar is; anders niets.\n"
            "  pick = names:\n"
            "    let\n"
            "      usable = name:\n"
            "        let\n"
            "          found = builtins.tryEval (\n"
            "            let p = pkgs.${name} or null;\n"
            "            in if p != null && (p.meta.available or true) then p else null\n"
            "          );\n"
            "        in if found.success then found.value else null;\n"
            "      all = builtins.filter (p: p != null) (map usable names);\n"
            "    in if all == [ ] then [ ] else [ (builtins.head all) ];\n"
            "in\n"
            "{\n"
            "  environment.systemPackages = builtins.concatMap pick [\n"
            f"{listing}\n"
            "  ];\n"
            "}\n"
        )


def _tools(p: dict) -> Module:
    m = _ToolsModule()
    for key, label, _default, _help, _section, packages in TOOL_SETS:
        if p[key]:
            m.add(label, *("[ " + " ".join(nstr(n) for n in pkg.split("|")) + " ]" for pkg in packages))
    return m


def home_manager_branch(p: dict) -> str | None:
    """Welke Home Manager-tak hoort bij de nixpkgs-tak?"""
    branch = p["nixpkgs_branch"]
    if branch == "nixos-unstable":
        return "master"
    found = _HM_BRANCH.match(branch)
    return f"release-{found.group(1)}" if found else None


def repo_flake_url(repo: str) -> str:
    """Git-adres omzetten naar een flake-invoer (git+https://... of git+ssh://...)."""
    if repo.startswith("git@"):
        host, _sep, path = repo[len("git@"):].partition(":")
        return f"git+ssh://git@{host}/{path}"
    return f"git+{repo}"


DOTFILE_PACKAGES = {"chezmoi": "chezmoi", "yadm": "yadm", "stow": "stow"}


def _dotfiles(p: dict) -> Module:
    tool = p["dotfiles_tool"]
    repo = p["dotfiles_repo"].strip()
    m = Module(extra_args=("dotfiles",) if tool == "home-manager" and repo else ())
    if tool == "home-manager":
        lines = [
            "home-manager.useGlobalPkgs = true;",
            "home-manager.useUserPackages = true;",
            "# Bestanden die al bestaan en in de weg zitten krijgen de extensie .backup",
            'home-manager.backupFileExtension = "backup";',
            f"home-manager.users.{nstr(p['user_name'])} = import ../home.nix;",
        ]
        if repo:
            lines.append("home-manager.extraSpecialArgs = { inherit dotfiles; };")
        m.add("Home Manager (beheert je persoonlijke instellingen)", *lines)
    elif tool in DOTFILE_PACKAGES:
        m.add(
            f"Dotfiles beheren met {tool} (de eerste keer binnenhalen staat in de uitleg na het uitschrijven)",
            f"environment.systemPackages = with pkgs; [ git {DOTFILE_PACKAGES[tool]} ];",
        )
    return m


def _home(p: dict) -> str:
    repo = p["dotfiles_repo"].strip()
    args = "{ dotfiles, ... }:" if repo else "{ ... }:"
    example = ""
    if repo:
        example = (
            "\n"
            "  # Je dotfiles-repo is beschikbaar als `dotfiles` (een map, zoals hij bij het bouwen was).\n"
            "  # Koppel bestanden bijvoorbeeld zo; pas de namen aan aan jouw repo:\n"
            "  #\n"
            '  #   xdg.configFile."hypr".source = dotfiles + "/hypr";\n'
            '  #   home.file.".zshrc".source = dotfiles + "/zshrc";\n'
        )
    header = HEADER.replace("custom.nix", "home-custom.nix")
    return (
        f"{header}\n"
        f"{args}\n"
        "{\n"
        "  # Eigen Home Manager-aanpassingen horen in home-custom.nix.\n"
        "  imports = [ ./home-custom.nix ];\n"
        "\n"
        f"  home.stateVersion = {nstr(p['state_version'])};\n"
        f"{example}"
        "}\n"
    )


HOME_CUSTOM_TEMPLATE = """\
# Hier staan jouw eigen Home Manager-aanpassingen. nixos-configurator schrijft
# dit bestand nooit over. Bijvoorbeeld:
#
#   programs.git.enable = true;
#   programs.git.settings.user.name = "Jan Jansen";

{ pkgs, ... }:
{
}
"""


MODULES = (
    ("boot", _boot),
    ("locale", _locale),
    ("network", _network),
    ("desktop", _desktop),
    ("hardware", _hardware),
    ("users", _users),
    ("packages", _packages),
    ("services", _services),
    ("tools", _tools),
    ("dotfiles", _dotfiles),
    ("nix", _nix),
)

CUSTOM_TEMPLATE = """\
# Hier staan jouw eigen aanpassingen. nixos-configurator schrijft dit bestand
# nooit over. Alles wat de configurator niet kent, zet je hier neer. Bijvoorbeeld:
#
#   services.mullvad-vpn.enable = true;
#   environment.sessionVariables.EDITOR = "nvim";

{ config, lib, pkgs, ... }:
{
}
"""


def _configuration(p: dict, module_names: list[str]) -> str:
    imports = ["./hardware-configuration.nix"]
    imports += [f"./modules/{n}.nix" for n in module_names]
    imports.append("./custom.nix")
    listing = "\n".join(f"    {i}" for i in imports)
    return (
        f"{HEADER}\n"
        "{ ... }:\n"
        "{\n"
        "  imports = [\n"
        f"{listing}\n"
        "  ];\n"
        "\n"
        "  # De NixOS-versie waarmee dit systeem voor het eerst is geïnstalleerd.\n"
        "  # Verander dit niet bij een upgrade; het beschermt je bestaande gegevens.\n"
        f"  system.stateVersion = {nstr(p['state_version'])};\n"
        "}\n"
    )


def _flake(p: dict) -> str:
    hm = p["dotfiles_tool"] == "home-manager"
    repo = p["dotfiles_repo"].strip() if hm else ""
    inputs = f'  inputs.nixpkgs.url = "github:NixOS/nixpkgs/{p["nixpkgs_branch"]}";\n'
    args = ["nixpkgs"]
    if hm:
        args.append("home-manager")
        inputs += (
            "\n"
            "  inputs.home-manager = {\n"
            f'    url = "github:nix-community/home-manager/{home_manager_branch(p)}";\n'
            '    inputs.nixpkgs.follows = "nixpkgs";\n'
            "  };\n"
        )
    if repo:
        args.append("dotfiles")
        inputs += (
            "\n"
            "  # Je dotfiles; geen flake, alleen de bestanden zelf.\n"
            "  inputs.dotfiles = {\n"
            f"    url = {nstr(repo_flake_url(repo))};\n"
            "    flake = false;\n"
            "  };\n"
        )
    if hm:
        modules = "      modules = [\n        ./configuration.nix\n        home-manager.nixosModules.home-manager\n      ];\n"
    else:
        modules = "      modules = [ ./configuration.nix ];\n"
    special = "      specialArgs = { inherit dotfiles; };\n" if repo else ""
    return (
        f"{HEADER}\n"
        "{\n"
        f'  description = "NixOS-configuratie voor {p["hostname"]}";\n'
        "\n"
        f"{inputs}"
        "\n"
        f"  outputs = {{ {', '.join(args)}, ... }}: {{\n"
        f"    nixosConfigurations.{nstr(p['hostname'])} = nixpkgs.lib.nixosSystem {{\n"
        f"{special}"
        f"{modules}"
        "    };\n"
        "  };\n"
        "}\n"
    )


# ------------------------------------------------------------ publieke API


def generate(prefs: dict | None) -> list[GeneratedFile]:
    p = merge_defaults(prefs)
    errors = validate(p)
    if errors:
        raise PrefsError(errors)

    files: list[GeneratedFile] = []
    module_files: list[GeneratedFile] = []
    for name, build in MODULES:
        module = build(p)
        if not module.empty:
            module_files.append(GeneratedFile(f"modules/{name}.nix", module.render()))
    names = [Path(f.path).stem for f in module_files]

    if p["flake"]:
        files.append(GeneratedFile("flake.nix", _flake(p)))
    files.append(GeneratedFile("configuration.nix", _configuration(p, names)))
    files.extend(module_files)
    files.append(GeneratedFile("custom.nix", CUSTOM_TEMPLATE, managed=False))
    if p["dotfiles_tool"] == "home-manager":
        files.append(GeneratedFile("home.nix", _home(p)))
        files.append(GeneratedFile("home-custom.nix", HOME_CUSTOM_TEMPLATE, managed=False))
    return files


def next_steps(prefs: dict | None) -> list[str]:
    """Wat je zelf nog doet nadat de configuratie is toegepast."""
    p = merge_defaults(prefs)
    steps: list[str] = []
    tool = p["dotfiles_tool"]
    repo = p["dotfiles_repo"].strip()
    url = shlex.quote(repo) if repo else "<git-adres>"
    if tool == "chezmoi":
        steps.append(f"Dotfiles binnenhalen (als jij, niet als root): chezmoi init --apply {url}")
    elif tool == "yadm":
        steps.append(f"Dotfiles binnenhalen (als jij, niet als root): yadm clone {url}")
    elif tool == "stow":
        steps.append(
            f"Dotfiles binnenhalen (als jij, niet als root): git clone {url} ~/dotfiles && cd ~/dotfiles && stow */"
        )
    elif tool == "home-manager":
        steps.append("Home Manager past je dotfiles toe bij het toepassen; eigen aanpassingen zet je in home-custom.nix.")
        if not repo:
            steps.append("Wil je later een dotfiles-repo koppelen? Vul het git-adres in en schrijf opnieuw uit.")
    if p["ollama"]:
        steps.append("Taalmodel ophalen, bv.: ollama pull llama3.2")
    if p["tools_security"]:
        steps.append("Beveiligingstools: gebruik ze alleen op systemen en netwerken van jezelf of met toestemming.")
    if p["pkg.claude-code"]:
        steps.append("Claude Code: start met 'claude' en log eenmalig in.")
    return steps


@dataclass
class WriteReport:
    out_dir: Path
    changed: list[str] = field(default_factory=list)
    unchanged: list[str] = field(default_factory=list)
    kept: list[str] = field(default_factory=list)
    removed: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)

    def summary(self) -> str:
        lines = [f"Map: {self.out_dir}"]
        if self.changed:
            lines.append("Geschreven: " + ", ".join(self.changed))
        if self.unchanged:
            lines.append("Ongewijzigd: " + ", ".join(self.unchanged))
        if self.kept:
            lines.append("Je eigen bestand bewaard: " + ", ".join(self.kept))
        if self.removed:
            lines.append("Verwijderd (niet meer nodig): " + ", ".join(self.removed))
        lines.extend(f"Let op: {w}" for w in self.warnings)
        return "\n".join(lines)


def write_files(
    files: list[GeneratedFile],
    out_dir: Path,
    prefs: dict | None = None,
    hardware_source: Path = Path("/etc/nixos/hardware-configuration.nix"),
) -> WriteReport:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    report = WriteReport(out_dir)

    for f in files:
        target = out_dir / f.path
        target.parent.mkdir(parents=True, exist_ok=True)
        if not f.managed and target.exists():
            report.kept.append(f.path)
            continue
        if target.exists() and target.read_text(encoding="utf-8") == f.content:
            report.unchanged.append(f.path)
            continue
        target.write_text(f.content, encoding="utf-8")
        report.changed.append(f.path)

    # Modules die we eerder schreven maar nu niet meer nodig zijn.
    wanted = {f.path for f in files}
    modules_dir = out_dir / "modules"
    if modules_dir.is_dir():
        for old in sorted(modules_dir.glob("*.nix")):
            rel = f"modules/{old.name}"
            if rel not in wanted and MARKER in old.read_text(encoding="utf-8"):
                old.unlink()
                report.removed.append(rel)

    hw = out_dir / "hardware-configuration.nix"
    if not hw.exists():
        if hardware_source.exists():
            shutil.copyfile(hardware_source, hw)
            report.changed.append("hardware-configuration.nix (gekopieerd van " + str(hardware_source) + ")")
        else:
            report.warnings.append(
                "hardware-configuration.nix ontbreekt. Maak het met: "
                "nixos-generate-config --show-hardware-config > hardware-configuration.nix"
            )

    if prefs is not None:
        p = merge_defaults(prefs)
        (out_dir / MANIFEST).write_text(json.dumps(p, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return report


def apply_command(out_dir: Path, prefs: dict) -> str:
    p = merge_defaults(prefs)
    out = Path(out_dir)
    if p["flake"]:
        return f"sudo nixos-rebuild switch --flake {shlex.quote(f'{out}#{p['hostname']}')}"
    return f"sudo nixos-rebuild switch -I {shlex.quote(f'nixos-config={out}/configuration.nix')}"
