"""Generate documentation FROM THE CODE, so it can never go out of date.

Run from the backend folder (with the virtual environment active):
    cd backend
    python ../scripts/generate_docs.py

Writes:
    docs/API_REFERENCE.md   every endpoint, auth rule and request fields (from FastAPI's OpenAPI)
    docs/openapi.json       the raw OpenAPI file
    docs/DB_SCHEMA.md       every table and column + an ER diagram (from the SQLAlchemy models)
"""
import json
import os
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "backend"))
# Never touch your real database or production checks while generating docs
os.environ["DATABASE_URL"] = "sqlite://"
os.environ["ENVIRONMENT"] = "development"

from app.database import Base  # noqa: E402
from app.main import app  # noqa: E402

DOCS = ROOT / "docs"
METHOD_ORDER = {"get": 0, "post": 1, "put": 2, "patch": 3, "delete": 4}


# ---------------------------------------------------------------- API reference
def resolve(spec: dict, schema: dict) -> dict:
    ref = schema.get("$ref")
    if ref:
        return spec["components"]["schemas"][ref.split("/")[-1]]
    return schema


def type_of(spec: dict, prop: dict) -> str:
    if "$ref" in prop:
        return prop["$ref"].split("/")[-1]
    if "anyOf" in prop:
        parts = [type_of(spec, p) for p in prop["anyOf"] if p.get("type") != "null"]
        return " | ".join(parts) + " (optional)"
    if prop.get("type") == "array":
        return f"list of {type_of(spec, prop.get('items', {}))}"
    t = prop.get("type", "any")
    return f"{t} ({prop['format']})" if "format" in prop else t


def constraints(prop: dict) -> str:
    out = []
    for key, label in (("minLength", "min length"), ("maxLength", "max length"), ("minimum", "min"),
                       ("exclusiveMinimum", "greater than"), ("maximum", "max")):
        if key in prop:
            out.append(f"{label} {prop[key]}")
    if "enum" in prop:
        out.append("one of: " + ", ".join(map(str, prop["enum"])))
    return "; ".join(out)


def fields_table(spec: dict, schema: dict) -> str:
    schema = resolve(spec, schema)
    props, required = schema.get("properties", {}), set(schema.get("required", []))
    if not props:
        return ""
    rows = ["| Field | Type | Required | Rules |", "|---|---|---|---|"]
    for name, prop in props.items():
        rows.append(f"| `{name}` | {type_of(spec, prop)} | {'yes' if name in required else 'no'} | {constraints(prop)} |")
    return "\n".join(rows)


def auth_label(op: dict) -> str:
    if op.get("security"):
        return "Bearer JWT (logged-in student)"
    if any(p.get("name", "").lower() == "x-api-key" for p in op.get("parameters", [])):
        return "X-API-Key header (n8n only)"
    return "Public"


def response_label(spec: dict, op: dict) -> str:
    parts = []
    for code, resp in op.get("responses", {}).items():
        if code == "422":
            continue
        content = resp.get("content", {}).get("application/json", {}).get("schema")
        name = ""
        if content:
            name = type_of(spec, content)
        parts.append(f"`{code}`" + (f" {name}" if name else ""))
    return ", ".join(parts)


