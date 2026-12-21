"""Commandoregel: handig voor scripts, tests en als je geen GUI hebt."""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

from .check import run_checks
from .generator import (
    PrefsError,
    apply_command,
    generate,
    merge_defaults,
    next_steps,
    unknown_keys,
    write_files,
)
from .options import default_prefs


def _load(path: str | None) -> dict:
    if not path:
        return default_prefs()
    raw = json.loads(Path(path).read_text(encoding="utf-8"))
    for key in unknown_keys(raw):
        print(f"Waarschuwing: onbekende instelling {key!r} genegeerd", file=sys.stderr)
    return merge_defaults(raw)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="nixos-configurator")
    sub = parser.add_subparsers(dest="cmd")

    g = sub.add_parser("generate", help="schrijf de configuratie uit")
    g.add_argument("--prefs", help="JSON-bestand met voorkeuren (standaard: de defaults)")
    g.add_argument("--out", help="uitvoermap (standaard: output_dir uit de voorkeuren)")
    g.add_argument("--stdout", action="store_true", help="toon de bestanden i.p.v. ze te schrijven")

    c = sub.add_parser("check", help="controleer syntaxis (en met nixos-rebuild ook de inhoud)")
    c.add_argument("--prefs")
    c.add_argument("--no-dry-build", action="store_true")

    sub.add_parser("defaults", help="toon de standaardvoorkeuren als JSON")
    sub.add_parser("gui", help="start de grafische interface")
    o = sub.add_parser("options", help="toon alle opties die de configurator kent")
    o.add_argument("--update-readme", metavar="PAD", help="schrijf de lijst in dit README-bestand")

    args = parser.parse_args(argv)
    cmd = args.cmd or "gui"

    if cmd == "defaults":
        print(json.dumps(default_prefs(), indent=2, ensure_ascii=False))
        return 0

    if cmd == "options":
        from . import docs

        if args.update_readme:
            changed = docs.update_readme(Path(args.update_readme))
            print("README bijgewerkt." if changed else "README was al actueel.")
        else:
            print(docs.options_markdown())
        return 0

    if cmd == "gui":
        try:
            from .gui import main as gui_main
        except (ImportError, ValueError) as exc:
            print(
                f"De GUI kan niet starten ({exc}).\n"
                "Zorg voor PyGObject, GTK 4 en libadwaita, bv. met: nix-shell",
                file=sys.stderr,
            )
            return 1
        return gui_main()

    try:
        prefs = _load(args.prefs)
        if cmd == "check":
            result = run_checks(prefs, dry_build=not args.no_dry_build)
            print(result.text)
            return 0 if result.ok else 1

        files = generate(prefs)
        if args.stdout:
            for f in files:
                print(f"===== {f.path} =====\n{f.content}")
            return 0
        out = Path(os.path.expanduser(args.out or prefs["output_dir"]))
        report = write_files(files, out, prefs)
        print(report.summary())
        print(f"\nToepassen met:\n  {apply_command(out, prefs)}")
        steps = next_steps(prefs)
        if steps:
            print("\nDaarna:")
            for step in steps:
                print(f"  - {step}")
        return 0
    except PrefsError as exc:
        print("De voorkeuren zijn niet geldig:", file=sys.stderr)
        for err in exc.errors:
            print(f"  - {err}", file=sys.stderr)
        return 2
    except (OSError, json.JSONDecodeError) as exc:
        print(f"Fout: {exc}", file=sys.stderr)
        return 1
