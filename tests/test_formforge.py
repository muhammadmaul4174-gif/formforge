"""Tests for FormForge core modules."""

import json
import pytest
import time
from formforge.core.database import Database
from formforge.models.db import Form, Submission, Webhook, FieldDef, FIELD_TYPES
from formforge.core.validator import FormValidator, ValidationError
from formforge.api.forms import FormAPI


class TestDatabase:
    def setup_method(self):
        self.db = Database()

    def test_create_form(self):
        form = Form(title="Test Form", description="A test")
        result = self.db.create_form(form)
        assert result.id == form.id
        assert result.title == "Test Form"

    def test_get_form(self):
        form = Form(title="Test")
        self.db.create_form(form)
        fetched = self.db.get_form(form.id)
        assert fetched is not None
        assert fetched.title == "Test"

    def test_get_missing_form(self):
        assert self.db.get_form("nonexistent") is None

    def test_list_forms(self):
        self.db.create_form(Form(title="A"))
        self.db.create_form(Form(title="B"))
        forms = self.db.list_forms()
        assert len(forms) == 2

    def test_list_published_only(self):
        self.db.create_form(Form(title="Draft"))
        self.db.create_form(Form(title="Published", is_published=True))
        forms = self.db.list_forms(published_only=True)
        assert len(forms) == 1
        assert forms[0].title == "Published"

    def test_update_form(self):
        form = Form(title="Old")
        self.db.create_form(form)
        success = self.db.update_form(form.id, title="New")
        assert success is True
        assert self.db.get_form(form.id).title == "New"

    def test_update_missing(self):
        assert self.db.update_form("nope", title="X") is False

    def test_delete_form(self):
        form = Form(title="Delete me")
        self.db.create_form(form)
        assert self.db.delete_form(form.id) is True
        assert self.db.get_form(form.id) is None

    def test_duplicate_form(self):
        form = Form(title="Original", fields=[{"id": "f1", "type": "text"}])
        self.db.create_form(form)
        dup = self.db.duplicate_form(form.id)
        assert dup is not None
        assert dup.title == "Original (Copy)"
        assert dup.fields == form.fields
        assert dup.id != form.id

    def test_submission_crud(self):
        form = Form(title="F")
        self.db.create_form(form)
        sub = Submission(form_id=form.id, data={"name": "Alice"})
        self.db.create_submission(sub)
        assert self.db.count_submissions(form.id) == 1
        fetched = self.db.get_submission(sub.id)
        assert fetched.data["name"] == "Alice"

    def test_list_submissions(self):
        form = Form(title="F")
        self.db.create_form(form)
        for i in range(5):
            self.db.create_submission(Submission(form_id=form.id, data={"i": i}))
        subs = self.db.list_submissions(form.id, limit=3)
        assert len(subs) == 3

    def test_webhook_crud(self):
        form = Form(title="F")
        self.db.create_form(form)
        wh = Webhook(form_id=form.id, url="https://example.com/hook")
        self.db.create_webhook(wh)
        hooks = self.db.list_webhooks(form.id)
        assert len(hooks) == 1
        assert hooks[0].url == "https://example.com/hook"
        self.db.delete_webhook(wh.id)
        assert len(self.db.list_webhooks(form.id)) == 0

    def test_analytics(self):
        form = Form(title="F")
        self.db.create_form(form)
        for i in range(3):
            self.db.create_submission(Submission(form_id=form.id, data={"a": i}))
        analytics = self.db.get_analytics(form.id)
        assert analytics["total_submissions"] == 3
        assert analytics["completed_submissions"] == 3

    def test_context_manager(self):
        with Database() as db:
            db.create_form(Form(title="Test"))
            assert db.list_forms()


