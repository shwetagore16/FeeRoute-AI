"""Local document intelligence. No document text leaves the application."""

from collections import Counter
from datetime import datetime
from decimal import Decimal
from io import BytesIO
import os
import re
import shutil
from pathlib import Path
import subprocess

from fastapi import HTTPException
from PIL import Image, ImageOps
from pypdf import PdfReader
from reference import engine

MAX_BYTES = 5 * 1024 * 1024
CURRENCIES = ("GBP", "EUR", "USD", "CAD", "AUD", "NZD", "INR", "SGD", "CHF")
AMOUNT = r"(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d{1,2})?"
CCY = r"(?:GBP|EUR|USD|CAD|AUD|NZD|INR|SGD|CHF|£|€|₹|\$)"
MONEY = re.compile(rf"({CCY})\s*({AMOUNT})(?![\d,.]\d)|({AMOUNT})\s*({CCY})\b", re.I)
DATE = re.compile(
    r"\b(?:\d{4}-\d{2}-\d{2}|\d{1,2}\s+[A-Za-z]{3,9}\s+\d{4}|[A-Za-z]{3,9}\s+\d{1,2},?\s+\d{4})\b"
)
HINTS = {
    "scholarship": r"\b(scholarship|bursary|grant)\b",
    "balance": r"outstanding balance|balance outstanding",
    "due": r"instal+ment|amount payable|amount due|due now|current tuition|invoice total",
    "annual": r"annual tuition|total tuition|academic year fee",
    "paid": r"deposit|already paid",
    "deadline": r"receipt deadline|must arrive|must reach|payment deadline|pay by|must be received|due date",
    "reference": r"(?:student|payment|invoice|transfer)\s*(?:reference|number|id|no\.)",
}
QUOTE_KEYS = {
    "debit": r"total (?:amount )?(?:debited|debit|payable in INR)|total INR",
    "net": r"net (?:credit|amount)|recipient (?:gets|receives|amount)|actual amount received",
    "transfer": r"transfer fee",
    "processing": r"processing (?:fee|charges?)",
    "intermediary": r"intermediary (?:fee|charges?)",
    "tax": r"\b(?:tax|GST|TCS)\b",
    "rate": r"(?:exchange|conversion) rate",
    "eta": r"expected (?:arrival|receipt)|estimated (?:arrival|receipt)",
    "expiry": r"valid through|valid until|quote expiry|expires",
}


def minor(value):
    return int(Decimal(str(value).replace(",", "")) * 100)


def parse_date(value):
    for fmt in ("%Y-%m-%d", "%d %B %Y", "%d %b %Y", "%B %d %Y", "%b %d %Y"):
        try:
            return datetime.strptime(value.replace(",", ""), fmt).date().isoformat()
        except ValueError:
            pass
    return None


def ocr(image):
    if image.width * image.height > 16_000_000:
        raise ValueError("Image exceeds 16 million pixels.")
    image = ImageOps.exif_transpose(image).convert("L")
    program = os.getenv("TESSERACT_CMD") or shutil.which("tesseract")
    if program:
        payload = BytesIO()
        image.save(payload, format="PNG")
        output = subprocess.run(
            [program, "stdin", "stdout", "-l", "eng", "--psm", "6"],
            input=payload.getvalue(),
            capture_output=True,
            timeout=30,
            check=True,
        )
        return output.stdout.decode("utf-8", "replace")
    node = shutil.which("node")
    if node:
        payload = BytesIO()
        image.save(payload, format="PNG")
        output = subprocess.run(
            [node, str(Path(__file__).with_name("ocr-worker.cjs"))],
            input=payload.getvalue(),
            capture_output=True,
            timeout=45,
            check=True,
        )
        return output.stdout.decode("utf-8", "replace")
    raise HTTPException(
        503, "Install Tesseract English OCR or start the Compose application."
    )


def read_document(body, media):
    if not body or len(body) > MAX_BYTES:
        raise HTTPException(413, "Supply a document up to 5 MiB.")
    try:
        if media == "text/plain":
            text = body.decode("utf-8-sig")
        elif media in ("image/png", "image/jpeg"):
            im = Image.open(BytesIO(body))
            if im.format != {"image/png": "PNG", "image/jpeg": "JPEG"}[media]:
                raise ValueError("Image signature mismatch.")
            text = ocr(im)
        elif media == "application/pdf":
            if not body.startswith(b"%PDF-"):
                raise ValueError("Invalid PDF signature.")
            reader = PdfReader(BytesIO(body), strict=True)
            if reader.is_encrypted or not 1 <= len(reader.pages) <= 8:
                raise ValueError("Use an unencrypted PDF with 1–8 pages.")
            parts = []
            for i, page in enumerate(reader.pages):
                part = page.extract_text() or ""
                if not part.strip():
                    import pypdfium2 as pdfium

                    with pdfium.PdfDocument(body) as pdf:
                        pg = pdf[i]
                        width, height = pg.get_size()
                        if width <= 0 or height <= 0:
                            raise ValueError("Invalid page size.")
                        scale = min(2.5, (12_000_000 / (width * height)) ** 0.5)
                        bitmap = pg.render(scale=scale)
                        try:
                            part = ocr(bitmap.to_pil())
                        finally:
                            bitmap.close()
                            pg.close()
                parts.append(part)
                if sum(map(len, parts)) > 60000:
                    raise ValueError("Document exceeds 60,000 characters.")
            text = "\n".join(parts)
        else:
            raise HTTPException(415, "Choose a PDF, JPG, PNG or UTF-8 text document.")
        if not text.strip() or len(text) > 60000 or len(text.splitlines()) > 800:
            raise ValueError("Use legible text within 60,000 characters and 800 lines.")
        return text.strip()
    except HTTPException:
        raise
    except Exception:
        raise HTTPException(
            422,
            "Unreadable or unsupported document. Check its format, dimensions, text and page limits.",
        ) from None


