"""Music presets: style tags, bpm, structure, default length, instrumental flag."""
from __future__ import annotations

from pathlib import Path
from typing import Literal

import yaml
from pydantic import BaseModel, Field, field_validator

from . import config

SECTION_TAGS = {"intro", "verse", "pre-chorus", "chorus", "bridge", "outro", "inst", "hook"}
Length = Literal["intro", "short", "full"]


class Preset(BaseModel):
    name: str
    description: str = ""
    style_tags: str
    bpm: int = Field(ge=40, le=220)
    structure: list[str]
    default_length: Length = "short"
    instrumental: bool = False
    # Optional per-length structures; falls back to an automatic trim of `structure`.
    structures: dict[Length, list[str]] = Field(default_factory=dict)

    @field_validator("structure")
    @classmethod
    def _valid_sections(cls, v: list[str]) -> list[str]:
        bad = [s for s in v if s not in SECTION_TAGS]
        if bad:
            raise ValueError(f"unknown section(s) {bad}; allowed: {sorted(SECTION_TAGS)}")
        if not v:
            raise ValueError("structure must not be empty")
        return v

    def structure_for(self, length: Length) -> list[str]:
        if length in self.structures:
            return self.structures[length]
        if length == "full":
            return self.structure
        if length == "intro":
            return ["inst"] if self.instrumental else ["chorus"]
        if self.instrumental:
            return self.structure
        # short: first verse + first chorus (+ outro if present), roughly 60 s
        out: list[str] = []
        for want in ("intro", "verse", "chorus"):
            if want in self.structure:
                out.append(want)
        if self.instrumental and not out:
            out = self.structure[:3]
        if "outro" in self.structure:
            out.append("outro")
        return out or self.structure[:2]


def preset_path(name: str) -> Path:
    return config.PRESETS_DIR / f"{name}.yaml"


def load_preset(name: str) -> Preset:
    p = preset_path(name)
    if not p.exists():
        raise FileNotFoundError(f"preset '{name}' not found. Available: {', '.join(list_preset_names())}")
    data = yaml.safe_load(p.read_text(encoding="utf-8")) or {}
    data.setdefault("name", name)
    return Preset.model_validate(data)


def list_preset_names() -> list[str]:
    return sorted(p.stem for p in config.PRESETS_DIR.glob("*.yaml"))


def load_all() -> list[Preset]:
    return [load_preset(n) for n in list_preset_names()]
