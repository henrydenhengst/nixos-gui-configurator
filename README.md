# NixOS Configurator (prototype)

Kies je voorkeuren in een GUI; de configurator schrijft daar een nette, modulaire
NixOS-configuratie van uit.

```
~/nixos-config/
├── flake.nix                    (optioneel)
├── configuration.nix            alleen imports + stateVersion
├── hardware-configuration.nix   jouw hardware, wordt nooit aangepast
├── modules/
│   ├── boot.nix  locale.nix  network.nix  desktop.nix  hardware.nix
│   └── users.nix  packages.nix  services.nix  tools.nix  dotfiles.nix  nix.nix   (alleen als er iets in staat)
├── custom.nix                   van jou, wordt nooit overschreven
├── home.nix                     alleen met Home Manager
├── home-custom.nix              alleen met Home Manager; van jou, wordt nooit overschreven
└── .nixos-configurator.json     je voorkeuren (om later verder te gaan)
```

## Starten

Op NixOS, met de GUI:

```
nix-shell --run "python3 -m nixos_configurator"
```

Zonder GUI (alleen Python 3 nodig):

```
python3 -m nixos_configurator defaults > mijn.json     # standaardvoorkeuren
python3 -m nixos_configurator generate --prefs mijn.json --stdout
python3 -m nixos_configurator generate --prefs mijn.json --out ~/nixos-config
python3 -m nixos_configurator check --prefs mijn.json
```

## Toepassen

Na het uitschrijven toont de app het commando en zet het op je klembord:

```
sudo nixos-rebuild switch --flake '/home/jij/nixos-config#computernaam'
```

Zonder flake gebruikt het `-I nixos-config=.../configuration.nix`. Draai eerst
"Controleer" (of `check`): dat test de syntaxis en, als `nixos-rebuild` er is,
doet een `dry-build`. Rollback blijft gewoon mogelijk via het bootmenu.

Zit je uitvoermap in een git-repository, voeg de bestanden dan toe met `git add`;
flakes zien alleen bestanden die git kent.

## Tegelende bureaubladen: Hyprland en niri

Kies je Hyprland of niri, dan verschijnen er extra opties.

- **Hyprland:** UWSM-sessiebeheer (aan/uit) en schermvergrendeling met hyprlock.
- **niri:** X11-programma's via xwayland-satellite en schermvergrendeling met swaylock.
- **Beide:** Waybar, fuzzel, mako, grim en slurp, en wl-clipboard.

De configurator installeert alleen de programma's. De standaardconfig van Hyprland
verwacht kitty en die van niri alacritty, dus die staan er altijd bij. Je eigen
instellingen (toetsen, thema, balkindeling) horen in je dotfiles.

## Gereedschap

Op de pagina Gereedschap zet je sets terminalprogramma's aan: systeem- en procesdiagnose,
netwerk, terminalgereedschap en tekstbewerking, hardware- en schijfdiagnose, beveiligingsonderzoek,
terminalspelletjes, webcam (video4linux), NTFS en exFAT, en smartcards (pcscd).

Elk pakket wordt in `modules/tools.nix` pas bij het bouwen gecontroleerd. Bestaat een naam niet in
jouw nixpkgs (of is hij verwijderd, kapot of niet-vrij zonder toestemming), dan slaat Nix hem
over en gaat de rest gewoon door. Namen die in Debian anders heten staan met een alternatief,
bijvoorbeeld `fd` of `fd-find`: het eerste dat bestaat wint.

## Automatisch updaten

Onder Nix en uitvoer zet je automatisch updaten aan, elke nacht of elke zondag, met of zonder
herstarten. Dit gebruikt `system.autoUpgrade` en haalt telkens de nieuwste nixpkgs op zonder
je lock-file te veranderen. Het vereist een flake en een absolute uitvoermap (of `~/...`).
Heeft de computer geen vaste uitvoermap meer, dan stopt het updaten.

## Dotfiles

Op de pagina Dotfiles kies je hoe je je persoonlijke instellingen beheert.

| Keuze | Wat er gebeurt |
|---|---|
| Home Manager | Voegt Home Manager toe aan de flake (de tak volgt je nixpkgs-tak) en schrijft `home.nix` en `home-custom.nix`. Met een git-adres komt je repo als `dotfiles` beschikbaar in `home.nix`. Vereist flake. |
| chezmoi, yadm, GNU Stow | Installeert de tool en git. Na het toepassen haal je je repo zelf binnen; de exacte opdracht staat in de uitleg na het uitschrijven. |

Home Manager geeft bestaande bestanden die in de weg zitten de extensie `.backup`,
zodat de eerste `switch` niet vastloopt op je oude dotfiles.

## AI-agents

Op de pagina AI-agents kies je terminalagents: Claude Code, OpenAI Codex CLI, Gemini CLI,
opencode, Aider en Goose. Daarnaast staan er Node.js en uv, omdat veel MCP-servers
met `npx` of `uvx` draaien. Claude Code is niet-vrije software, dus
`allowUnfree` gaat dan vanzelf aan. Je kunt ook Ollama aanzetten voor lokale modellen,
met Open WebUI als chatscherm in de browser.

Inloggen en API-sleutels regel je zelf; de configurator slaat die nergens op.

## Ontwerpkeuzes

- **Eenrichtingsverkeer.** De GUI schrijft; ze leest geen handmatig aangepaste
  Nix terug. Eigen aanpassingen horen in `custom.nix`.
- **Geen Nix-parser nodig.** Voorkeuren staan als JSON; de generator bouwt de Nix-code.
- **Veilig tegen rare invoer.** Namen worden gevalideerd, vrije tekst wordt
  geëscaped (`"`, `\`, `${`), zodat invoer nooit extra Nix-code wordt.
- **Oude gegenereerde modules** die niet meer nodig zijn worden opgeruimd (alleen
  bestanden met de gegenereerd-door-koptekst; jouw eigen bestanden blijven staan).
- **Uitbreiden:** een optie is één `Field` in `options.py` plus een paar regels in
  `generator.py`. De GUI past zich vanzelf aan.

## Bekende beperkingen

- De GUI is geschreven maar nog niet gedraaid; er was geen GTK4 beschikbaar om te testen.
- De gegenereerde optienamen zijn niet geëvalueerd tegen een echte nixpkgs. Gebruik
  daarvoor "Controleer" op NixOS en meld wat niet klopt.
- Alleen één hoofdgebruiker in de GUI; meer gebruikers kan via `extra_users` in het JSON-bestand.
- Interface en teksten zijn Nederlands; vertalen kan later via gettext.
- Home Manager geldt alleen voor de hoofdgebruiker.
- Automatisch updaten is geschreven maar nog niet op een echte machine gedraaid.
- Ollama gebruikt de standaardinstelling van nixpkgs. Wil je GPU-versnelling (CUDA of ROCm), zet dat dan in `custom.nix`.
- Nog niet ingebouwd: partitioneren, een knop die zelf `switch` uitvoert.

## Tests

```
python3 -m unittest discover -s tests
```
