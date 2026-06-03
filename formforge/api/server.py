"""HTTP server for FormForge — FastAPI-based REST API + static serving."""

import json
import os
from pathlib import Path

from formforge.core.database import Database
from formforge.api.forms import FormAPI


def create_app(db_path: str = "formforge.db"):
    """Create the FormForge FastAPI app."""
    try:
        from fastapi import FastAPI, Request, HTTPException
        from fastapi.responses import HTMLResponse, JSONResponse, FileResponse
        from fastapi.staticfiles import StaticFiles
    except ImportError:
        raise ImportError("Install fastapi: pip install fastapi uvicorn")

    db = Database(db_path)
    api = FormAPI(db)

    app = FastAPI(title="FormForge", version="0.1.0")

    # Static files
    static_dir = Path(__file__).parent.parent.parent / "static"
    if static_dir.exists():
        app.mount("/static", StaticFiles(directory=str(static_dir)), name="static")

    # ─── API Routes ───

    @app.get("/api/health")
    def health():
        return {"status": "ok", "version": "0.1.0"}

    @app.get("/api/field-types")
    def field_types():
        return api.get_field_types()

    @app.post("/api/forms")
    async def create_form(request: Request):
        data = await request.json()
        return api.create_form(data)

    @app.get("/api/forms")
    def list_forms(published: bool = False):
        return api.list_forms(published)

    @app.get("/api/forms/{form_id}")
    def get_form(form_id: str):
        result = api.get_form(form_id)
        if not result["ok"]:
            raise HTTPException(status_code=404, detail=result["error"])
        return result

    @app.patch("/api/forms/{form_id}")
    async def update_form(form_id: str, request: Request):
        data = await request.json()
        result = api.update_form(form_id, data)
        if not result["ok"]:
            raise HTTPException(status_code=404, detail=result["error"])
        return result

    @app.delete("/api/forms/{form_id}")
    def delete_form(form_id: str):
        result = api.delete_form(form_id)
        if not result["ok"]:
            raise HTTPException(status_code=404, detail=result["error"])
        return result

    @app.post("/api/forms/{form_id}/duplicate")
    def duplicate_form(form_id: str):
        result = api.duplicate_form(form_id)
        if not result["ok"]:
            raise HTTPException(status_code=404, detail=result["error"])
        return result

    @app.post("/api/forms/{form_id}/publish")
    def publish_form(form_id: str):
        return api.publish_form(form_id)

    @app.post("/api/forms/{form_id}/unpublish")
    def unpublish_form(form_id: str):
        return api.unpublish_form(form_id)

    # ─── Submissions ───

    @app.post("/api/forms/{form_id}/submit")
    async def submit_form(form_id: str, request: Request):
        data = await request.json()
        metadata = {
            "ip": request.client.host if request.client else "",
            "user_agent": request.headers.get("user-agent", ""),
        }
        result = api.submit(form_id, data, metadata)
        if not result["ok"]:
            raise HTTPException(status_code=400, detail=result)
        return result

    @app.get("/api/forms/{form_id}/submissions")
    def list_submissions(form_id: str, limit: int = 100, offset: int = 0):
        return api.list_submissions(form_id, limit, offset)

    @app.get("/api/forms/{form_id}/submissions/export")
    def export_submissions(form_id: str, format: str = "json"):
        return api.export_submissions(form_id, format)

    @app.get("/api/submissions/{submission_id}")
    def get_submission(submission_id: str):
        result = api.get_submission(submission_id)
        if not result["ok"]:
            raise HTTPException(status_code=404, detail=result["error"])
        return result

    # ─── Webhooks ───

    @app.post("/api/forms/{form_id}/webhooks")
    async def add_webhook(form_id: str, request: Request):
        data = await request.json()
        return api.add_webhook(form_id, data)

    @app.get("/api/forms/{form_id}/webhooks")
    def list_webhooks(form_id: str):
        return api.list_webhooks(form_id)

    @app.delete("/api/webhooks/{webhook_id}")
    def delete_webhook(webhook_id: str):
        return api.delete_webhook(webhook_id)

    # ─── Analytics ───

    @app.get("/api/forms/{form_id}/analytics")
    def get_analytics(form_id: str):
        return api.get_analytics(form_id)

    # ─── Frontend Routes ───

    @app.get("/builder/{form_id}", response_class=HTMLResponse)
    def builder_page(form_id: str):
        return _serve_static("builder/index.html", static_dir)

    @app.get("/f/{form_id}", response_class=HTMLResponse)
    def form_page(form_id: str):
        return _serve_static("renderer/index.html", static_dir)

    @app.get("/dashboard", response_class=HTMLResponse)
    def dashboard_page():
        return _serve_static("dashboard/index.html", static_dir)

    @app.get("/", response_class=HTMLResponse)
    def home_page():
        return _serve_static("dashboard/index.html", static_dir)

    @app.on_event("shutdown")
    def shutdown():
        db.close()

    return app


def _serve_static(path: str, static_dir: Path) -> str:
    """Read a static HTML file."""
    file_path = static_dir / path
    if file_path.exists():
        return file_path.read_text()
    return f"<h1>FormForge</h1><p>Static file not found: {path}</p>"
