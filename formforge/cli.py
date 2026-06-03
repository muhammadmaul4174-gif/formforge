"""CLI interface for FormForge."""

import argparse
import json
import sys

from formforge.core.database import Database
from formforge.api.forms import FormAPI


def main():
    parser = argparse.ArgumentParser(
        description="FormForge — Open source form builder CLI",
        epilog="""Examples:
  formforge serve --port 8080
  formforge create "Contact Form" --fields contact_fields.json
  formforge list
  formforge export <form-id> --format csv
  formforge submissions <form-id>
        """,
    )

    sub = parser.add_subparsers(dest="command")

    # serve
    serve_cmd = sub.add_parser("serve", help="Start the FormForge server")
    serve_cmd.add_argument("--port", "-p", type=int, default=8080)
    serve_cmd.add_argument("--host", default="0.0.0.0")
    serve_cmd.add_argument("--db", default="formforge.db")

    # create
    create_cmd = sub.add_parser("create", help="Create a new form")
    create_cmd.add_argument("title", help="Form title")
    create_cmd.add_argument("--description", "-d", default="")
    create_cmd.add_argument("--fields", "-f", help="JSON file with field definitions")
    create_cmd.add_argument("--db", default="formforge.db")

    # list
    list_cmd = sub.add_parser("list", help="List all forms")
    list_cmd.add_argument("--db", default="formforge.db")

    # export
    export_cmd = sub.add_parser("export", help="Export form submissions")
    export_cmd.add_argument("form_id", help="Form ID")
    export_cmd.add_argument("--format", "-f", choices=["json", "csv"], default="json")
    export_cmd.add_argument("--output", "-o", help="Output file")
    export_cmd.add_argument("--db", default="formforge.db")

    # submissions
    sub_cmd = sub.add_parser("submissions", help="List form submissions")
    sub_cmd.add_argument("form_id", help="Form ID")
    sub_cmd.add_argument("--limit", "-n", type=int, default=20)
    sub_cmd.add_argument("--db", default="formforge.db")

    args = parser.parse_args()

    if not args.command:
        parser.print_help()
        sys.exit(1)

    if args.command == "serve":
        _serve(args)
    elif args.command == "create":
        _create(args)
    elif args.command == "list":
        _list(args)
    elif args.command == "export":
        _export(args)
    elif args.command == "submissions":
        _submissions(args)


def _serve(args):
    """Start the FormForge server."""
    try:
        import uvicorn
        from formforge.api.server import create_app
        app = create_app(args.db)
        print(f"FormForge running at http://localhost:{args.port}")
        uvicorn.run(app, host=args.host, port=args.port, log_level="info")
    except ImportError:
        print("Install uvicorn: pip install uvicorn")
        sys.exit(1)


def _create(args):
    """Create a form from CLI."""
    db = Database(args.db)
    api = FormAPI(db)

    fields = []
    if args.fields:
        with open(args.fields) as f:
            fields = json.load(f)

    result = api.create_form({
        "title": args.title,
        "description": args.description,
        "fields": fields,
    })

    if result["ok"]:
        form = result["form"]
        print(f"Created form: {form['title']}")
        print(f"  ID: {form['id']}")
        print(f"  Fields: {len(form['fields'])}")
        print(f"  URL: /f/{form['id']}")
    else:
        print(f"Error: {result['error']}", file=sys.stderr)
        sys.exit(1)

    db.close()


def _list(args):
    """List all forms."""
    db = Database(args.db)
    api = FormAPI(db)

    result = api.list_forms()
    forms = result["forms"]

    if not forms:
        print("No forms found.")
        return

    print(f"{'ID':<14} {'Title':<30} {'Fields':<8} {'Published':<10} {'Submissions':<12}")
    print("-" * 80)
    for form in forms:
        sub_count = db.count_submissions(form["id"])
        pub = "Yes" if form["is_published"] else "No"
        print(f"{form['id']:<14} {form['title']:<30} {len(form['fields']):<8} {pub:<10} {sub_count:<12}")

    db.close()


def _export(args):
    """Export form submissions."""
    db = Database(args.db)
    api = FormAPI(db)

    result = api.export_submissions(args.form_id, args.format)
    if not result["ok"]:
        print(f"Error: {result['error']}", file=sys.stderr)
        sys.exit(1)

    output = result["data"]
    if result["format"] == "json":
        output = json.dumps(output, indent=2)

    if args.output:
        with open(args.output, "w") as f:
            f.write(output)
        print(f"Exported to {args.output}")
    else:
        print(output)

    db.close()


def _submissions(args):
    """List form submissions."""
    db = Database(args.db)
    api = FormAPI(db)

    result = api.list_submissions(args.form_id, limit=args.limit)
    subs = result["submissions"]
    total = result["total"]

    print(f"Total submissions: {total}")
    print()

    for sub in subs:
        print(f"  [{sub['id']}] {sub['submitted_at']}")
        for k, v in sub["data"].items():
            print(f"    {k}: {v}")
        print()

    db.close()
