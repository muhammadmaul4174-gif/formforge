"""Database layer — SQLite storage for FormForge."""

import json
import sqlite3
import time
from pathlib import Path
from typing import Optional

from formforge.models.db import Form, Submission, Webhook


class Database:
    """SQLite database for FormForge."""

    def __init__(self, path: str = ":memory:"):
        self.path = path
        if path != ":memory:":
            Path(path).parent.mkdir(parents=True, exist_ok=True)
        self.conn = sqlite3.connect(path, check_same_thread=False)
        self.conn.execute("PRAGMA journal_mode=WAL")
        self.conn.execute("PRAGMA foreign_keys=ON")
        self._init_schema()

    def _init_schema(self):
        self.conn.executescript("""
            CREATE TABLE IF NOT EXISTS forms (
                id TEXT PRIMARY KEY,
                title TEXT NOT NULL DEFAULT '',
                description TEXT DEFAULT '',
                fields TEXT DEFAULT '[]',
                settings TEXT DEFAULT '{}',
                is_published INTEGER DEFAULT 0,
                created_at REAL NOT NULL,
                updated_at REAL NOT NULL
            );

            CREATE TABLE IF NOT EXISTS submissions (
                id TEXT PRIMARY KEY,
                form_id TEXT NOT NULL,
                data TEXT DEFAULT '{}',
                metadata TEXT DEFAULT '{}',
                submitted_at REAL NOT NULL,
                FOREIGN KEY (form_id) REFERENCES forms(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS webhooks (
                id TEXT PRIMARY KEY,
                form_id TEXT NOT NULL,
                url TEXT NOT NULL,
                events TEXT DEFAULT '["submission.created"]',
                is_active INTEGER DEFAULT 1,
                secret TEXT DEFAULT '',
                created_at REAL NOT NULL,
                FOREIGN KEY (form_id) REFERENCES forms(id) ON DELETE CASCADE
            );

            CREATE INDEX IF NOT EXISTS idx_submissions_form ON submissions(form_id);
            CREATE INDEX IF NOT EXISTS idx_submissions_time ON submissions(submitted_at);
            CREATE INDEX IF NOT EXISTS idx_webhooks_form ON webhooks(form_id);
        """)

    # ─── Forms ───

    def create_form(self, form: Form) -> Form:
        self.conn.execute(
            "INSERT INTO forms (id, title, description, fields, settings, is_published, created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (form.id, form.title, form.description, json.dumps(form.fields), json.dumps(form.settings), int(form.is_published), form.created_at, form.updated_at)
        )
        return form

    def get_form(self, form_id: str) -> Optional[Form]:
        row = self.conn.execute("SELECT * FROM forms WHERE id = ?", (form_id,)).fetchone()
        return Form.from_row(row) if row else None

    def list_forms(self, published_only: bool = False) -> list[Form]:
        if published_only:
            rows = self.conn.execute("SELECT * FROM forms WHERE is_published = 1 ORDER BY updated_at DESC").fetchall()
        else:
            rows = self.conn.execute("SELECT * FROM forms ORDER BY updated_at DESC").fetchall()
        return [Form.from_row(r) for r in rows]

    def update_form(self, form_id: str, **kwargs) -> bool:
        form = self.get_form(form_id)
        if not form:
            return False

        allowed = {"title", "description", "fields", "settings", "is_published"}
        updates = {k: v for k, v in kwargs.items() if k in allowed}
        if not updates:
            return False

        # Serialize dict/list fields
        for k in ("fields", "settings"):
            if k in updates and isinstance(updates[k], (dict, list)):
                updates[k] = json.dumps(updates[k])

        if "is_published" in updates:
            updates["is_published"] = int(updates["is_published"])

        updates["updated_at"] = time.time()
        sets = ", ".join(f"{k} = ?" for k in updates)
        vals = list(updates.values()) + [form_id]
        self.conn.execute(f"UPDATE forms SET {sets} WHERE id = ?", vals)
        return True

    def delete_form(self, form_id: str) -> bool:
        cursor = self.conn.execute("DELETE FROM forms WHERE id = ?", (form_id,))
        return cursor.rowcount > 0

    def duplicate_form(self, form_id: str) -> Optional[Form]:
        form = self.get_form(form_id)
        if not form:
            return None
        from formforge.models.db import generate_id
        new_form = Form(
            id=generate_id(),
            title=f"{form.title} (Copy)",
            description=form.description,
            fields=form.fields,
            settings=form.settings,
            is_published=False,
        )
        return self.create_form(new_form)

    # ─── Submissions ───

    def create_submission(self, submission: Submission) -> Submission:
        self.conn.execute(
            "INSERT INTO submissions (id, form_id, data, metadata, submitted_at) VALUES (?, ?, ?, ?, ?)",
            (submission.id, submission.form_id, json.dumps(submission.data), json.dumps(submission.metadata), submission.submitted_at)
        )
        return submission

    def get_submission(self, submission_id: str) -> Optional[Submission]:
        row = self.conn.execute("SELECT * FROM submissions WHERE id = ?", (submission_id,)).fetchone()
        return Submission.from_row(row) if row else None

    def list_submissions(self, form_id: str, limit: int = 100, offset: int = 0) -> list[Submission]:
        rows = self.conn.execute(
            "SELECT * FROM submissions WHERE form_id = ? ORDER BY submitted_at DESC LIMIT ? OFFSET ?",
            (form_id, limit, offset)
        ).fetchall()
        return [Submission.from_row(r) for r in rows]

    def count_submissions(self, form_id: str) -> int:
        row = self.conn.execute("SELECT COUNT(*) FROM submissions WHERE form_id = ?", (form_id,)).fetchone()
        return row[0]

    def delete_submissions(self, form_id: str) -> int:
        cursor = self.conn.execute("DELETE FROM submissions WHERE form_id = ?", (form_id,))
        return cursor.rowcount

    # ─── Webhooks ───

    def create_webhook(self, webhook: Webhook) -> Webhook:
        self.conn.execute(
            "INSERT INTO webhooks (id, form_id, url, events, is_active, secret, created_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
            (webhook.id, webhook.form_id, webhook.url, json.dumps(webhook.events), int(webhook.is_active), webhook.secret, webhook.created_at)
        )
        return webhook

    def list_webhooks(self, form_id: str) -> list[Webhook]:
        rows = self.conn.execute("SELECT * FROM webhooks WHERE form_id = ?", (form_id,)).fetchall()
        return [Webhook.from_row(r) for r in rows]

    def delete_webhook(self, webhook_id: str) -> bool:
        cursor = self.conn.execute("DELETE FROM webhooks WHERE id = ?", (webhook_id,))
        return cursor.rowcount > 0

    def get_active_webhooks(self, form_id: str, event: str) -> list[Webhook]:
        rows = self.conn.execute(
            "SELECT * FROM webhooks WHERE form_id = ? AND is_active = 1",
            (form_id,)
        ).fetchall()
        webhooks = [Webhook.from_row(r) for r in rows]
        return [w for w in webhooks if event in w.events]

    # ─── Analytics ───

    def get_analytics(self, form_id: str) -> dict:
        total = self.count_submissions(form_id)

        # Submissions per day (last 30 days)
        rows = self.conn.execute("""
            SELECT date(submitted_at, 'unixepoch') as day, COUNT(*) as cnt
            FROM submissions WHERE form_id = ?
            GROUP BY day ORDER BY day DESC LIMIT 30
        """, (form_id,)).fetchall()
        daily = [{"date": r[0], "count": r[1]} for r in rows]

        # Completion rate (submissions with non-empty data)
        complete = self.conn.execute(
            "SELECT COUNT(*) FROM submissions WHERE form_id = ? AND data != '{}'",
            (form_id,)
        ).fetchone()[0]

        return {
            "total_submissions": total,
            "completed_submissions": complete,
            "completion_rate": round(complete / total * 100, 1) if total > 0 else 0,
            "daily_submissions": daily,
        }

    def close(self):
        self.conn.close()

    def __enter__(self):
        return self

    def __exit__(self, *args):
        self.close()
