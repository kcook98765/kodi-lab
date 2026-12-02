"""Validated policy shared by the two retained media stores."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field

MAX_RETENTION_HOURS = 24 * 365


class RetentionPolicy(BaseModel):
    model_config = ConfigDict(strict=True, frozen=True, extra="forbid")

    hours: Annotated[int, Field(ge=0, le=MAX_RETENTION_HOURS)]
    at_capacity: bool

    @classmethod
    def form(cls, hours: str, at_capacity: str) -> RetentionPolicy:
        if not re.fullmatch(r"[0-9]{1,4}", hours) or at_capacity not in {"yes", "no"}:
            raise ValueError("invalid media retention policy")
        return cls(hours=int(hours), at_capacity=at_capacity == "yes")

    @classmethod
    def read(cls, path: Path, default_hours: int) -> RetentionPolicy:
        try:
            with path.open("rb") as stream:
                return cls.model_validate_json(stream.read(257))
        except FileNotFoundError:
            return cls(hours=default_hours, at_capacity=False)

    def expired(self, created: float, now: float) -> bool:
        return self.hours > 0 and now - created >= self.hours * 3600