def extract(text):
    lines = text.splitlines()
    clean = [engine.masked(MONEY.sub(" VALUE ", line)) for line in lines]
    predictions = engine.model.decision_function(clean)
    result = []
    issues = []
    currencies = set()

    def add(key, val, i):
        if val is not None and str(val).strip():
            result.append({"label": key, "value": str(val).strip(), "line": i})

    for i, line in enumerate(lines):
        line = line.strip()
        if not line:
            continue
        for key, pattern in {
            "institution": r"(?:university|institution|college)(?: name)?",
            "student": r"student(?: name)?",
            "country": r"country",
            "beneficiary": r"beneficiary(?: identifier| id| name)?",
            "instructions": r"payment instructions",
            "provider": r"provider(?: name)?|bank name",
        }.items():
            match = re.fullmatch(rf"(?:{pattern})\s*:\s*(.+)", line, re.I)
            if match:
                add(key, match[1], i)
        if re.fullmatch(
            r"[\w &,.'’\-]{2,110}(?:University|College|Institute)(?: of [\w .'-]+)?",
            line,
            re.I,
        ):
            add("institution", line, i)
        curr = re.search(r"\b(?:currency)\s*:\s*([A-Z]{3})\b", line, re.I)
        if curr:
            currencies.add(curr[1].upper())
            add("currency", curr[1].upper(), i)
        ref = re.search(
            HINTS["reference"] + r"\s*(?:is|:|#)?\s*([A-Z0-9][A-Z0-9/-]*\d[A-Z0-9/-]*)",
            line,
            re.I,
        )
        if ref:
            add("reference", ref[1], i)
        scores = predictions[i]
        label = next((k for k, p in HINTS.items() if re.search(p, line, re.I)), None)
        if not label and sorted(scores)[-1] - sorted(scores)[-2] > 0.35:
            label = str(engine.model.classes_[scores.argmax()])
        quote = next(
            (k for k, p in QUOTE_KEYS.items() if re.search(p, line, re.I)), None
        )
        money = list(MONEY.finditer(line))
        for match in money:
            unit = (match[1] or match[4]).upper()
            unit = {"£": "GBP", "€": "EUR", "₹": "INR"}.get(unit, unit)
            key = quote or label
            if key in {
                "annual",
                "due",
                "paid",
                "balance",
                "scholarship",
                "debit",
                "net",
                "transfer",
                "processing",
                "intermediary",
                "tax",
            }:
                add(key, (match[2] or match[3]).replace(",", ""), i)
                if unit != "$":
                    add(key + "_currency", unit, i)
                if not quote:
                    if unit == "$":
                        issues.append(
                            "Dollar symbol requires explicit currency confirmation."
                        )
                    else:
                        currencies.add(unit)
                        add("currency", unit, i)
        if len(money) > 1:
            issues.append(f"Line {i + 1} contains several amounts. Review each.")
        if quote == "rate":
            number = re.search(r"(?::|=)\s*([0-9]+(?:\.\d+)?)", line)
            if number:
                add("rate", number[1], i)
        dates = DATE.findall(line)
        if dates and (
            quote in ("expiry", "eta") or label == "deadline" or label == "due"
        ):
            for raw in dates:
                add(
                    quote if quote in ("expiry", "eta") else "deadline",
                    parse_date(raw),
                    i,
                )
        if re.search(
            r"\b(?:superseded|cancelled|unless|disputed|revised|void)\b", line, re.I
        ):
            issues.append(f"Exception wording on line {i + 1}.")
    counts = Counter(f["label"] for f in result)
    kind = next(
        (
            name
            for pattern, name in [
                (r"bank quot|exchange rate|net credit", "bank quotation"),
                (r"fee receipt|payment receipt", "fee receipt"),
                (r"scholarship (letter|award)", "scholarship letter"),
                (r"offer of admission|offer letter", "offer letter"),
                (r"invoice", "tuition invoice"),
            ]
            if re.search(pattern, text, re.I)
        ),
        "tuition letter",
    )
    if kind != "bank quotation":
        for key in ("institution", "reference", "due", "deadline"):
            if counts[key] != 1:
                issues.append(f"Review {key}: {counts[key]} candidate fields.")
        if len(currencies) != 1 or not currencies.issubset(CURRENCIES):
            issues.append("Confirm the billing currency.")
    return {"kind": kind, "fields": result, "issues": list(dict.fromkeys(issues))}
