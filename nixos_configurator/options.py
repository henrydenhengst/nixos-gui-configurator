"""Alle voorkeuren die de configurator kent.

Dit schema is de enige bron van waarheid: de GUI bouwt er zijn pagina's uit,
de generator leest de waarden en de validatie controleert ertegen. Een nieuwe
optie toevoegen betekent dus: hier een Field erbij, en in generator.py de
Nix-uitvoer ervoor schrijven.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Field:
    key: str
    label: str
    kind: str  # "bool" | "text" | "choice"
    default: object
    help: str = ""
    choices: tuple = ()  # ((waarde, label), ...)
    # (andere_sleutel, vereiste_waarde) of (andere_sleutel, (waarde1, waarde2, ...))
    visible_if: tuple | None = None
    section: str = ""  # kopje binnen de pagina in de GUI


def is_visible(f: "Field", prefs: dict) -> bool:
    """Hoort dit veld bij de huidige keuzes? (Verborgen velden worden genegeerd.)"""
    if not f.visible_if:
        return True
    other, needed = f.visible_if
    value = prefs.get(other)
    return value in needed if isinstance(needed, tuple) else value == needed


@dataclass(frozen=True)
class Group:
    id: str
    title: str
    fields: tuple


@dataclass(frozen=True)
class Package:
    attr: str
    label: str
    unfree: bool = False
    # Als gezet: programs.<program>.enable = true in plaats van systemPackages.
    program: str | None = None


LOCALES = (
    ("nl_NL.UTF-8", "Nederlands (Nederland)"),
    ("nl_BE.UTF-8", "Nederlands (België)"),
    ("en_US.UTF-8", "English (US)"),
    ("en_GB.UTF-8", "English (UK)"),
    ("de_DE.UTF-8", "Deutsch"),
    ("fr_FR.UTF-8", "Français"),
    ("es_ES.UTF-8", "Español"),
    ("it_IT.UTF-8", "Italiano"),
    ("pt_BR.UTF-8", "Português (Brasil)"),
    ("pl_PL.UTF-8", "Polski"),
    ("sv_SE.UTF-8", "Svenska"),
    ("tr_TR.UTF-8", "Türkçe"),
)

KEYBOARDS = (
    ("us", "US (Amerikaans)"),
    ("gb", "Brits"),
    ("nl", "Nederlands"),
    ("be", "Belgisch"),
    ("de", "Duits"),
    ("fr", "Frans"),
    ("es", "Spaans"),
    ("it", "Italiaans"),
    ("pt", "Portugees"),
    ("pl", "Pools"),
    ("se", "Zweeds"),
    ("tr", "Turks"),
)

DESKTOPS = (
    ("none", "Geen (alleen terminal)"),
    ("gnome", "GNOME"),
    ("plasma", "KDE Plasma"),
    ("cinnamon", "Cinnamon"),
    ("xfce", "Xfce"),
    ("cosmic", "COSMIC"),
    ("hyprland", "Hyprland (tegelend vensterbeheer)"),
    ("niri", "niri (tegelend, scrollend vensterbeheer)"),
)

TILING = ("hyprland", "niri")

SHELLS = (("bash", "Bash"), ("zsh", "Zsh"), ("fish", "Fish"))

DOTFILE_TOOLS = (
    ("none", "Geen"),
    ("home-manager", "Home Manager (declaratief, vereist flake)"),
    ("chezmoi", "chezmoi"),
    ("yadm", "yadm"),
    ("stow", "GNU Stow"),
)

AI_CATEGORY = "AI-agents voor in de terminal"

CATALOG = (
    (
        "Internet en communicatie",
        (
            Package("firefox", "Firefox", program="firefox"),
            Package("brave", "Brave"),
            Package("chromium", "Chromium"),
            Package("thunderbird", "Thunderbird (e-mail)"),
            Package("signal-desktop", "Signal"),
            Package("discord", "Discord", unfree=True),
        ),
    ),
    (
        "Kantoor en wachtwoorden",
        (
            Package("libreoffice-fresh", "LibreOffice"),
            Package("keepassxc", "KeePassXC (wachtwoordkluis)"),
            Package("bitwarden-desktop", "Bitwarden"),
        ),
    ),
    (
        "Foto, video en muziek",
        (
            Package("vlc", "VLC"),
            Package("mpv", "mpv"),
            Package("gimp", "GIMP"),
            Package("inkscape", "Inkscape"),
            Package("krita", "Krita"),
            Package("obs-studio", "OBS Studio"),
            Package("spotify", "Spotify", unfree=True),
        ),
    ),
    (
        "Ontwikkelen",
        (
            Package("git", "Git"),
            Package("vscode", "Visual Studio Code", unfree=True),
            Package("neovim", "Neovim"),
            Package("python3", "Python 3"),
        ),
    ),
    (
        "Handige hulpmiddelen",
        (
            Package("htop", "htop"),
            Package("btop", "btop"),
            Package("fastfetch", "fastfetch"),
            Package("ripgrep", "ripgrep"),
            Package("wget", "wget"),
            Package("curl", "curl"),
            Package("unzip", "unzip"),
            Package("tree", "tree"),
        ),
    ),
    (
        "Media-center en emulatie",
        (
            Package("kodi", "Kodi"),
            Package("retroarch-free", "RetroArch met vrije emulators"),
            Package("retroarch-full", "RetroArch met alle emulators (ook niet-vrije)", unfree=True),
        ),
    ),
    (
        "Games",
        (Package("steam", "Steam", unfree=True, program="steam"),),
    ),
    (
        AI_CATEGORY,
        (
            Package("claude-code", "Claude Code", unfree=True),
            Package("codex", "OpenAI Codex CLI"),
            Package("gemini-cli", "Gemini CLI"),
            Package("opencode", "opencode"),
            Package("aider-chat", "Aider"),
            Package("goose-cli", "Goose"),
            Package("nodejs", "Node.js (voor MCP-servers via npx)"),
            Package("uv", "uv (voor MCP-servers en Python-tools via uvx)"),
        ),
    ),
)

_DEFAULT_ON = {"firefox", "git", "htop", "wget", "curl", "unzip"}


# Gereedschap dat alleen wordt geïnstalleerd als het in jouw nixpkgs bestaat.
# Elke regel is een pakket; "a|b" betekent: probeer a, anders b (Debian-namen verschillen
# soms van die in nixpkgs). Wat nergens bestaat wordt stilletjes overgeslagen.
# (sleutel, label, standaard, uitleg, sectie, pakketten)
TOOL_SETS = (
    (
        "tools_system",
        "Systeem- en procesdiagnose",
        True,
        "btop, lsof, strace, ncdu, file en meer",
        "Terminalgereedschap",
        ("btop", "htop", "lsof", "strace", "ltrace", "ncdu", "iotop", "psmisc", "sysstat", "file"),
    ),
    (
        "tools_network",
        "Netwerk en netwerkdiagnose",
        True,
        "nmap, tcpdump, mtr, iperf3, dig en meer",
        "Terminalgereedschap",
        (
            "arp-scan", "arping", "dnsutils|bind", "fping", "iftop", "iperf3", "mtr|mtr-tiny",
            "ncat|nmap", "netdiscover", "netmask", "netsniff-ng", "nload", "nmap", "nbtscan",
            "socat", "tcpdump", "traceroute", "wireshark-cli|tshark", "whois", "wget",
            "openssh|openssh-client",
        ),
    ),
    (
        "tools_terminal",
        "Terminalgereedschap en tekstbewerking",
        True,
        "bat, fd, fzf, jq, micro, tmux, pandoc en meer",
        "Terminalgereedschap",
        (
            "bat", "fd|fd-find", "fzf", "jq", "glow", "kitty", "micro", "mc", "tmux", "terminator",
            "ripgrep", "pandoc", "shellcheck", "rsync", "tree", "calcurse", "newsboat",
            "taskwarrior3|taskwarrior2|taskwarrior", "sc-im", "wordgrinder",
        ),
    ),
    (
        "tools_hardware",
        "Hardware- en schijfdiagnose",
        True,
        "smartmontools, pciutils, usbutils, lshw, nvme-cli en meer",
        "Terminalgereedschap",
        (
            "smartmontools", "pciutils", "usbutils", "lshw", "hdparm", "nvme-cli", "dmidecode",
            "lm_sensors", "parted", "gptfdisk",
        ),
    ),
    (
        "tools_security",
        "Beveiligingsonderzoek",
        False,
        "Scanners, DNS-onderzoek, reverse engineering. Alleen op eigen systemen of met toestemming.",
        "Terminalgereedschap",
        (
            "binwalk", "dnsenum", "dnsmap", "dnsrecon", "dnstracer", "dnswalk", "dmitry",
            "enum4linux", "exploitdb", "fierce", "feroxbuster", "ffuf", "foremost", "hashdeep",
            "hping|hping3", "lynis", "masscan", "netexec", "nikto", "radare2", "steghide",
            "wafw00f", "whatweb", "yara",
        ),
    ),
    (
        "tools_games",
        "Terminalspelletjes",
        False,
        "nethack, angband, crawl, bsdgames en meer",
        "Terminalgereedschap",
        (
            "angband", "bastet", "bsdgames", "cataclysm-dda", "crawl", "greed", "moon-buggy",
            "ninvaders", "nethack|nethack-console", "nsnake", "nudoku", "tty-solitaire",
        ),
    ),
    (
        "tools_webcam",
        "Webcam en video4linux",
        False,
        "v4l-utils en guvcview",
        "Apparaten en bestandssystemen",
        ("v4l-utils", "guvcview"),
    ),
    (
        "tools_ntfs_exfat",
        "NTFS- en exFAT-ondersteuning",
        False,
        "Voor Windows-schijven en usb-sticks",
        "Apparaten en bestandssystemen",
        ("ntfs3g", "exfatprogs"),
    ),
    (
        "tools_smartcard",
        "Smartcards en kaartlezers",
        False,
        "Zet pcscd aan, met pcsc-tools en opensc",
        "Apparaten en bestandssystemen",
        ("pcsc-tools", "opensc"),
    ),
)


def _tool_fields() -> tuple:
    return tuple(Field(key, label, "bool", default, help, section=section) for key, label, default, help, section, _p in TOOL_SETS)


def pkg_key(attr: str) -> str:
    return f"pkg.{attr}"


def _package_fields(only: str | None = None, exclude: str | None = None) -> tuple:
    fields = []
    for category, packages in CATALOG:
        if (only and category != only) or (exclude and category == exclude):
            continue
        for p in packages:
            fields.append(
                Field(
                    pkg_key(p.attr),
                    p.label,
                    "bool",
                    p.attr in _DEFAULT_ON,
                    help="Niet-vrije software" if p.unfree else "",
                    section=category,
                )
            )
    if only:
        return tuple(fields)
    fields.append(
        Field(
            "extra_packages",
            "Extra pakketten",
            "text",
            "",
            help="Namen van search.nixos.org, gescheiden door spaties, bv. blender audacity",
            section="Anders",
        )
    )
    return tuple(fields)


SCHEMA = (
    Group(
        "system",
        "Systeem",
        (
            Field("hostname", "Computernaam", "text", "nixos", "Letters, cijfers en streepjes"),
            Field("timezone", "Tijdzone", "text", "Europe/Amsterdam", "Bv. Europe/Amsterdam of UTC"),
            Field("locale", "Taal", "choice", "nl_NL.UTF-8", choices=LOCALES),
            Field(
                "regional_locale",
                "Datum, valuta en maten",
                "choice",
                "",
                "Alleen invullen als dit afwijkt van de taal",
                choices=(("", "Zelfde als de taal"),) + LOCALES,
            ),
            Field("keyboard_layout", "Toetsenbordindeling", "choice", "us", choices=KEYBOARDS),
            Field(
                "keyboard_variant",
                "Toetsenbordvariant",
                "text",
                "intl",
                "Bv. intl voor US-international; leeg laten voor de standaard",
            ),
            Field(
                "state_version",
                "Installatieversie (stateVersion)",
                "text",
                "26.05",
                "De NixOS-versie waarmee dit systeem is geïnstalleerd. Niet aanpassen bij een upgrade.",
            ),
        ),
    ),
    Group(
        "boot",
        "Opstarten",
        (
            Field(
                "bootloader",
                "Bootloader",
                "choice",
                "systemd-boot",
                choices=(
                    ("systemd-boot", "systemd-boot (UEFI)"),
                    ("grub-efi", "GRUB (UEFI)"),
                    ("grub-bios", "GRUB (oudere BIOS)"),
                ),
            ),
            Field(
                "grub_device",
                "Schijf voor GRUB",
                "text",
                "/dev/sda",
                "De hele schijf, niet een partitie",
                visible_if=("bootloader", "grub-bios"),
            ),
            Field(
                "kernel",
                "Kernel",
                "choice",
                "default",
                choices=(
                    ("default", "Standaard (stabiel)"),
                    ("latest", "Nieuwste (betere ondersteuning voor nieuwe hardware)"),
                    ("zen", "Zen (afgestemd op desktopgebruik)"),
                ),
            ),
            Field("zram", "Gecomprimeerde swap in werkgeheugen (zram)", "bool", True),
        ),
    ),
    Group(
        "network",
        "Netwerk",
        (
            Field("networkmanager", "NetworkManager (wifi en bekabeld)", "bool", True),
            Field("firewall", "Firewall", "bool", True, "Laat dit aan, tenzij je weet waarom niet"),
            Field("ssh", "SSH-server (inloggen op afstand)", "bool", False),
            Field("tailscale", "Tailscale (VPN)", "bool", False),
        ),
    ),
    Group(
        "desktop",
        "Bureaublad",
        (
            Field("desktop", "Bureaublad", "choice", "gnome", choices=DESKTOPS),
            Field(
                "hypr_uwsm",
                "Sessiebeheer met UWSM",
                "bool",
                False,
                "Start Hyprland als systemd-sessie. Aanbevolen door Hyprland zelf, maar een andere manier van opstarten.",
                visible_if=("desktop", "hyprland"),
                section="Hyprland",
            ),
            Field(
                "hypr_lock",
                "Schermvergrendeling (hyprlock)",
                "bool",
                True,
                visible_if=("desktop", "hyprland"),
                section="Hyprland",
            ),
            Field(
                "niri_xwayland",
                "Ook X11-programma's draaien (xwayland-satellite)",
                "bool",
                True,
                "Nodig voor programma's als Steam en Discord die nog niet Wayland-native zijn",
                visible_if=("desktop", "niri"),
                section="niri",
            ),
            Field(
                "niri_lock",
                "Schermvergrendeling (swaylock)",
                "bool",
                True,
                visible_if=("desktop", "niri"),
                section="niri",
            ),
            Field(
                "wm_bar",
                "Statusbalk (Waybar)",
                "bool",
                True,
                "Zonder balk zie je geen klok of werkruimtes",
                visible_if=("desktop", TILING),
                section="Hulpprogramma's voor Hyprland en niri",
            ),
            Field(
                "wm_launcher",
                "Programmastarter (fuzzel)",
                "bool",
                True,
                visible_if=("desktop", TILING),
                section="Hulpprogramma's voor Hyprland en niri",
            ),
            Field(
                "wm_notifications",
                "Meldingen (mako)",
                "bool",
                True,
                visible_if=("desktop", TILING),
                section="Hulpprogramma's voor Hyprland en niri",
            ),
            Field(
                "wm_screenshots",
                "Schermafdrukken (grim en slurp)",
                "bool",
                True,
                visible_if=("desktop", TILING),
                section="Hulpprogramma's voor Hyprland en niri",
            ),
            Field(
                "wm_clipboard",
                "Klembord voor de terminal (wl-clipboard)",
                "bool",
                True,
                visible_if=("desktop", TILING),
                section="Hulpprogramma's voor Hyprland en niri",
            ),
        ),
    ),
    Group(
        "hardware",
        "Hardware",
        (
            Field(
                "gpu",
                "Videokaart",
                "choice",
                "auto",
                choices=(
                    ("auto", "Automatisch (Intel of AMD, open drivers)"),
                    ("amd", "AMD (expliciet amdgpu)"),
                    ("nvidia", "NVIDIA"),
                ),
            ),
            Field(
                "nvidia_open",
                "Open kernelmodule gebruiken",
                "bool",
                True,
                "Voor RTX 20-serie en nieuwer. Zet uit voor oudere kaarten.",
                visible_if=("gpu", "nvidia"),
            ),
            Field("audio", "Geluid (PipeWire)", "bool", True),
            Field("bluetooth", "Bluetooth", "bool", False),
            Field("printing", "Printers (CUPS)", "bool", False),
        ),
    ),
    Group(
        "users",
        "Gebruiker",
        (
            Field(
                "user_name",
                "Gebruikersnaam",
                "text",
                "gebruiker",
                "Kleine letters, cijfers, _ en -. Stel het wachtwoord daarna in met: sudo passwd <naam>",
            ),
            Field("user_fullname", "Volledige naam", "text", ""),
            Field("user_admin", "Beheerder (sudo)", "bool", True),
            Field("user_shell", "Shell", "choice", "bash", choices=SHELLS),
        ),
    ),
    Group("software", "Programma's", _package_fields(exclude=AI_CATEGORY)),
    Group(
        "ai",
        "AI-agents",
        _package_fields(only=AI_CATEGORY)
        + (
            Field(
                "ollama",
                "Ollama (taalmodellen lokaal draaien)",
                "bool",
                False,
                "Modellen haal je daarna zelf binnen, bv. met: ollama pull llama3.2",
                section="Lokale modellen",
            ),
            Field(
                "open_webui",
                "Open WebUI (chatten in de browser)",
                "bool",
                False,
                "Bereikbaar op http://localhost:8080 en alleen zinvol samen met Ollama",
                visible_if=("ollama", True),
                section="Lokale modellen",
            ),
        ),
    ),
    Group("tools", "Gereedschap", _tool_fields()),
    Group(
        "dotfiles",
        "Dotfiles",
        (
            Field(
                "dotfiles_tool",
                "Hoe beheer je je dotfiles?",
                "choice",
                "none",
                "Dotfiles zijn je persoonlijke instellingen, zoals ~/.config",
                choices=DOTFILE_TOOLS,
            ),
            Field(
                "dotfiles_repo",
                "Git-adres van je dotfiles",
                "text",
                "",
                "Bv. https://github.com/jij/dotfiles. Leeg laten als je dit later doet.",
                visible_if=("dotfiles_tool", ("home-manager", "chezmoi", "yadm", "stow")),
            ),
        ),
    ),
    Group(
        "services",
        "Services",
        (
            Field("docker", "Docker (containers)", "bool", False),
            Field("flatpak", "Flatpak (extra programma's via Flathub)", "bool", False),
            Field("libvirt", "Virtuele machines (virt-manager)", "bool", False),
        ),
    ),
    Group(
        "nix",
        "Nix en uitvoer",
        (
            Field(
                "allow_unfree",
                "Niet-vrije software toestaan",
                "bool",
                False,
                "Wordt vanzelf aangezet als je iets kiest dat het nodig heeft",
                section="Nix",
            ),
            Field(
                "auto_upgrade",
                "Automatisch updaten",
                "bool",
                False,
                "Haalt de nieuwste nixpkgs op en past die toe. Vereist flake en een absolute uitvoermap.",
                section="Updates",
            ),
            Field(
                "auto_upgrade_when",
                "Wanneer",
                "choice",
                "Sun 04:40",
                choices=(("04:40", "Elke nacht om 04:40"), ("Sun 04:40", "Elke zondag om 04:40")),
                visible_if=("auto_upgrade", True),
                section="Updates",
            ),
            Field(
                "auto_upgrade_reboot",
                "Zo nodig zelf herstarten",
                "bool",
                False,
                "Na een kernel-update. Laat dit uit op een computer waar je aan werkt.",
                visible_if=("auto_upgrade", True),
                section="Updates",
            ),
            Field("auto_gc", "Wekelijks oude versies opruimen", "bool", True, section="Nix"),
            Field("optimise_store", "Opslag automatisch optimaliseren", "bool", True, section="Nix"),
            Field(
                "flake",
                "Flake gebruiken",
                "bool",
                True,
                "Maakt ook flake.nix aan; handig voor vastgezette versies",
                section="Uitvoer",
            ),
            Field(
                "nixpkgs_branch",
                "Nixpkgs-tak",
                "text",
                "nixos-26.05",
                "Bv. nixos-26.05 of nixos-unstable",
                visible_if=("flake", True),
                section="Uitvoer",
            ),
            Field("output_dir", "Uitvoermap", "text", "~/nixos-config", section="Uitvoer"),
        ),
    ),
)

ALL_FIELDS = tuple(f for g in SCHEMA for f in g.fields)
FIELDS_BY_KEY = {f.key: f for f in ALL_FIELDS}


def default_prefs() -> dict:
    prefs = {f.key: f.default for f in ALL_FIELDS}
    prefs["extra_users"] = []
    return prefs