class TestFormAPI:
    def setup_method(self):
        self.db = Database()
        self.api = FormAPI(self.db)

    def test_create_form(self):
        result = self.api.create_form({"title": "Contact"})
        assert result["ok"] is True
        assert result["form"]["title"] == "Contact"

    def test_get_form(self):
        result = self.api.create_form({"title": "T"})
        fid = result["form"]["id"]
        assert self.api.get_form(fid)["ok"] is True

    def test_get_missing(self):
        assert self.api.get_form("nope")["ok"] is False

    def test_list_forms(self):
        self.api.create_form({"title": "A"})
        self.api.create_form({"title": "B"})
        assert len(self.api.list_forms()["forms"]) == 2

    def test_update_form(self):
        result = self.api.create_form({"title": "Old"})
        fid = result["form"]["id"]
        updated = self.api.update_form(fid, {"title": "New"})
        assert updated["ok"] is True
        assert updated["form"]["title"] == "New"

    def test_delete_form(self):
        result = self.api.create_form({"title": "Del"})
        fid = result["form"]["id"]
        assert self.api.delete_form(fid)["ok"] is True
        assert self.api.get_form(fid)["ok"] is False

    def test_duplicate_form(self):
        result = self.api.create_form({"title": "Dup"})
        fid = result["form"]["id"]
        dup = self.api.duplicate_form(fid)
        assert dup["ok"] is True
        assert dup["form"]["title"] == "Dup (Copy)"

    def test_publish_unpublish(self):
        result = self.api.create_form({"title": "Pub"})
        fid = result["form"]["id"]
        self.api.publish_form(fid)
        assert self.api.get_form(fid)["form"]["is_published"] is True
        self.api.unpublish_form(fid)
        assert self.api.get_form(fid)["form"]["is_published"] is False

    def test_submit_valid(self):
        result = self.api.create_form({
            "title": "S",
            "fields": [{"id": "name", "type": "text", "label": "Name", "required": True}],
        })
        fid = result["form"]["id"]
        self.api.publish_form(fid)
        sub = self.api.submit(fid, {"name": "Alice"})
        assert sub["ok"] is True

    def test_submit_validation_error(self):
        result = self.api.create_form({
            "title": "S",
            "fields": [{"id": "name", "type": "text", "label": "Name", "required": True}],
        })
        fid = result["form"]["id"]
        self.api.publish_form(fid)
        sub = self.api.submit(fid, {})
        assert sub["ok"] is False
        assert len(sub["errors"]) == 1

    def test_submit_unpublished(self):
        result = self.api.create_form({"title": "S", "fields": []})
        fid = result["form"]["id"]
        sub = self.api.submit(fid, {})
        assert sub["ok"] is False
        assert "not published" in sub["error"].lower()

    def test_export_json(self):
        result = self.api.create_form({"title": "E", "fields": []})
        fid = result["form"]["id"]
        self.api.publish_form(fid)
        self.api.submit(fid, {"a": 1})
        export = self.api.export_submissions(fid, "json")
        assert export["ok"] is True
        assert len(export["data"]) == 1

    def test_export_csv(self):
        result = self.api.create_form({"title": "E", "fields": []})
        fid = result["form"]["id"]
        self.api.publish_form(fid)
        self.api.submit(fid, {"name": "Alice", "age": 30})
        export = self.api.export_submissions(fid, "csv")
        assert export["ok"] is True
        assert "name" in export["data"]

    def test_field_types(self):
        result = self.api.get_field_types()
        assert result["ok"] is True
        assert "text" in result["field_types"]
        assert "email" in result["field_types"]

    def test_webhooks(self):
        result = self.api.create_form({"title": "W"})
        fid = result["form"]["id"]
        self.api.add_webhook(fid, {"url": "https://example.com/hook"})
        hooks = self.api.list_webhooks(fid)
        assert len(hooks["webhooks"]) == 1


