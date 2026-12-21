"""Maakt de optielijst voor de README uit het schema, zodat uitleg en app nooit uit elkaar lopen.

    python3 -m nixos_configurator options                         # toon de lijst
    python3 -m nixos_configurator options --update-readme README.md
"""

from __future__ import annotations

from pathlib import Path

from .options import CATALOG, SCHEMA, Field

BEGIN = "<!-- OPTIES:BEGIN -->"
NOTE = "<!-- Automatisch gemaakt met: python3 -m nixos_configurator options --update-readme README.md. Niet met de hand aanpassen. -->"
END = "<!-- OPTIES:END -->"

_PACKAGES = {pk.attr: pk for _c, pkgs in CATALOG for pk in pkgs}


def _default_text(f: Field) -> str:
    if f.kind == "bool":
        return "aan" if f.default else "uit"
    if f.kind == "choice":
        labels = dict(f.choices)
        return str(labels.get(f.default, f.default))
    return f"`{f.default}`" if f.default else "leeg"


def _field_bullet(f: Field) -> str:
    parts = []
    if f.help:
        parts.append(f"{f.help.rstrip('.')}.")
    if f.kind == "choice":
        parts.append("Keuzes: " + ", ".join(label for _v, label in f.choices) + ".")
    parts.append(f"Standaard: {_default_text(f)}.")
    return f"- **{f.label}**: " + " ".join(parts)


def _package_bullets(pending: dict[str, list[Field]]) -> list[str]:
    lines = []
    for section, fields in pending.items():
        names = []
        for f in fields:
            pk = _PACKAGES[f.key[len("pkg."):]]
            names.append(pk.label + (" (niet-vrij)" if pk.unfree else ""))
        on = [f.label for f in fields if f.default]
        tail = f" Standaard aan: {', '.join(on)}." if on else ""
        lines.append(f"- **{section}**: {', '.join(names)}.{tail}")
    return lines


def options_markdown() -> str:
    out: list[str] = []
    for group in SCHEMA:
        out.append(f"### {group.title}\n")
        pending: dict[str, list[Field]] = {}
        for f in group.fields:
            if f.key.startswith("pkg."):
                pending.setdefault(f.section, []).append(f)
                continue
            if pending:
                out.extend(_package_bullets(pending))
                pending = {}
            out.append(_field_bullet(f))
        if pending:
            out.extend(_package_bullets(pending))
        out.append("")
    return "\n".join(out).rstrip() + "\n"


def block() -> str:
    return f"{BEGIN}\n{NOTE}\n\n{options_markdown()}\n{END}"


def update_readme(path: Path) -> bool:
    """Schrijf de optielijst tussen de markeringen. Geeft True als het bestand veranderde."""
    text = path.read_text(encoding="utf-8")
    start, end = text.index(BEGIN), text.index(END) + len(END)
    new = text[:start] + block() + text[end:]
    if new == text:
        return False
    path.write_text(new, encoding="utf-8")
    return True