def build_api_reference(spec: dict) -> str:
    endpoints = []
    for path, methods in spec["paths"].items():
        for method, op in methods.items():
            endpoints.append((path, method, op))
    endpoints.sort(key=lambda e: (e[2].get("tags", [""])[0], e[0], METHOD_ORDER.get(e[1], 9)))

    lines = [
        "# API Reference",
        "",
        f"_Generated from the code on {date.today().isoformat()} by `scripts/generate_docs.py`. "
        "Do not edit by hand: re-run the script._",
        "",
        f"**{len(endpoints)} endpoints.** Interactive version while the backend runs: `http://127.0.0.1:8000/docs`.",
        "",
        "## Conventions",
        "- All bodies are JSON, except uploads which are `multipart/form-data`.",
        "- Logged-in routes need the header `Authorization: Bearer <token>` (get a token from `/api/auth/login`).",
        "- Errors look like `{\"detail\": \"message\"}`.",
        "",
        "| Status | Meaning in this API |",
        "|---|---|",
        "| 200 / 201 / 204 | Success / created / success with no body |",
        "| 401 | Missing, invalid or expired token; wrong password; bad API key |",
        "| 404 | Not found, **or belongs to another user** (we never reveal which) |",
        "| 409 | Conflict: email already registered, document limit reached |",
        "| 413 | Upload too large |",
        "| 422 | Validation failed (bad field, wrong file type, unreadable PDF) |",
        "| 429 | Too many requests: login lock-out or a daily limit |",
        "| 500 | Unexpected server error (generic message, details only in the server log) |",
        "| 503 | Automation not configured (`N8N_API_KEY` missing) |",
        "",
        "## Summary",
        "",
        "| Method | Path | Who can call it | What it does |",
        "|---|---|---|---|",
    ]
    for path, method, op in endpoints:
        lines.append(f"| {method.upper()} | `{path}` | {auth_label(op)} | {op.get('summary', '')} |")

    current_tag = None
    for path, method, op in endpoints:
        tag = op.get("tags", ["other"])[0]
        if tag != current_tag:
            lines += ["", f"## {tag}", ""]
            current_tag = tag
        lines += [f"### {method.upper()} `{path}`", "", f"**Access:** {auth_label(op)}", ""]
        if op.get("description"):
            lines += [op["description"].strip(), ""]
        params = [p for p in op.get("parameters", []) if p.get("name", "").lower() != "x-api-key"]
        if params:
            lines += ["**Parameters**", "", "| Name | In | Type | Required |", "|---|---|---|---|"]
            for p in params:
                lines.append(f"| `{p['name']}` | {p['in']} | {type_of(spec, p.get('schema', {}))} | {'yes' if p.get('required') else 'no'} |")
            lines.append("")
        body = op.get("requestBody", {}).get("content", {})
        if "application/json" in body:
            table = fields_table(spec, body["application/json"]["schema"])
            lines += ["**Request body (JSON)**", "", table, ""]
        elif "multipart/form-data" in body:
            table = fields_table(spec, body["multipart/form-data"]["schema"])
            lines += ["**Request body (multipart/form-data)**", "", table, ""]
        lines += [f"**Success response:** {response_label(spec, op)}", ""]
    return "\n".join(lines) + "\n"


# ---------------------------------------------------------------- database schema
def build_schema_doc() -> str:
    tables = Base.metadata.sorted_tables
    lines = [
        "# Database Schema",
        "",
        f"_Generated from the SQLAlchemy models on {date.today().isoformat()} by `scripts/generate_docs.py`._",
        "",
        f"**{len(tables)} tables.** SQLite for development, PostgreSQL in production (the whole test suite passes on both).",
        "",
        "## Entity-relationship diagram",
        "",
        "```mermaid",
        "erDiagram",
    ]
    for t in tables:
        for fk in (c for c in t.columns if c.foreign_keys):
            parent = list(fk.foreign_keys)[0].column.table.name
            card = "||--o|" if fk.unique else "||--o{"
            lines.append(f'    {parent} {card} {t.name} : "{fk.name}"')
    lines += ["```", ""]
    for t in tables:
        lines += [f"## `{t.name}`", "", "| Column | Type | Key | Nullable | Notes |", "|---|---|---|---|---|"]
        for c in t.columns:
            key = "PK" if c.primary_key else ""
            if c.foreign_keys:
                key = "FK -> " + list(c.foreign_keys)[0].target_fullname
            notes = []
            if c.unique:
                notes.append("unique")
            if c.index and not c.primary_key and not c.unique:
                notes.append("indexed")
            if c.default is not None and getattr(c.default, "is_scalar", False):
                notes.append(f"default {c.default.arg!r}")
            lines.append(f"| `{c.name}` | {c.type} | {key} | {'yes' if c.nullable else 'no'} | {', '.join(notes)} |")
        lines.append("")
    return "\n".join(lines) + "\n"


def main():
    DOCS.mkdir(exist_ok=True)
    spec = app.openapi()
    (DOCS / "openapi.json").write_text(json.dumps(spec, indent=2), encoding="utf-8")
    (DOCS / "API_REFERENCE.md").write_text(build_api_reference(spec), encoding="utf-8")
    (DOCS / "DB_SCHEMA.md").write_text(build_schema_doc(), encoding="utf-8")
    n = sum(len(m) for m in spec["paths"].values())
    print(f"Wrote docs/API_REFERENCE.md ({n} endpoints), docs/openapi.json, docs/DB_SCHEMA.md ({len(Base.metadata.tables)} tables)")


if __name__ == "__main__":
    main()