class TestValidator:
    def test_valid_submission(self):
        fields = [
            {"id": "name", "type": "text", "label": "Name", "required": True},
            {"id": "email", "type": "email", "label": "Email", "required": True},
        ]
        v = FormValidator(fields)
        errors = v.validate({"name": "Alice", "email": "alice@test.com"})
        assert len(errors) == 0

    def test_missing_required(self):
        fields = [{"id": "name", "type": "text", "label": "Name", "required": True}]
        v = FormValidator(fields)
        errors = v.validate({})
        assert len(errors) == 1
        assert "required" in errors[0].message.lower()

    def test_invalid_email(self):
        fields = [{"id": "email", "type": "email", "label": "Email"}]
        v = FormValidator(fields)
        errors = v.validate({"email": "not-an-email"})
        assert len(errors) == 1

    def test_invalid_url(self):
        fields = [{"id": "url", "type": "url", "label": "URL"}]
        v = FormValidator(fields)
        errors = v.validate({"url": "not-a-url"})
        assert len(errors) == 1

    def test_valid_url(self):
        fields = [{"id": "url", "type": "url", "label": "URL"}]
        v = FormValidator(fields)
        errors = v.validate({"url": "https://example.com"})
        assert len(errors) == 0

    def test_number_validation(self):
        fields = [{"id": "age", "type": "number", "label": "Age", "validation": {"min": 0, "max": 150}}]
        v = FormValidator(fields)
        assert len(v.validate({"age": 25})) == 0
        assert len(v.validate({"age": -1})) == 1
        assert len(v.validate({"age": 200})) == 1
        assert len(v.validate({"age": "abc"})) >= 1

    def test_select_validation(self):
        fields = [{"id": "color", "type": "select", "label": "Color", "options": [{"value": "red"}, {"value": "blue"}]}]
        v = FormValidator(fields)
        assert len(v.validate({"color": "red"})) == 0
        assert len(v.validate({"color": "green"})) == 1

    def test_checkbox_validation(self):
        fields = [{"id": "colors", "type": "checkbox", "label": "Colors", "options": [{"value": "red"}, {"value": "blue"}]}]
        v = FormValidator(fields)
        assert len(v.validate({"colors": ["red", "blue"]})) == 0
        assert len(v.validate({"colors": "not-a-list"})) == 1

    def test_rating_validation(self):
        fields = [{"id": "stars", "type": "rating", "label": "Rating", "validation": {"max": 5}}]
        v = FormValidator(fields)
        assert len(v.validate({"stars": 3})) == 0
        assert len(v.validate({"stars": 6})) == 1

    def test_scale_validation(self):
        fields = [{"id": "s", "type": "scale", "label": "Scale"}]
        v = FormValidator(fields)
        assert len(v.validate({"s": 5})) == 0
        assert len(v.validate({"s": 11})) == 1

    def test_min_length(self):
        fields = [{"id": "name", "type": "text", "label": "Name", "validation": {"min": 3}}]
        v = FormValidator(fields)
        assert len(v.validate({"name": "Al"})) == 1
        assert len(v.validate({"name": "Alice"})) == 0

    def test_pattern(self):
        fields = [{"id": "zip", "type": "text", "label": "ZIP", "validation": {"pattern": "^\\d{5}$", "pattern_message": "Must be 5 digits"}}]
        v = FormValidator(fields)
        assert len(v.validate({"zip": "12345"})) == 0
        assert len(v.validate({"zip": "abc"})) == 1

    def test_skip_layout_fields(self):
        fields = [
            {"id": "h1", "type": "heading", "label": "Title"},
            {"id": "p1", "type": "paragraph", "label": "Text"},
            {"id": "d1", "type": "divider"},
            {"id": "pb1", "type": "page_break"},
        ]
        v = FormValidator(fields)
        errors = v.validate({})
        assert len(errors) == 0

    def test_phone_validation(self):
        fields = [{"id": "phone", "type": "phone", "label": "Phone"}]
        v = FormValidator(fields)
        assert len(v.validate({"phone": "+1234567890"})) == 0
        assert len(v.validate({"phone": "abc"})) == 1


class TestFieldTypes:
    def test_all_types_exist(self):
        expected = ["text", "textarea", "email", "number", "phone", "url", "date", "time",
                    "select", "radio", "checkbox", "rating", "scale", "file",
                    "hidden", "heading", "paragraph", "divider", "page_break"]
        for t in expected:
            assert t in FIELD_TYPES

    def test_types_have_required_keys(self):
        for type_name, defn in FIELD_TYPES.items():
            assert "label" in defn
            assert "icon" in defn
            assert "has_options" in defn


class TestFieldDef:
    def test_create(self):
        f = FieldDef(type="text", label="Name", required=True)
        assert f.type == "text"
        assert f.label == "Name"
        assert f.required is True

    def test_to_dict(self):
        f = FieldDef(type="email", label="Email")
        d = f.to_dict()
        assert d["type"] == "email"
        assert "id" in d


class TestModels:
    def test_form_to_dict(self):
        f = Form(title="Test")
        d = f.to_dict()
        assert d["title"] == "Test"
        assert "id" in d

    def test_submission_to_dict(self):
        s = Submission(form_id="abc", data={"x": 1})
        d = s.to_dict()
        assert d["data"]["x"] == 1

    def test_webhook_to_dict(self):
        w = Webhook(form_id="abc", url="https://example.com")
        d = w.to_dict()
        assert d["url"] == "https://example.com"
