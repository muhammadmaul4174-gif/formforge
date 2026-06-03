"""API routes for FormForge."""

import json
import time
from typing import Optional

from formforge.core.database import Database
from formforge.models.db import Form, Submission, Webhook, generate_id, FIELD_TYPES
from formforge.core.validator import FormValidator
from formforge.services.webhook import WebhookService


class FormAPI:
    """Form API handler."""

    def __init__(self, db: Database):
        self.db = db
        self.webhook_service = WebhookService()

    # ─── Forms ───

    def create_form(self, data: dict) -> dict:
        """Create a new form."""
        form = Form(
            title=data.get("title", "Untitled Form"),
            description=data.get("description", ""),
            fields=data.get("fields", []),
            settings=data.get("settings", {}),
        )
        self.db.create_form(form)
        return {"ok": True, "form": form.to_dict()}

    def get_form(self, form_id: str) -> dict:
        """Get a form by ID."""
        form = self.db.get_form(form_id)
        if not form:
            return {"ok": False, "error": "Form not found"}
        return {"ok": True, "form": form.to_dict()}

    def list_forms(self, published_only: bool = False) -> dict:
        """List all forms."""
        forms = self.db.list_forms(published_only)
        return {"ok": True, "forms": [f.to_dict() for f in forms]}

    def update_form(self, form_id: str, data: dict) -> dict:
        """Update a form."""
        success = self.db.update_form(form_id, **data)
        if not success:
            return {"ok": False, "error": "Form not found or no changes"}
        form = self.db.get_form(form_id)
        return {"ok": True, "form": form.to_dict()}

    def delete_form(self, form_id: str) -> dict:
        """Delete a form."""
        success = self.db.delete_form(form_id)
        return {"ok": True} if success else {"ok": False, "error": "Form not found"}

    def duplicate_form(self, form_id: str) -> dict:
        """Duplicate a form."""
        new_form = self.db.duplicate_form(form_id)
        if not new_form:
            return {"ok": False, "error": "Form not found"}
        return {"ok": True, "form": new_form.to_dict()}

    def publish_form(self, form_id: str) -> dict:
        """Publish a form."""
        form = self.db.get_form(form_id)
        if not form:
            return {"ok": False, "error": "Form not found"}
        self.db.update_form(form_id, is_published=True)
        return {"ok": True, "form": self.db.get_form(form_id).to_dict()}

    def unpublish_form(self, form_id: str) -> dict:
        """Unpublish a form."""
        self.db.update_form(form_id, is_published=False)
        return {"ok": True}

    # ─── Submissions ───

    def submit(self, form_id: str, data: dict, metadata: dict = None) -> dict:
        """Submit a form response."""
        form = self.db.get_form(form_id)
        if not form:
            return {"ok": False, "error": "Form not found"}

        if not form.is_published:
            return {"ok": False, "error": "Form is not published"}

        # Validate
        validator = FormValidator(form.fields)
        errors = validator.validate(data)
        if errors:
            return {
                "ok": False,
                "error": "Validation failed",
                "errors": [e.to_dict() for e in errors],
            }

        submission = Submission(
            form_id=form_id,
            data=data,
            metadata=metadata or {},
        )
        self.db.create_submission(submission)

        # Fire webhooks (best-effort, don't block response)
        return {"ok": True, "submission_id": submission.id}

    def get_submission(self, submission_id: str) -> dict:
        """Get a submission by ID."""
        sub = self.db.get_submission(submission_id)
        if not sub:
            return {"ok": False, "error": "Submission not found"}
        return {"ok": True, "submission": sub.to_dict()}

    def list_submissions(self, form_id: str, limit: int = 100, offset: int = 0) -> dict:
        """List submissions for a form."""
        subs = self.db.list_submissions(form_id, limit, offset)
        total = self.db.count_submissions(form_id)
        return {
            "ok": True,
            "submissions": [s.to_dict() for s in subs],
            "total": total,
            "limit": limit,
            "offset": offset,
        }

    def export_submissions(self, form_id: str, format: str = "json") -> dict:
        """Export all submissions."""
        subs = self.db.list_submissions(form_id, limit=10000)
        if format == "csv":
            return {"ok": True, "format": "csv", "data": self._to_csv(subs)}
        return {"ok": True, "format": "json", "data": [s.to_dict() for s in subs]}

    def _to_csv(self, submissions: list[Submission]) -> str:
        """Convert submissions to CSV."""
        if not submissions:
            return ""

        # Get all field keys
        all_keys = set()
        for sub in submissions:
            all_keys.update(sub.data.keys())

        keys = sorted(all_keys)
        lines = [",".join(["submission_id", "submitted_at"] + [f'"{k}"' for k in keys])]

        for sub in submissions:
            row = [sub.id, str(sub.submitted_at)]
            for k in keys:
                val = sub.data.get(k, "")
                if isinstance(val, (list, dict)):
                    val = json.dumps(val)
                row.append(f'"{str(val).replace(chr(34), chr(34)+chr(34))}"')
            lines.append(",".join(row))

        return "\n".join(lines)

    # ─── Webhooks ───

    def add_webhook(self, form_id: str, data: dict) -> dict:
        """Add a webhook to a form."""
        form = self.db.get_form(form_id)
        if not form:
            return {"ok": False, "error": "Form not found"}

        webhook = Webhook(
            form_id=form_id,
            url=data["url"],
            events=data.get("events", ["submission.created"]),
            secret=data.get("secret", ""),
        )
        self.db.create_webhook(webhook)
        return {"ok": True, "webhook": webhook.to_dict()}

    def list_webhooks(self, form_id: str) -> dict:
        """List webhooks for a form."""
        webhooks = self.db.list_webhooks(form_id)
        return {"ok": True, "webhooks": [w.to_dict() for w in webhooks]}

    def delete_webhook(self, webhook_id: str) -> dict:
        """Delete a webhook."""
        success = self.db.delete_webhook(webhook_id)
        return {"ok": True} if success else {"ok": False, "error": "Webhook not found"}

    # ─── Analytics ───

    def get_analytics(self, form_id: str) -> dict:
        """Get form analytics."""
        analytics = self.db.get_analytics(form_id)
        return {"ok": True, "analytics": analytics}

    # ─── Field Types ───

    def get_field_types(self) -> dict:
        """Get available field types."""
        return {"ok": True, "field_types": FIELD_TYPES}
