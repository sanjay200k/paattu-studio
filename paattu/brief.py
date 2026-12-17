"""Song brief: load + validate a YAML brief with pydantic."""
from __future__ import annotations

import re
import unicodedata
from pathlib import Path
from typing import Literal

import yaml
from pydantic import BaseModel, Field, field_validator, model_validator

from . import config
from .presets import Preset, list_preset_names, load_preset

Language = Literal["tamil", "tanglish", "both"]
Length = Literal["intro", "short", "full"]
Vocal = Literal["male", "female", "none"]


class Brief(BaseModel):
    recipient_name: str = ""
    tamil_name: str = ""  # recipient name in Tamil script, e.g. பிரியா (optional)
    pronunciation: str = ""
    occasion: str = ""
    relationship: str = ""
    memories: list[str] = Field(default_factory=list)
    mood: str = "happy"
    preset: str
    language: Language = "tamil"
    length: Length | None = None
    vocal: Vocal = "female"
    bpm: int | None = Field(default=None, ge=40, le=220)
    title: str = ""
    notes: str = ""

    @field_validator("recipient_name", "tamil_name", "pronunciation", "occasion", "relationship", "mood", "title", "notes")
    @classmethod
    def _strip(cls, v: str) -> str:
        return (v or "").strip()

    @field_validator("memories")
    @classmethod
    def _clean_memories(cls, v: list[str]) -> list[str]:
        return [m.strip() for m in v if m and m.strip()]

    @field_validator("preset")
    @classmethod
    def _preset_exists(cls, v: str) -> str:
        v = v.strip()
        if v not in list_preset_names():
            raise ValueError(f"unknown preset '{v}'. Available: {', '.join(list_preset_names())}")
        return v

    @model_validator(mode="after")
    def _check(self) -> "Brief":
        p = self.preset_obj
        if self.length is None:
            self.length = p.default_length
        if p.instrumental:
            self.vocal = "none"
            return self
        if self.vocal == "none":
            raise ValueError(f"preset '{self.preset}' has vocals; set vocal to male or female")
        if not self.recipient_name:
            raise ValueError("recipient_name is required for vocal songs")
        if len(self.memories) != 3:
            raise ValueError(f"memories must contain exactly 3 items (got {len(self.memories)})")
        if not self.pronunciation:
            self.pronunciation = self.recipient_name
        return self

    @property
    def preset_obj(self) -> Preset:
        return load_preset(self.preset)

    @property
    def instrumental(self) -> bool:
        return self.preset_obj.instrumental

    @property
    def target_seconds(self) -> int:
        return config.LENGTH_SECONDS[self.length or "short"]

    @property
    def effective_bpm(self) -> int:
        return self.bpm or self.preset_obj.bpm

    @property
    def structure(self) -> list[str]:
        return self.preset_obj.structure_for(self.length or "short")

    @property
    def slug(self) -> str:
        base = self.recipient_name or self.title or self.preset
        return slugify(f"{self.preset}-{base}")


def slugify(text: str) -> str:
    text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()
    text = re.sub(r"[^a-zA-Z0-9]+", "-", text).strip("-").lower()
    return text[:48] or "song"


def load_brief(path: str | Path) -> Brief:
    path = Path(path)
    if not path.exists():
        raise FileNotFoundError(path)
    data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    return Brief.model_validate(data)


def save_brief(brief: Brief, path: str | Path) -> Path:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    data = brief.model_dump(exclude_defaults=False)
    path.write_text(yaml.safe_dump(data, allow_unicode=True, sort_keys=False), encoding="utf-8")
    return path
