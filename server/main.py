from io import BytesIO
import logging
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field, StrictBool
from pypdf import PdfReader

from .decision import MAX_CHARS, analyse, beneficiary, compare, quotes
from . import accounts, workspace, integrations
from .guard import Guard
from .database import engine
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

ROOT = Path(__file__).resolve().parents[1]
LIMIT = 2 * 1024 * 1024
# Keep parser diagnostics (which can quote malformed objects) out of application logs.
logging.getLogger("pypdf").setLevel(logging.CRITICAL + 1)
app = FastAPI(title="FeeRoute AI", version="2.0", docs_url="/api/docs", redoc_url=None)
app.add_middleware(Guard)
for api in (accounts.router, workspace.router, integrations.router):
    app.include_router(api)


class Letter(BaseModel):
    model_config = ConfigDict(extra="forbid")
    text: str = Field(min_length=1, max_length=MAX_CHARS)
    recipient: Literal["match", "mismatch"] = "match"


class Comparison(Letter):
    confirmed: StrictBool
    terms: Literal["standard", "expired", "missing"] = "standard"


@app.exception_handler(RequestValidationError)
async def invalid_input(request, error):
    if request.url.path.startswith("/api/v1/"):
        fields = [str(item["loc"][-1]) for item in error.errors()]
        return JSONResponse(
            {"detail": "Check these fields: " + ", ".join(fields[:12])}, status_code=422
        )
    return JSONResponse(
        {"detail": "Check the submitted fields and the 16,000-character limit."},
        status_code=422,
    )


@app.get("/api/health")
def health():
    return {"status": "ready", "exercise_date": "2027-01-11"}


@app.get("/api/ready")
def ready():
    try:
        with engine().connect() as conn:
            version = conn.scalar(text("SELECT version_num FROM alembic_version"))
        if version != "0002_payment_terms":
            raise HTTPException(503, "Workspace migrations are pending.")
    except SQLAlchemyError:
        raise HTTPException(503, "Workspace database is unavailable.") from None
    return {"status": "ready", "migration": version}


@app.post("/api/analyse")
def review(letter: Letter):
    try:
        return {**analyse(letter.text), "beneficiary": beneficiary(letter.recipient)}
    except ValueError as error:
        raise HTTPException(422, str(error)) from error


@app.post("/api/compare")
def evaluate(letter: Comparison):
    result = review(letter)
    if not (letter.confirmed and result["ready"] and result["beneficiary"]["matched"]):
        raise HTTPException(
            409,
            "Resolve the letter, confirm its details and match the simulated bank record.",
        )
    return compare(result["fields"], quotes(letter.terms))


@app.post("/api/pdf")
async def extract_pdf(request: Request):
    if (
        request.headers.get("content-type", "").split(";")[0].strip()
        != "application/pdf"
    ):
        raise HTTPException(415, "Upload a selectable-text PDF, or use Paste text.")
    data = bytearray()
    async for chunk in request.stream():
        if len(data) + len(chunk) > LIMIT:
            raise HTTPException(
                413, "The PDF exceeds 2 MB. Use a smaller demo PDF or paste its text."
            )
        data.extend(chunk)
    if not data.startswith(b"%PDF-") or b"%%EOF" not in data[-1024:]:
        raise HTTPException(
            422, "This file is not a readable PDF. Choose a PDF or paste its text."
        )
    try:
        pdf = PdfReader(BytesIO(data), strict=True)
        if pdf.is_encrypted:
            raise HTTPException(
                422, "This PDF is encrypted. Paste the synthetic letter text instead."
            )
        if len(pdf.pages) > 8:
            raise HTTPException(
                422, "Use a PDF of up to 8 pages or paste the fee instructions."
            )
        parts = []
        size = 0
        for page in pdf.pages:
            value = page.extract_text() or ""
            size += len(value) + bool(parts)
            if size > MAX_CHARS:
                raise HTTPException(
                    422,
                    "Extracted text exceeds 16,000 characters. Paste just the fee instructions.",
                )
            parts.append(value)
        document = "\n".join(parts).strip()
        if not document:
            raise HTTPException(
                422, "No selectable text found. For scans, use Paste text."
            )
        return {"text": document}
    except HTTPException:
        raise
    except Exception:
        raise HTTPException(
            422, "The PDF could not be read. Use Paste text instead."
        ) from None


app.mount("/samples", StaticFiles(directory=ROOT / "samples"), name="samples")
if (ROOT / "dist").is_dir():
    app.mount("/", StaticFiles(directory=ROOT / "dist", html=True), name="frontend")
