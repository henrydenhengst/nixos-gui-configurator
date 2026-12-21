# NixOS Configurator

Een venster waarin je klikt wat je wilt, en dat daar een nette NixOS-configuratie van maakt.
Je hoeft geen Nix te leren om te beginnen.

> **In één zin:** je kiest je bureaublad, programma's en instellingen, drukt op *Schrijf uit*,
> en krijgt een map met nette, goed georganiseerde bestanden die NixOS zelf toepast.

## Inhoud

1. [Wat is dit?](#1-wat-is-dit)
2. [Voordat je begint](#2-voordat-je-begint)
3. [Het programma starten](#3-het-programma-starten)
4. [Stap voor stap: van keuzes naar een werkend systeem](#4-stap-voor-stap-van-keuzes-naar-een-werkend-systeem)
5. [Wat staat er in de map?](#5-wat-staat-er-in-de-map)
6. [Later iets veranderen](#6-later-iets-veranderen)
7. [Terugdraaien als het misgaat](#7-terugdraaien-als-het-misgaat)
8. [Uitleg bij de slimme extra's](#8-uitleg-bij-de-slimme-extras)
9. [Alle opties](#9-alle-opties)
10. [Zonder venster werken (opdrachtregel)](#10-zonder-venster-werken-opdrachtregel)
11. [Hulp bij problemen](#11-hulp-bij-problemen)
12. [Woordenlijst](#12-woordenlijst)
13. [Veiligheid en privacy](#13-veiligheid-en-privacy)
14. [Status: wat is getest en wat niet](#14-status-wat-is-getest-en-wat-niet)
15. [Voor ontwikkelaars](#15-voor-ontwikkelaars)

---

## 1. Wat is dit?

**NixOS** is een Linux-systeem dat je instelt met tekstbestanden: daarin staat welk bureaublad
je wilt, welke programma's er op staan, hoe je netwerk werkt, enzovoort. Dat is krachtig
(je kunt altijd terug naar een eerdere versie) maar voor beginners lastig om mee te starten.

**Deze configurator** is een vragenlijst in een venster. Jij kiest, het programma schrijft
de bestanden. Je krijgt:

- bestanden die netjes zijn opgedeeld per onderwerp (opstarten, netwerk, bureaublad, ...);
- uitleg als commentaar in de bestanden zelf;
- een voorbeeldweergave die meteen laat zien wat je keuzes opleveren;
- een controle voordat je iets toepast.

**Wat het programma níet doet:** het verandert zelf niets aan je computer. Het schrijft alleen
bestanden in een map. Pas als jij zelf het toepassen-commando uitvoert (stap 4.9), verandert je systeem.
En ook dan kun je terug (zie [hoofdstuk 7](#7-terugdraaien-als-het-misgaat)).

---

## 2. Voordat je begint

### Wat heb je nodig?

- Een computer waarop **NixOS al is geïnstalleerd** (download en uitleg: <https://nixos.org/download>).
  De grafische installer is het makkelijkst. Dit programma is voor ná de installatie.
- Een internetverbinding.
- Een **terminal**. Zoek in je programmamenu naar "Terminal", "Console" of "Konsole".

### Drie dingen opzoeken (5 minuten, doe dit echt)

Je gaat straks je hele systeem opnieuw laten beschrijven. Zorg dat de nieuwe beschrijving
overeenkomt met je huidige systeem, anders kun je na het toepassen niet meer inloggen of
start je computer niet. Typ de commando's hieronder in je terminal en **schrijf de antwoorden op**.

| Wat | Commando | Waarvoor je het gebruikt |
|---|---|---|
| Je gebruikersnaam | `whoami` | Pagina *Gebruiker*. **Moet precies gelijk zijn.** |
| Je computernaam | `hostname` | Pagina *Systeem*, veld *Computernaam* |
| Je installatieversie | `grep stateVersion /etc/nixos/configuration.nix` | Pagina *Systeem*, veld *Installatieversie*. Bijvoorbeeld `25.11`. |
| UEFI of oude BIOS? | `[ -d /sys/firmware/efi ] && echo UEFI \|\| echo BIOS` | Pagina *Opstarten*, veld *Bootloader* |

Bewaar daarnaast een kopie van je huidige instellingen, voor het geval je er later iets uit wilt halen:

```
cp /etc/nixos/configuration.nix ~/configuration.nix.oud
```

> **Waarom precies dezelfde gebruikersnaam?** NixOS beheert de gebruikers die in de
> configuratie staan. Staat jouw huidige gebruiker er straks niet in, dan kan NixOS dat account
> verwijderen (je bestanden in je thuismap blijven staan). Gebruik dus dezelfde naam, of maak
> bewust een nieuwe gebruiker aan en stel daarvoor een wachtwoord in (zie stap 4.10).
>
> **Waarom de installatieversie overnemen?** Het getal (`stateVersion`) vertelt NixOS met welke
> versie jouw systeem is geïnstalleerd, zodat bestaande gegevens niet kapotgaan.
> Het is **geen** versie die je bij een upgrade verhoogt.

---

## 3. Het programma starten

Kies één van deze manieren. Optie A is het makkelijkst.

### Optie A: één commando (aanbevolen)

Plak dit in je terminal en druk op Enter:

```
nix --extra-experimental-features "nix-command flakes" run github:henrydenhengst/nixos-gui-configurator
```

De eerste keer downloadt Nix wat het nodig heeft; dat kan een paar minuten duren.
Daarna opent het venster. Er wordt niets permanent geïnstalleerd.

### Optie B: eerst downloaden, dan starten

```
nix-shell -p git --run "git clone https://github.com/henrydenhengst/nixos-gui-configurator ~/nixos-gui-configurator"
cd ~/nixos-gui-configurator
nix-shell --run "python3 -m nixos_configurator"
```

### Optie C: geen venster (bijvoorbeeld via SSH)

Zie [hoofdstuk 10](#10-zonder-venster-werken-opdrachtregel).

> **Het venster opent niet?** Zie [hoofdstuk 11](#11-hulp-bij-problemen). Meestal ontbreekt GTK 4
> of libadwaita; optie A en B regelen die vanzelf.

---

## 4. Stap voor stap: van keuzes naar een werkend systeem

Het venster heeft **links een lijst met pagina's** en **rechts een voorbeeld** van de bestanden
die je keuzes opleveren. Bovenin staan drie knoppen: *Voorbeeld* (rechterkant aan/uit),
*Controleer* en *Schrijf uit*.

### 4.1 Systeem

Vul de computernaam, tijdzone, taal en toetsenbordindeling in. Neem de **computernaam** en de
**installatieversie** over uit je lijstje van hoofdstuk 2.

### 4.2 Opstarten

Kies de bootloader die bij je systeem past: *systemd-boot (UEFI)* of *GRUB (UEFI)* als het
commando uit hoofdstuk 2 `UEFI` zei, anders *GRUB (oudere BIOS)*. Bij BIOS moet je ook de
schijf invullen, bijvoorbeeld `/dev/sda` (de hele schijf, niet `/dev/sda1`).
Twijfel je? Kijk wat er nu in `/etc/nixos/configuration.nix` staat bij `boot.loader`.

### 4.3 Netwerk

Laat *NetworkManager* aan, anders raak je je wifi kwijt. Laat de *Firewall* aan.

### 4.4 Bureaublad

Kies je bureaublad. Twijfel je? **GNOME** of **KDE Plasma** zijn de gewone keuzes.
*Hyprland* en *niri* zijn geavanceerd: ze starten leeg, zonder menu's, en je bedient ze met
sneltoetsen. Kies die alleen als je daar bewust voor kiest.

### 4.5 Hardware, Gebruiker

Videokaart: laat *Automatisch* staan, tenzij je een NVIDIA-kaart hebt.
Gebruiker: **zelfde gebruikersnaam als nu** (zie hoofdstuk 2).

### 4.6 Programma's, AI-agents, Gereedschap, Dotfiles, Services

Vink aan wat je wilt. Alles is optioneel. Staat er iets in het voorbeeld rechts dat je niet wilt,
zet het dan uit. Uitleg over de slimme extra's staat in [hoofdstuk 8](#8-uitleg-bij-de-slimme-extras).

### 4.7 Controleer

Druk op **Controleer**. Het programma test dan of de bestanden kloppen.
Eerst een snelle syntaxiscontrole. Daarna, als je op NixOS zit, een zogeheten *dry-build*:
NixOS rekent uit of de hele configuratie bij jouw versie van NixOS werkt, zonder iets te
veranderen. Dat kan een paar minuten duren.

- **Groen / geslaagd:** je kunt door.
- **Rood / mislukt:** lees de melding. Staat er "does not exist" of "missing" bij een naam,
  zet dan de bijbehorende keuze uit en probeer opnieuw. Zie ook [hoofdstuk 11](#11-hulp-bij-problemen).

### 4.8 Schrijf uit

Druk op **Schrijf uit**. De bestanden komen in de map die je bij *Nix en uitvoer* hebt
gekozen (standaard `~/nixos-config`, dat is de map `nixos-config` in je thuismap).
Er verschijnt een venster met een samenvatting en **het commando om toe te passen**.
Dat commando staat al op je klembord.

Staat je bestaande `hardware-configuration.nix` in `/etc/nixos/`? Dan kopieert het programma die
automatisch mee. Zo niet, dan krijg je een melding met het commando om hem aan te maken.

### 4.9 Toepassen

Open een terminal en plak het commando (Ctrl+Shift+V). Het ziet er zo uit:

```
sudo nixos-rebuild switch --flake '/home/jij/nixos-config#computernaam'
```

**Voorzichtige versie, aanbevolen bij je eerste keer:** vervang `switch` door `test`.

```
sudo nixos-rebuild test --flake '/home/jij/nixos-config#computernaam'
```

Dan wordt de nieuwe configuratie meteen actief, maar niet permanent. Start je de computer opnieuw
op, dan ben je weer terug bij hoe het was. Werkt alles zoals je wilt? Voer dan het
commando met `switch` uit om het vast te leggen.

Wacht tot het klaar is. Dat kan lang duren: er wordt veel gedownload.
Bij een nieuwe kernel is een herstart nodig (`reboot`).

> **Staat je map in een git-repository?** Dan ziet Nix alleen bestanden die git kent.
> Voer eerst `git -C ~/nixos-config add -A` uit. Heb je geen git-repository? Dan hoef je niets te doen.

### 4.10 Wachtwoord instellen (alleen bij een nieuwe gebruiker)

Een gebruiker die de configuratie nieuw aanmaakt heeft nog **geen wachtwoord**. Stel het in met:

```
sudo passwd gebruikersnaam
```

Gebruik je dezelfde gebruikersnaam als eerder, dan blijft je bestaande wachtwoord gewoon werken.

---

## 5. Wat staat er in de map?

```
~/nixos-config/
├── flake.nix                    vastgezette versies van NixOS (alleen als je Flake aan hebt staan)
├── configuration.nix            de "inhoudsopgave": alleen verwijzingen naar de rest + stateVersion
├── hardware-configuration.nix   jouw hardware; komt van je computer en wordt nooit aangepast
├── modules/
│   ├── boot.nix  locale.nix  network.nix  desktop.nix  hardware.nix
│   ├── users.nix  packages.nix  services.nix  tools.nix  dotfiles.nix  nix.nix
│   └── (een bestand verschijnt alleen als er iets in moet staan)
├── custom.nix                   JOUW eigen aanpassingen; het programma overschrijft dit nooit
├── home.nix, home-custom.nix    alleen bij Home Manager; home-custom.nix is van jou
└── .nixos-configurator.json     je keuzes, zodat je later verder kunt
```

**Belangrijkste regel:** bewerk de bestanden in `modules/` niet met de hand. Ze worden bij elke
keer *Schrijf uit* opnieuw gemaakt, en je wijzigingen zijn dan weg. Wil je iets toevoegen
wat de configurator niet kent? Zet het in **`custom.nix`**. Dat bestand is van jou
(bij Home Manager: `home-custom.nix`).

---

## 6. Later iets veranderen

1. Start het programma opnieuw ([hoofdstuk 3](#3-het-programma-starten)). Je vorige keuzes staan er weer.
2. Pas aan wat je wilt.
3. *Controleer*, *Schrijf uit*, en pas het commando opnieuw toe.

Het programma bewaart je keuzes in `~/.config/nixos-configurator/preferences.json` en in je
uitvoermap in `.nixos-configurator.json`. Dat tweede bestand kun je meenemen naar een andere
computer (zie hoofdstuk 10 over `--prefs`).

Bestanden in `modules/` die niet meer nodig zijn, worden bij het uitschrijven opgeruimd.
Bestanden die jij zelf hebt gemaakt, blijven staan.

---

## 7. Terugdraaien als het misgaat

NixOS bewaart steeds de vorige versies van je systeem. Je raakt dus niets kwijt.

**Als je computer nog opstart en je kunt inloggen:**

```
sudo nixos-rebuild switch --rollback
```

**Als het inloggen of opstarten niet meer lukt:**

1. Start de computer opnieuw op.
2. Kies in het opstartmenu (kies met de pijltjestoetsen, Enter om te bevestigen) een
   **oudere regel** onder "NixOS - All configurations" of een vorige "Generation".
3. Je zit nu in je oude systeem. Daar kun je het commando hierboven uitvoeren om dat
   ook voor altijd zo te houden.

Bestanden in je thuismap (documenten, foto's, instellingen) worden door dit alles niet gewist.

---

## 8. Uitleg bij de slimme extra's

### Hyprland en niri

Dit zijn *tegelende* vensterbeheerders: vensters rangschikken zich vanzelf naast elkaar en je
bedient alles met het toetsenbord. Kies je een van de twee, dan verschijnen er extra opties
(statusbalk, programmastarter, meldingen, schermafdrukken, klembord, schermvergrendeling).
Het programma installeert alleen de programma's. **Je eigen instellingen** (sneltoetsen,
thema, balkindeling) zijn jouw werk, het handigst via je dotfiles. De standaardconfig van Hyprland
verwacht de terminal *kitty*; die van niri verwacht *alacritty*. Die staan er daarom altijd bij.

### Dotfiles

*Dotfiles* zijn je persoonlijke instellingsbestanden (zoals de map `~/.config`). Heb je die in een
git-repository, vul dan het adres in (bijvoorbeeld `https://github.com/jij/dotfiles`).

| Keuze | Wat er gebeurt |
|---|---|
| **Home Manager** | Beheert je instellingen in Nix-bestanden. Wordt aan je flake toegevoegd; je repo is beschikbaar als `dotfiles` in `home.nix`. Vereist dat *Flake gebruiken* aan staat. Bestaande bestanden die in de weg zitten krijgen de extensie `.backup`. |
| **chezmoi, yadm, GNU Stow** | De tool wordt geïnstalleerd. Na het toepassen haal je zelf je dotfiles binnen. Het programma toont het exacte commando, bijvoorbeeld `chezmoi init --apply <adres>`. |

### AI-agents

Programma's waarmee je in de terminal met een AI werkt: Claude Code, OpenAI Codex CLI,
Gemini CLI, opencode, Aider en Goose. Node.js en uv staan er ook bij, omdat veel extra
koppelingen (MCP-servers) daarmee draaien. Claude Code is niet-vrije software; de optie
*Niet-vrije software toestaan* gaat dan vanzelf aan. Met **Ollama** draai je taalmodellen
op je eigen computer, en **Open WebUI** geeft daar een chatscherm in je browser bij.
Inloggen en API-sleutels regel je zelf; die komen nergens in de configuratie.

### Gereedschap

Sets terminalprogramma's die je kunt aanvinken: systeemdiagnose, netwerk, terminalgereedschap,
hardware- en schijfdiagnose, beveiligingsonderzoek, spelletjes, webcam, NTFS/exFAT en smartcards.
**Alleen wat bestaat, wordt geïnstalleerd:** voor elk pakket controleert Nix tijdens het bouwen
of het in jouw versie van NixOS bestaat en bruikbaar is. Zo niet, dan wordt het zonder foutmelding
overgeslagen. Staat er een naam in die anders heet dan je gewend bent (bijvoorbeeld `fd` in plaats van
`fd-find`)? Dan wordt de eerste die bestaat gebruikt.

### Automatisch updaten

Zet je dit aan, dan haalt je computer elke nacht (of elke zondag) vanzelf de nieuwste
software binnen en past die toe. Optioneel start hij daarna zelf opnieuw op als dat nodig is;
laat dat uit op een computer waar je aan werkt. Vereist *Flake gebruiken* en een vaste uitvoermap,
want de updates komen uit die map. Verplaats of verwijder je die map, dan stopt het updaten.

### Beveiligingsgereedschap

De set *Beveiligingsonderzoek* bevat scanners en onderzoekstools (zoals nmap, masscan en nikto).
Gebruik ze alleen op je eigen computers en netwerken, of met uitdrukkelijke toestemming van de eigenaar.

---

## 9. Alle opties

Dit is de volledige lijst. Hij wordt automatisch uit het programma zelf gemaakt, dus hij
klopt altijd met wat je in het venster ziet. Sommige opties verschijnen pas als ze relevant
zijn (bijvoorbeeld de schijf voor GRUB, alleen bij GRUB voor BIOS).

<!-- OPTIES:BEGIN -->
<!-- Automatisch gemaakt met: python3 -m nixos_configurator options --update-readme README.md. Niet met de hand aanpassen. -->

### Systeem

- **Computernaam**: Letters, cijfers en streepjes. Standaard: `nixos`.
- **Tijdzone**: Bv. Europe/Amsterdam of UTC. Standaard: `Europe/Amsterdam`.
- **Taal**: Keuzes: Nederlands (Nederland), Nederlands (België), English (US), English (UK), Deutsch, Français, Español, Italiano, Português (Brasil), Polski, Svenska, Türkçe. Standaard: Nederlands (Nederland).
- **Datum, valuta en maten**: Alleen invullen als dit afwijkt van de taal. Keuzes: Zelfde als de taal, Nederlands (Nederland), Nederlands (België), English (US), English (UK), Deutsch, Français, Español, Italiano, Português (Brasil), Polski, Svenska, Türkçe. Standaard: Zelfde als de taal.
- **Toetsenbordindeling**: Keuzes: US (Amerikaans), Brits, Nederlands, Belgisch, Duits, Frans, Spaans, Italiaans, Portugees, Pools, Zweeds, Turks. Standaard: US (Amerikaans).
- **Toetsenbordvariant**: Bv. intl voor US-international; leeg laten voor de standaard. Standaard: `intl`.
- **Installatieversie (stateVersion)**: De NixOS-versie waarmee dit systeem is geïnstalleerd. Niet aanpassen bij een upgrade. Standaard: `26.05`.

### Opstarten

- **Bootloader**: Keuzes: systemd-boot (UEFI), GRUB (UEFI), GRUB (oudere BIOS). Standaard: systemd-boot (UEFI).
- **Schijf voor GRUB**: De hele schijf, niet een partitie. Standaard: `/dev/sda`.
- **Kernel**: Keuzes: Standaard (stabiel), Nieuwste (betere ondersteuning voor nieuwe hardware), Zen (afgestemd op desktopgebruik). Standaard: Standaard (stabiel).
- **Gecomprimeerde swap in werkgeheugen (zram)**: Standaard: aan.

### Netwerk

- **NetworkManager (wifi en bekabeld)**: Standaard: aan.
- **Firewall**: Laat dit aan, tenzij je weet waarom niet. Standaard: aan.
- **SSH-server (inloggen op afstand)**: Standaard: uit.
- **Tailscale (VPN)**: Standaard: uit.

### Bureaublad

- **Bureaublad**: Keuzes: Geen (alleen terminal), GNOME, KDE Plasma, Cinnamon, Xfce, COSMIC, Hyprland (tegelend vensterbeheer), niri (tegelend, scrollend vensterbeheer). Standaard: GNOME.
- **Sessiebeheer met UWSM**: Start Hyprland als systemd-sessie. Aanbevolen door Hyprland zelf, maar een andere manier van opstarten. Standaard: uit.
- **Schermvergrendeling (hyprlock)**: Standaard: aan.
- **Ook X11-programma's draaien (xwayland-satellite)**: Nodig voor programma's als Steam en Discord die nog niet Wayland-native zijn. Standaard: aan.
- **Schermvergrendeling (swaylock)**: Standaard: aan.
- **Statusbalk (Waybar)**: Zonder balk zie je geen klok of werkruimtes. Standaard: aan.
- **Programmastarter (fuzzel)**: Standaard: aan.
- **Meldingen (mako)**: Standaard: aan.
- **Schermafdrukken (grim en slurp)**: Standaard: aan.
- **Klembord voor de terminal (wl-clipboard)**: Standaard: aan.

### Hardware

- **Videokaart**: Keuzes: Automatisch (Intel of AMD, open drivers), AMD (expliciet amdgpu), NVIDIA. Standaard: Automatisch (Intel of AMD, open drivers).
- **Open kernelmodule gebruiken**: Voor RTX 20-serie en nieuwer. Zet uit voor oudere kaarten. Standaard: aan.
- **Geluid (PipeWire)**: Standaard: aan.
- **Bluetooth**: Standaard: uit.
- **Printers (CUPS)**: Standaard: uit.

### Gebruiker

- **Gebruikersnaam**: Kleine letters, cijfers, _ en -. Stel het wachtwoord daarna in met: sudo passwd <naam>. Standaard: `gebruiker`.
- **Volledige naam**: Standaard: leeg.
- **Beheerder (sudo)**: Standaard: aan.
- **Shell**: Keuzes: Bash, Zsh, Fish. Standaard: Bash.

### Programma's

- **Internet en communicatie**: Firefox, Brave, Chromium, Thunderbird (e-mail), Signal, Discord (niet-vrij). Standaard aan: Firefox.
- **Kantoor en wachtwoorden**: LibreOffice, KeePassXC (wachtwoordkluis), Bitwarden.
- **Foto, video en muziek**: VLC, mpv, GIMP, Inkscape, Krita, OBS Studio, Spotify (niet-vrij).
- **Ontwikkelen**: Git, Visual Studio Code (niet-vrij), Neovim, Python 3. Standaard aan: Git.
- **Handige hulpmiddelen**: htop, btop, fastfetch, ripgrep, wget, curl, unzip, tree. Standaard aan: htop, wget, curl, unzip.
- **Media-center en emulatie**: Kodi, RetroArch met vrije emulators, RetroArch met alle emulators (niet-vrij).
- **Games**: Steam (niet-vrij).
- **Extra pakketten**: Namen van search.nixos.org, gescheiden door spaties, bv. blender audacity. Standaard: leeg.

### AI-agents

- **AI-agents voor in de terminal**: Claude Code (niet-vrij), OpenAI Codex CLI, Gemini CLI, opencode, Aider, Goose, Node.js (voor MCP-servers via npx), uv (voor MCP-servers en Python-tools via uvx).
- **Ollama (taalmodellen lokaal draaien)**: Modellen haal je daarna zelf binnen, bv. met: ollama pull llama3.2. Standaard: uit.
- **Open WebUI (chatten in de browser)**: Bereikbaar op http://localhost:8080 en alleen zinvol samen met Ollama. Standaard: uit.

### Gereedschap

- **Systeem- en procesdiagnose**: btop, lsof, strace, ncdu, file en meer. Standaard: aan.
- **Netwerk en netwerkdiagnose**: nmap, tcpdump, mtr, iperf3, dig en meer. Standaard: aan.
- **Terminalgereedschap en tekstbewerking**: bat, fd, fzf, jq, micro, tmux, pandoc en meer. Standaard: aan.
- **Hardware- en schijfdiagnose**: smartmontools, pciutils, usbutils, lshw, nvme-cli en meer. Standaard: aan.
- **Beveiligingsonderzoek**: Scanners, DNS-onderzoek, reverse engineering. Alleen op eigen systemen of met toestemming. Standaard: uit.
- **Terminalspelletjes**: nethack, angband, crawl, bsdgames en meer. Standaard: uit.
- **Webcam en video4linux**: v4l-utils en guvcview. Standaard: uit.
- **NTFS- en exFAT-ondersteuning**: Voor Windows-schijven en usb-sticks. Standaard: uit.
- **Smartcards en kaartlezers**: Zet pcscd aan, met pcsc-tools en opensc. Standaard: uit.

### Dotfiles

- **Hoe beheer je je dotfiles?**: Dotfiles zijn je persoonlijke instellingen, zoals ~/.config. Keuzes: Geen, Home Manager (declaratief, vereist flake), chezmoi, yadm, GNU Stow. Standaard: Geen.
- **Git-adres van je dotfiles**: Bv. https://github.com/jij/dotfiles. Leeg laten als je dit later doet. Standaard: leeg.

### Services

- **Docker (containers)**: Standaard: uit.
- **Flatpak (extra programma's via Flathub)**: Standaard: uit.
- **Virtuele machines (virt-manager)**: Standaard: uit.

### Nix en uitvoer

- **Niet-vrije software toestaan**: Wordt vanzelf aangezet als je iets kiest dat het nodig heeft. Standaard: uit.
- **Automatisch updaten**: Haalt de nieuwste nixpkgs op en past die toe. Vereist flake en een absolute uitvoermap. Standaard: uit.
- **Wanneer**: Keuzes: Elke nacht om 04:40, Elke zondag om 04:40. Standaard: Elke zondag om 04:40.
- **Zo nodig zelf herstarten**: Na een kernel-update. Laat dit uit op een computer waar je aan werkt. Standaard: uit.
- **Wekelijks oude versies opruimen**: Standaard: aan.
- **Opslag automatisch optimaliseren**: Standaard: aan.
- **Flake gebruiken**: Maakt ook flake.nix aan; handig voor vastgezette versies. Standaard: aan.
- **Nixpkgs-tak**: Bv. nixos-26.05 of nixos-unstable. Standaard: `nixos-26.05`.
- **Uitvoermap**: Standaard: `~/nixos-config`.

<!-- OPTIES:END -->

---

## 10. Zonder venster werken (opdrachtregel)

Handig via SSH, voor scripts, of als het venster niet start. Je start met `python3 -m nixos_configurator`
(in de map van het programma, of via `nix run ... -- <commando>` bij optie A).

| Commando | Wat het doet |
|---|---|
| `python3 -m nixos_configurator` | Opent het venster (hetzelfde als `... gui`) |
| `python3 -m nixos_configurator defaults > mijn.json` | Schrijft alle standaardkeuzes naar een bestand dat je kunt aanpassen |
| `python3 -m nixos_configurator generate --prefs mijn.json --stdout` | Toont de bestanden op het scherm, schrijft niets |
| `python3 -m nixos_configurator generate --prefs mijn.json --out ~/nixos-config` | Schrijft de bestanden en toont het commando om toe te passen |
| `python3 -m nixos_configurator check --prefs mijn.json` | Test de configuratie (syntaxis en, als het kan, een dry-build) |
| `python3 -m nixos_configurator check --prefs mijn.json --no-dry-build` | Alleen de snelle syntaxiscontrole |
| `python3 -m nixos_configurator options` | Toont alle opties |

Een voorbeeldbestand met keuzes staat in [`examples/preferences.json`](examples/preferences.json).
In zo'n bestand kun je ook `extra_users` opnemen, een lijst met extra gebruikers:

```json
"extra_users": [
  { "name": "kind", "description": "Het kind", "admin": false, "shell": "bash" }
]
```

Is een keuze ongeldig, dan stopt het programma met een duidelijke melding (exitcode 2) en schrijft het niets.

---

## 11. Hulp bij problemen

| Wat je ziet | Wat er aan de hand is en wat je doet |
|---|---|
| `experimental Nix feature 'nix-command' is disabled` | Je mist de vlaggen. Gebruik het volledige commando uit hoofdstuk 3, met `--extra-experimental-features "nix-command flakes"`. Na je eerste `switch` met *Flake gebruiken* aan staat dit permanent goed. |
| `file 'nixpkgs' was not found in the Nix search path` | Je hebt geen kanaal ingesteld. Gebruik optie A uit hoofdstuk 3. |
| Het venster opent niet, melding over `Adw`, `Gtk` of `gi` | GTK 4 of libadwaita ontbreekt. Start via optie A of B (die regelen dat), of gebruik de opdrachtregel. |
| `cannot open display` of het venster verschijnt niet via SSH | Een venster heeft een scherm nodig. Gebruik via SSH de opdrachtregel (hoofdstuk 10). |
| `path '...' is not tracked by Git` of `file ... not found` bij het toepassen | Je map is een git-repository. Voer `git -C ~/nixos-config add -A` uit en probeer opnieuw. |
| `hardware-configuration.nix ontbreekt` | Maak hem aan: `nixos-generate-config --show-hardware-config > ~/nixos-config/hardware-configuration.nix` |
| *Controleer* meldt `attribute 'xxx' missing` of `option ... does not exist` | Dat pakket of die optie bestaat niet in jouw versie van NixOS. Zet de bijbehorende keuze uit, of kies bij *Nixpkgs-tak* een andere versie, en probeer opnieuw. Meld het gerust als het een fout in het programma lijkt. |
| `has an unfree license ... refusing to evaluate` | Je hebt een pakket met een niet-vrije licentie, bijvoorbeeld via *Extra pakketten*. Zet *Niet-vrije software toestaan* aan. |
| `Home Manager: zet "Flake gebruiken" aan` of `Automatisch updaten: ...` | Die twee functies vereisen een flake. Zet *Flake gebruiken* aan bij *Nix en uitvoer*. |
| Na het toepassen kun je niet meer inloggen | Je gebruikersnaam wijkt af, of een nieuwe gebruiker heeft nog geen wachtwoord. Draai terug (hoofdstuk 7). |
| Je wifi werkt niet meer | Staat *NetworkManager* uit? Zet hem aan. Of draai terug (hoofdstuk 7). |
| Het opstartmenu raakt vol of `/boot` zit vol | Het programma bewaart standaard maximaal 10 versies. Zet *Wekelijks oude versies opruimen* aan. |
| `Git tree ... is dirty` | Alleen een waarschuwing; je kunt hem negeren. |

**Komt je er niet uit?** Maak een melding aan op
<https://github.com/henrydenhengst/nixos-gui-configurator/issues> en plak de volledige
foutmelding erbij, plus welke keuzes je had aangezet.

---

## 12. Woordenlijst

| Woord | Betekenis |
|---|---|
| **NixOS** | Een Linux-systeem dat je met tekstbestanden instelt. |
| **Configuratie** | Alle bestanden samen die beschrijven hoe je systeem eruitziet. |
| **Toepassen / switch** | NixOS laten bouwen en activeren wat in de configuratie staat. |
| **Rollback** | Terug naar de vorige werkende versie van je systeem. |
| **Flake** | Een manier om precies vast te leggen welke versies van alles je gebruikt. Zo wordt je systeem herhaalbaar. |
| **nixpkgs** | De grote verzameling programma's van NixOS. De *tak* (bijvoorbeeld `nixos-26.05`) is de versie. |
| **Module** | Eén bestand in `modules/` over één onderwerp. |
| **stateVersion** | Het getal van de versie waarmee je systeem is geïnstalleerd. Niet verhogen bij een upgrade. |
| **Niet-vrije software (unfree)** | Programma's met een gesloten licentie, zoals Steam, Spotify of Claude Code. Je moet ze apart toestaan. |
| **Dry-build** | Uitrekenen of een configuratie werkt, zonder iets te veranderen. |
| **Dotfiles** | Je persoonlijke instellingsbestanden, meestal in `~/.config` of beginnend met een punt. |
| **Home Manager** | Een hulpmiddel om je dotfiles en gebruikersinstellingen met Nix te beheren. |
| **Wayland** | De moderne manier waarop Linux vensters tekent (opvolger van X11). |
| **UEFI / BIOS** | Twee soorten opstartsoftware in een computer. Nieuwere computers hebben UEFI. |

---

## 13. Veiligheid en privacy

- Het programma **verstuurt niets** en maakt zelf geen verbinding met internet. Alleen Nix zelf
  downloadt programma's als jij een controle of het toepassen uitvoert.
- Het schrijft alleen in je uitvoermap en in `~/.config/nixos-configurator/preferences.json`.
- Het draait als jijzelf, niet als beheerder. Alleen het toepassen-commando gebruikt `sudo`.
- Wachtwoorden en API-sleutels worden nergens opgeslagen.
- Wat je in tekstvelden typt (zoals een volledige naam) wordt veilig in de bestanden gezet.
  Rare tekens worden onschadelijk gemaakt, zodat invoer nooit extra Nix-code kan worden.

---

## 14. Status: wat is getest en wat niet

Dit is een **prototype**. Eerlijk overzicht:

| Onderdeel | Status |
|---|---|
| De bestanden die het programma maakt | Getest: 60+ automatische tests, inclusief een syntaxiscontrole met Nix voor elke keuze |
| Overslaan van pakketten die niet bestaan | Getest op een nagemaakte pakketlijst |
| Het venster (GTK 4) | **Geschreven, maar nog niet gestart** op een echt NixOS-systeem |
| `nix run` en de flake van het programma zelf | **Alleen de syntaxis is gecontroleerd**; nog niet gebouwd |
| Echte pakket- en optienamen in nixpkgs | **Niet gecontroleerd** tegen een echte nixpkgs. *Controleer* op NixOS doet dat wel. |
| Automatisch updaten | Geschreven, nog niet op een echte machine gedraaid |

Dus: begin op een computer of virtuele machine waar je niet bang bent om iets mis te laten gaan,
gebruik eerst `nixos-rebuild test` in plaats van `switch`, en meld wat niet klopt.

**Bekende beperkingen**

- In het venster kun je één hoofdgebruiker instellen. Meer gebruikers kan via `extra_users` in een JSON-bestand.
- Home Manager geldt alleen voor die hoofdgebruiker.
- Ollama gebruikt de standaardinstelling. Wil je GPU-versnelling (CUDA of ROCm), zet dat dan in `custom.nix`.
- Het programma leest handmatige wijzigingen in `modules/` niet terug. Eigen aanpassingen horen in `custom.nix`.
- Alle teksten zijn Nederlands.
- Niet ingebouwd: schijven indelen (partitioneren), en een knop die zelf het toepassen-commando uitvoert.

---

## 15. Voor ontwikkelaars

```
nixos_configurator/
├── options.py     het schema: alle opties, in één bron van waarheid
├── generator.py   zet voorkeuren om in Nix-bestanden, valideert en schrijft
├── check.py       syntaxiscontrole en dry-build
├── gui.py         de GTK 4 / libadwaita-interface (bouwt zich op uit het schema)
├── cli.py         de opdrachtregel
└── docs.py        maakt de optielijst voor dit bestand
tests/             unittest-tests
flake.nix          pakket, app en ontwikkelomgeving van het programma zelf
shell.nix          ontwikkelomgeving zonder flakes
```

**Ontwikkelomgeving:** `nix develop` (met flakes) of `nix-shell`.
**Tests draaien:** `python3 -m unittest discover -s tests` (de Nix-controles worden overgeslagen
als `nix-instantiate` ontbreekt).

**Een optie toevoegen:**

1. Voeg in `options.py` een `Field` toe (of een `Package` in de catalogus).
2. Schrijf in `generator.py` de Nix-uitvoer ervoor, en validatie als de invoer vrije tekst is.
3. Voeg een test toe in `tests/test_generator.py`.
4. Werk de optielijst in dit bestand bij: `python3 -m nixos_configurator options --update-readme README.md`.
   Een test controleert dat dit gedaan is.

Het venster past zich vanzelf aan; daar hoef je niets voor te schrijven.

**Ontwerpkeuzes**

- *Eenrichtingsverkeer:* het programma schrijft, maar leest geen handmatig aangepaste Nix terug.
- *Veilig tegen rare invoer:* namen worden gevalideerd en vrije tekst wordt geëscaped (`"`, `\`, `${`).
- *Een Nix-attribuut mag maar één keer per bestand:* waar dat kon botsen (zoals `environment.systemPackages`)
  wordt alles tot één lijst samengevoegd.

**Licentie:** nog niet gekozen.
