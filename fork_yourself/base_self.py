"""Base-self construction.

The base self is deliberately a plain JSON file on disk: a Sprite checkpoint
captures filesystem + services, not process memory, so every clone must be
able to wake up from files alone.
"""
from __future__ import annotations

import json
import re
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any


@dataclass
class BaseSelf:
    decision: str
    persona_name: str = "Maya (fictional demo persona)"
    values: list[str] = field(default_factory=list)
    constraints: list[str] = field(default_factory=list)
    budget_usd: float = 12000.0
    monthly_burn_usd: float = 2200.0
    deadline: str = "2027-01-31"
    assumptions: list[str] = field(default_factory=list)
    options: list[str] = field(
        default_factory=lambda: ["Stay", "Leap", "Leap in 6 months"]
    )

    @property
    def runway_months(self) -> float:
        if self.monthly_burn_usd <= 0:
            return 0.0
        return round(self.budget_usd / self.monthly_burn_usd, 1)

    def validate(self) -> None:
        if not isinstance(self.decision, str) or not self.decision.strip():
            raise ValueError("decision must not be empty")
        if len(self.decision) > 280:
            raise ValueError("decision must be <= 280 characters")
        if self.options != ["Stay", "Leap", "Leap in 6 months"]:
            raise ValueError("Fork Yourself MVP expects exactly 3 timelines")
        for key in ("values", "constraints", "assumptions"):
            items = getattr(self, key)
            if not isinstance(items, list) or len(items) > 12:
                raise ValueError(f"{key} must be a list of at most 12 items")
            if any(not isinstance(i, str) or len(i) > 160 for i in items):
                raise ValueError(f"{key} items must be strings <= 160 chars")
        if not (0 <= self.budget_usd <= 10_000_000):
            raise ValueError("budget_usd out of range")
        if not (0 <= self.monthly_burn_usd <= 1_000_000):
            raise ValueError("monthly_burn_usd out of range")
        if not isinstance(self.deadline, str) or len(self.deadline) > 32:
            raise ValueError("deadline must be a short date string")

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["runway_months"] = self.runway_months
        data["checkpoint_note"] = (
            "Sprite checkpoints capture "
            "filesystem and services, not process memory."
        )
        return data

    def save(self, path: str | Path) -> Path:
        self.validate()
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(self.to_dict(), indent=2) + "\n", encoding="utf-8")
        return path

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "BaseSelf":
        allowed = {f for f in cls.__dataclass_fields__}  # type: ignore[attr-defined]
        clean = {k: v for k, v in data.items() if k in allowed}
        # Accept comma-separated strings from the web form.
        for key in ("values", "constraints", "assumptions", "options"):
            if isinstance(clean.get(key), str):
                clean[key] = [p.strip() for p in clean[key].split(",") if p.strip()]
        for key in ("budget_usd", "monthly_burn_usd"):
            if key in clean:
                clean[key] = float(clean[key])
        obj = cls(**clean)
        obj.validate()
        return obj


def seeded_demo() -> BaseSelf:
    """Fictional persona only. Never seed this with a real person's data."""
    return BaseSelf(
        decision="Should I quit my job to start a company?",
        persona_name="Maya (fictional demo persona)",
        values=["autonomy", "craft", "financial calm", "time with family"],
        constraints=[
            "No external funding assumed",
            "Must keep at least 3 months of expenses in reserve",
            "Decision must be reversible or have a kill criteria",
        ],
        budget_usd=13200,
        monthly_burn_usd=2200,
        deadline="2027-01-31",
        assumptions=[
            "Current salary covers monthly burn with a small surplus",
            "First customer revenue is possible but not guaranteed by day 60",
            "A comparable job could be found again within 3 months",
        ],
    )


def slugify(text: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
    return slug[:64] or "decision"
