"""Controleert de gegenereerde configuratie voordat je hem toepast."""

from __future__ import annotations

import shutil
import subprocess
import tempfile
from dataclasses import dataclass, field
from pathlib import Path

from .generator import generate, merge_defaults

HARDWARE_SOURCE = Path("/etc/nixos/hardware-configuration.nix")


@dataclass
class CheckResult:
    ok: bool = True
    lines: list[str] = field(default_factory=list)

    @property
    def text(self) -> str:
        return "\n".join(self.lines)


def parse_errors(root: Path) -> list[str]:
    """Syntaxcontrole met nix-instantiate --parse op elk .nix-bestand."""
    nix = shutil.which("nix-instantiate")
    if not nix:
        return ["nix-instantiate niet gevonden"]
    errors = []
    for path in sorted(root.rglob("*.nix")):
        proc = subprocess.run([nix, "--parse", str(path)], capture_output=True, text=True, timeout=60)
        if proc.returncode != 0:
            errors.append(f"{path.relative_to(root)}:\n{proc.stderr.strip()}")
    return errors


def run_checks(prefs: dict, dry_build: bool = True) -> CheckResult:
    p = merge_defaults(prefs)
    result = CheckResult()
    files = generate(p)
    with tempfile.TemporaryDirectory(prefix="nixos-configurator-") as td:
        root = Path(td)
        for f in files:
            target = root / f.path
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(f.content, encoding="utf-8")

        if not shutil.which("nix-instantiate"):
            result.ok = False
            result.lines.append("Syntaxiscontrole niet mogelijk: nix-instantiate niet gevonden.")
            return result
        errs = parse_errors(root)
        if errs:
            result.ok = False
            result.lines.append("Syntaxisfouten:")
            result.lines.extend(errs)
            return result
        result.lines.append(f"Syntaxis van {len(files)} bestanden is in orde.")

        if not dry_build:
            return result
        if not shutil.which("nixos-rebuild"):
            result.lines.append("Volledige controle (dry-build) overgeslagen: nixos-rebuild niet gevonden.")
            return result
        if not HARDWARE_SOURCE.exists():
            result.lines.append(f"Volledige controle (dry-build) overgeslagen: {HARDWARE_SOURCE} bestaat niet.")
            return result

        (root / "hardware-configuration.nix").write_text(HARDWARE_SOURCE.read_text(encoding="utf-8"), encoding="utf-8")
        if p["flake"]:
            cmd = ["nixos-rebuild", "dry-build", "--flake", f"{root}#{p['hostname']}"]
        else:
            cmd = ["nixos-rebuild", "dry-build", "-I", f"nixos-config={root}/configuration.nix"]
        try:
            proc = subprocess.run(cmd, capture_output=True, text=True, timeout=1800)
        except subprocess.TimeoutExpired:
            result.ok = False
            result.lines.append("dry-build duurde te lang (meer dan 30 minuten).")
            return result
        if proc.returncode == 0:
            result.lines.append("dry-build gelukt: de configuratie is geldig voor jouw nixpkgs.")
        else:
            result.ok = False
            tail = (proc.stderr or proc.stdout).strip()[-3000:]
            result.lines.append("dry-build mislukt:")
            result.lines.append(tail)
    return result
