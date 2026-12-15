"""Ready setups: YAML files in `nvmt/setup_files`, each with an honest `tested_on`."""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import yaml

from .errors import ConfigError

FOLDER = Path(__file__).with_name("setup_files")


@dataclass(frozen=True)
class Setup:
    """name, what it is for, what it was tested on, the sensors it expects, and its file."""
    name: str
    use: str
    tested_on: str
    sensors: tuple
    path: Path


def names() -> list:
    """Names of the ready setups."""
    return sorted(p.stem for p in FOLDER.glob("*.yaml"))


def _read(name) -> dict:
    if not isinstance(name, str) or name not in names():
        raise ConfigError(f"There is no setup {name!r}. Use one of: {', '.join(names())}. "
                          "`nvmt setups` explains them.")
    return yaml.safe_load((FOLDER / f"{name}.yaml").read_text(encoding="utf-8"))


def load_setup(name: str) -> dict:
    """The content of a ready setup, without its `about` lines."""
    return {k: v for k, v in _read(name).items() if k != "about"}


def setups() -> list:
    """Every ready setup as a `Setup`. Print them with `nvmt setups`."""
    out = []
    for n in names():
        d = _read(n)
        need = tuple(k for k in ("imu", "gps", "mag", "baro", "wheel", "steering") if k in d)
        out.append(Setup(n, d["about"]["use"], d["about"]["tested_on"], need, FOLDER / f"{n}.yaml"))
    return sorted(out, key=lambda s: ("simulation only" in s.tested_on, s.name))


def table() -> str:
    """The setups in plain words."""
    return "\n\n".join(f"{s.name}   needs: {', '.join(s.sensors)}\n  {s.use}\n  Tested on: {s.tested_on}"
                       for s in setups())
