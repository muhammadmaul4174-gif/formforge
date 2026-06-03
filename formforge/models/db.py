"""Database models for FormForge."""

import json
import sqlite3
import time
import uuid
from dataclasses import dataclass, field, asdict
from typing import Optional, Any


def generate_id() -> str:
    return uuid.uuid4().hex[:12]


@dataclass
class Form:
    """Form definition."""
    id: str = field(default_factory=generate_id)
    title: str = ""
    description: str = ""
    fields: list[dict] = field(default_factory=list)
    settings: dict = field(default_factory=dict)
    is_published: bool = False
    created_at: float = field(default_factory=time.time)
    updated_at: float = field(default_factory=time.time)

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_row(cls, row: tuple) -> "Form":
        return cls(
            id=row[0],
            title=row[1],
            description=row[2],
            fields=json.loads(row[3]) if row[3] else [],
            settings=json.loads(row[4]) if row[4] else {},
            is_published=bool(row[5]),
            created_at=row[6],
            updated_at=row[7],
        )


@dataclass
class Submission:
    """Form submission."""
    id: str = field(default_factory=generate_id)
    form_id: str = ""
    data: dict = field(default_factory=dict)
    metadata: dict = field(default_factory=dict)
    submitted_at: float = field(default_factory=time.time)

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_row(cls, row: tuple) -> "Submission":
        return cls(
            id=row[0],
            form_id=row[1],
            data=json.loads(row[2]) if row[2] else {},
            metadata=json.loads(row[3]) if row[3] else {},
            submitted_at=row[4],
        )


@dataclass
class Webhook:
    """Webhook configuration."""
    id: str = field(default_factory=generate_id)
    form_id: str = ""
    url: str = ""
    events: list[str] = field(default_factory=lambda: ["submission.created"])
    is_active: bool = True
    secret: str = ""
    created_at: float = field(default_factory=time.time)

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_row(cls, row: tuple) -> "Webhook":
        return cls(
            id=row[0],
            form_id=row[1],
            url=row[2],
            events=json.loads(row[3]) if row[3] else ["submission.created"],
            is_active=bool(row[4]),
            secret=row[5] or "",
            created_at=row[6],
        )


# ─── Field Type Definitions ───

FIELD_TYPES = {
    "text": {"label": "Text Input", "icon": "T", "has_options": False},
    "textarea": {"label": "Long Text", "icon": "¶", "has_options": False},
    "email": {"label": "Email", "icon": "@", "has_options": False},
    "number": {"label": "Number", "icon": "#", "has_options": False},
    "phone": {"label": "Phone", "icon": "☎", "has_options": False},
    "url": {"label": "URL", "icon": "🔗", "has_options": False},
    "date": {"label": "Date", "icon": "📅", "has_options": False},
    "time": {"label": "Time", "icon": "🕐", "has_options": False},
    "select": {"label": "Dropdown", "icon": "▼", "has_options": True},
    "radio": {"label": "Radio Choice", "icon": "◉", "has_options": True},
    "checkbox": {"label": "Checkboxes", "icon": "☑", "has_options": True},
    "rating": {"label": "Rating", "icon": "★", "has_options": False},
    "scale": {"label": "Scale (1-10)", "icon": "ᴿ", "has_options": False},
    "file": {"label": "File Upload", "icon": "📎", "has_options": False},
    "hidden": {"label": "Hidden Field", "icon": "👁", "has_options": False},
    "heading": {"label": "Heading", "icon": "H", "has_options": False},
    "paragraph": {"label": "Paragraph", "icon": "P", "has_options": False},
    "divider": {"label": "Divider", "icon": "—", "has_options": False},
    "page_break": {"label": "Page Break", "icon": "⏭", "has_options": False},
}


@dataclass
class FieldDef:
    """Single field definition in a form."""
    id: str = field(default_factory=generate_id)
    type: str = "text"
    label: str = ""
    placeholder: str = ""
    required: bool = False
    options: list[dict] = field(default_factory=list)
    validation: dict = field(default_factory=dict)
    conditional: dict = field(default_factory=dict)
    position: int = 0
    width: str = "full"  # full, half

    def to_dict(self) -> dict:
        return asdict(self)
