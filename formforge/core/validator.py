"""Form validation engine."""

import re
from typing import Any, Optional


class ValidationError:
    def __init__(self, field_id: str, message: str):
        self.field_id = field_id
        self.message = message

    def to_dict(self) -> dict:
        return {"field_id": self.field_id, "message": self.message}


class FormValidator:
    """Validate form submissions against form definition."""

    def __init__(self, form_fields: list[dict]):
        self.fields = {f["id"]: f for f in form_fields}

    def validate(self, data: dict) -> list[ValidationError]:
        """Validate submission data. Returns list of errors (empty = valid)."""
        errors = []

        for field_id, field_def in self.fields.items():
            field_type = field_def.get("type", "text")
            value = data.get(field_id)

            # Skip non-input fields
            if field_type in ("heading", "paragraph", "divider", "page_break"):
                continue

            # Required check
            if field_def.get("required") and not value:
                errors.append(ValidationError(field_id, f"{field_def.get('label', field_id)} is required"))
                continue

            if not value:
                continue

            # Type-specific validation
            error = self._validate_type(field_id, field_def, value)
            if error:
                errors.append(error)

            # Custom validation rules
            error = self._validate_rules(field_id, field_def, value)
            if error:
                errors.append(error)

            # Conditional validation
            if field_def.get("conditional"):
                error = self._validate_conditional(field_id, field_def, value, data)
                if error:
                    errors.append(error)

        return errors

    def _validate_type(self, field_id: str, field_def: dict, value: Any) -> Optional[ValidationError]:
        """Validate value against field type."""
        field_type = field_def.get("type", "text")
        label = field_def.get("label", field_id)

        if field_type == "email":
            if not re.match(r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$', str(value)):
                return ValidationError(field_id, f"Invalid email address")

        elif field_type == "url":
            if not re.match(r'^https?://', str(value)):
                return ValidationError(field_id, f"Invalid URL")

        elif field_type == "phone":
            cleaned = re.sub(r'[\s\-\(\)]+', '', str(value))
            if not re.match(r'^\+?[\d]{7,15}$', cleaned):
                return ValidationError(field_id, f"Invalid phone number")

        elif field_type == "number":
            try:
                float(value)
            except (ValueError, TypeError):
                return ValidationError(field_id, f"Must be a number")

        elif field_type in ("select", "radio"):
            options = [o.get("value", o.get("label", "")) for o in field_def.get("options", [])]
            if options and str(value) not in options:
                return ValidationError(field_id, f"Invalid selection")

        elif field_type == "checkbox":
            if not isinstance(value, list):
                return ValidationError(field_id, f"Must be a list")
            options = [o.get("value", o.get("label", "")) for o in field_def.get("options", [])]
            if options:
                for v in value:
                    if str(v) not in options:
                        return ValidationError(field_id, f"Invalid checkbox value: {v}")

        elif field_type == "rating":
            try:
                rating = int(value)
                max_rating = field_def.get("validation", {}).get("max", 5)
                if rating < 1 or rating > max_rating:
                    return ValidationError(field_id, f"Rating must be between 1 and {max_rating}")
            except (ValueError, TypeError):
                return ValidationError(field_id, f"Invalid rating")

        elif field_type == "scale":
            try:
                scale = int(value)
                if scale < 1 or scale > 10:
                    return ValidationError(field_id, f"Scale must be between 1 and 10")
            except (ValueError, TypeError):
                return ValidationError(field_id, f"Invalid scale value")

        return None

    def _validate_rules(self, field_id: str, field_def: dict, value: Any) -> Optional[ValidationError]:
        """Validate custom rules (min, max, pattern, etc.)."""
        rules = field_def.get("validation", {})
        label = field_def.get("label", field_id)

        if "min" in rules:
            if field_def.get("type") == "number":
                try:
                    if float(value) < rules["min"]:
                        return ValidationError(field_id, f"Minimum value is {rules['min']}")
                except (ValueError, TypeError):
                    return ValidationError(field_id, f"Must be a number")
            else:
                if len(str(value)) < rules["min"]:
                    return ValidationError(field_id, f"Minimum {rules['min']} characters")

        if "max" in rules:
            if field_def.get("type") == "number":
                try:
                    if float(value) > rules["max"]:
                        return ValidationError(field_id, f"Maximum value is {rules['max']}")
                except (ValueError, TypeError):
                    return ValidationError(field_id, f"Must be a number")
            else:
                if len(str(value)) > rules["max"]:
                    return ValidationError(field_id, f"Maximum {rules['max']} characters")

        if "pattern" in rules:
            if not re.match(rules["pattern"], str(value)):
                return ValidationError(field_id, rules.get("pattern_message", f"Invalid format"))

        return None

    def _validate_conditional(self, field_id: str, field_def: dict, value: Any, data: dict) -> Optional[ValidationError]:
        """Validate conditional logic."""
        cond = field_def.get("conditional", {})
        if not cond:
            return None

        # Conditional: show/require field based on another field's value
        depends_on = cond.get("field")
        condition = cond.get("condition")  # equals, not_equals, contains, etc.
        expected = cond.get("value")

        if not depends_on or not condition:
            return None

        other_value = data.get(depends_on)

        if condition == "equals" and other_value != expected:
            return None  # Condition not met, skip validation
        elif condition == "not_equals" and other_value == expected:
            return None
        elif condition == "contains" and expected not in str(other_value or ""):
            return None

        # Condition is met, field is required
        if cond.get("required") and not value:
            return ValidationError(field_id, f"{field_def.get('label', field_id)} is required based on your answer")

        return None
