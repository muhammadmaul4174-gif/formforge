```
  ___                              ___      
 | __|_ _ _ _ ___ __ _ _ __  ___ |   \ _ _ ___ __ _ _ __  ___ _ _  __ ___
 | _|| '_| '_/ -_) _` | '  \/ -_)| |) | '_/ -_) _` | '  \/ -_) ' \/ _/ -_)
 |___|_| |_| \___\__,_|_|_|_\___||___/|_| \___\__,_|_|_|_\___|_||_\__\___|
```

# FormForge

**Open source form builder.** Drag & drop, multi-step forms, conditional logic, file uploads, webhooks, analytics. Self-hosted Typeform/JotForm alternative.

[![Python 3.10+](https://img.shields.io/badge/python-3.10+-blue.svg)](https://www.python.org/downloads/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![Tests](https://img.shields.io/badge/tests-50%20passed-brightgreen.svg)](#testing)

---

## What is FormForge?

FormForge is a self-hosted form builder that lets you create beautiful, multi-step forms with conditional logic — no coding required. Like Typeform, but free and open source.

**Key Features:**
- 🎨 Drag & drop form builder
- 📋 18 field types (text, email, rating, scale, file upload, etc.)
- 📑 Multi-step forms with page breaks
- 🔀 Conditional logic (show/hide fields based on answers)
- ✅ Built-in validation (email, phone, URL, custom patterns)
- 🔗 Webhooks (get notified on new submissions)
- 📊 Analytics dashboard
- 📤 Export submissions (JSON/CSV)
- 🔒 Self-hosted — your data stays on your server
- 📱 Responsive — works on mobile

---

## Quick Start

```bash
# Install
pip install -e ".[server]"

# Start server
formforge serve --port 8080

# Open http://localhost:8080
```

---

## Create Forms via CLI

```bash
# Create a form with predefined fields
formforge create "Contact Form" --fields examples/sample_fields.json

# List all forms
formforge list

# Export submissions
formforge export <form-id> --format csv --output responses.csv

# View submissions
formforge submissions <form-id>
```

---

## Create Forms via API

```bash
# Create a form
curl -X POST http://localhost:8080/api/forms \
  -H "Content-Type: application/json" \
  -d '{"title": "My Form", "description": "Tell us about yourself"}'

# Add fields
curl -X PATCH http://localhost:8080/api/forms/<id> \
  -H "Content-Type: application/json" \
  -d '{"fields": [
    {"type": "text", "label": "Name", "required": true},
    {"type": "email", "label": "Email", "required": true}
  ]}'

# Publish
curl -X POST http://localhost:8080/api/forms/<id>/publish

# Submit a response
curl -X POST http://localhost:8080/api/forms/<id>/submit \
  -H "Content-Type: application/json" \
  -d '{"f_abc123": "Alice", "f_def456": "alice@example.com"}'
```

---

## Field Types

### Input Fields
| Type | Description |
|---|---|
| `text` | Single-line text input |
| `textarea` | Multi-line text input |
| `email` | Email with validation |
| `number` | Numeric input with min/max |
| `phone` | Phone number with format validation |
| `url` | URL with protocol validation |
| `date` | Date picker |
| `time` | Time picker |

### Choice Fields
| Type | Description |
|---|---|
| `select` | Dropdown menu |
| `radio` | Single choice (radio buttons) |
| `checkbox` | Multiple choice (checkboxes) |

### Advanced Fields
| Type | Description |
|---|---|
| `rating` | Star rating (1-5 or custom) |
| `scale` | Numeric scale (1-10) |
| `file` | File upload |

### Layout Fields
| Type | Description |
|---|---|
| `heading` | Section heading |
| `paragraph` | Descriptive text |
| `divider` | Horizontal line |
| `page_break` | Multi-step page break |

---

## Conditional Logic

Show or hide fields based on other field values:

```json
{
    "type": "text",
    "label": "Company Name",
    "conditional": {
        "field": "employment_status",
        "condition": "equals",
        "value": "employed",
        "required": true
    }
}
```

Supported conditions: `equals`, `not_equals`, `contains`

---

## Webhooks

Get notified when someone submits a form:

```bash
# Add a webhook
curl -X POST http://localhost:8080/api/forms/<id>/webhooks \
  -H "Content-Type: application/json" \
  -d '{"url": "https://your-server.com/webhook", "secret": "my-secret"}'
```

Webhook payload:
```json
{
    "event": "submission.created",
    "timestamp": 1234567890.0,
    "data": {
        "submission_id": "abc123",
        "form_id": "xyz789",
        "data": {"name": "Alice", "email": "alice@example.com"}
    }
}
```

Signatures are HMAC-SHA256 signed if a secret is provided.

---

## Python API

```python
from formforge.core.database import Database
from formforge.api.forms import FormAPI

db = Database("myforms.db")
api = FormAPI(db)

# Create form
result = api.create_form({
    "title": "Survey",
    "fields": [
        {"type": "text", "label": "Name", "required": True},
        {"type": "rating", "label": "Satisfaction"},
    ]
})
form_id = result["form"]["id"]

# Publish
api.publish_form(form_id)

# Submit
api.submit(form_id, {"name": "Alice", "satisfaction": 5})

# Export
data = api.export_submissions(form_id, format="csv")
print(data["data"])

db.close()
```

---

## Embed in Your Website

```html
<!-- iframe -->
<iframe src="http://your-server:8080/f/FORM_ID" width="100%" height="600" frameborder="0"></iframe>

<!-- Or redirect -->
<a href="http://your-server:8080/f/FORM_ID">Fill out our form</a>
```

---

## Architecture

```
┌─────────────────────────────────────────┐
│            FormForge API (FastAPI)       │
│  /api/forms  /api/submissions  /hooks   │
├─────────────────────────────────────────┤
│         FormAPI (Business Logic)         │
│  CRUD  Submit  Validate  Export  Webhook│
├─────────────────────────────────────────┤
│           SQLite Database                │
│  forms  submissions  webhooks            │
├─────────────────────────────────────────┤
│           Static Frontend                │
│  Dashboard  Builder  Renderer            │
└─────────────────────────────────────────┘
```

---

## Testing

```bash
pytest -v
```

---

## Contributing

```bash
git clone https://github.com/muhammadmaul4174-gif/formforge.git
cd formforge
pip install -e ".[dev,server]"
pytest -v
```

---

## License

MIT — use it, fork it, ship it.

---

## Contributors

<table>
  <tr>
    <td align="center"><a href="https://github.com/muhammadmaul4174-gif"><img src="https://github.com/muhammadmaul4174-gif.png" width="80px;"/><br /><sub><b>@muhammadmaul4174-gif</b></sub></a><br /><sub>Creator & Lead Developer</sub></td>
  </tr>
</table>
