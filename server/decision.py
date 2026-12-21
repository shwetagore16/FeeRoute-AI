"""Structured letter evidence and date-only decisions for the fixed exercise."""

import re
from collections import defaultdict
from datetime import date, datetime

from reference import engine

DAY = engine.as_of
MAX_CHARS = 16000
MAX_LINES = 150
KEYS = {
    "annual": "Annual tuition",
    "paid": "Prior deposit",
    "due": "Current instalment",
    "deadline": "Receipt deadline",
    "reference": "Payment reference",
}
PATTERNS = {
    "annual": engine.amount_pattern,
    "paid": engine.amount_pattern,
    "due": engine.amount_pattern,
    "deadline": engine.date_pattern,
    "reference": engine.ref_pattern,
}
REQUIRED = ("due", "deadline", "reference")
EXCEPTION = re.compile(
    r"\b(cancelled|ignore|superseded|revised|not|unless|disputed|void)\b", re.I
)
OTHER_CURRENCY = re.compile(
    r"[$€₹¥]|\b(?:USD|EUR|INR|AUD|CAD|JPY|CHF|NZD|SGD|AED|dollars?|euros?|rupees?)\b",
    re.I,
)
# Both records come from the exercise, independently of the uploaded text.
DIRECTORY = {"institution": "Demo University", "destination": "GB-DEMO-TUITION"}
BANK_RECORDS = {
    "match": dict(DIRECTORY),
    "mismatch": {"institution": "Demo University", "destination": "GB-DEMO-OTHER"},
}


def beneficiary(scenario):
    matched = BANK_RECORDS[scenario] == DIRECTORY
    return {
        "matched": matched,
        "institution": DIRECTORY["institution"],
        "directory_id": DIRECTORY["destination"],
        "bank_id": BANK_RECORDS[scenario]["destination"],
    }


def analyse(document):
    lines = [line.strip() for line in document.splitlines() if line.strip()]
    if len(document) > MAX_CHARS or len(lines) > MAX_LINES:
        raise ValueError("Use up to 16,000 characters and 150 non-empty lines.")
    found = defaultdict(list)
    issues = []
    evidence = []

    def issue(message, indices):
        issues.append({"message": message, "lines": indices})

    if not lines:
        issue("Paste the synthetic letter before analysis.", [])
    for index, line in enumerate(lines):
        label = "other"
        if EXCEPTION.search(line):
            issue("Check exception wording and clarify the instruction.", [index])
        if OTHER_CURRENCY.search(line):
            issue("This exercise supports whole GBP amounts only.", [index])
        if re.search(r"\d", line):
            norm = engine.masked(line)
            scores = engine.model.decision_function([norm])[0]
            label = str(engine.model.classes_[scores.argmax()])
            top = sorted(scores)[-2:]
            gap = top[1] - top[0]
            similarity = (
                engine.features.transform([norm]) @ engine.train_matrix.T
            ).max() / 2
            if label in PATTERNS:
                values = re.findall(PATTERNS[label], line, re.I)
                if label in ("annual", "paid", "due") and len(values) == 1:
                    remainder = re.sub(engine.amount_pattern, "", line, flags=re.I)
                    if re.search(r"\d|[-−]\s*(?:£|GBP)", remainder, re.I) or re.search(
                        r"[-−]\s*(?:£|GBP)", line, re.I
                    ):
                        values = []
                if len(values) == 1 and gap >= 0.30 and similarity >= 0.28:
                    value = values[0]
                    try:
                        if label == "deadline":
                            value = (
                                datetime.strptime(value, "%d %B %Y").date().isoformat()
                            )
                        elif label == "reference":
                            value = value.upper()
                        else:
                            value = int(value.replace(",", ""))
                            if value <= 0 or value > 100_000_000:
                                raise ValueError
                        found[label].append({"value": value, "line": index})
                    except ValueError:
                        issue("Check the date or amount on this line.", [index])
                elif label in REQUIRED or re.search(r"£|GBP", line, re.I):
                    issue(
                        f"Unclear {KEYS[label].lower()}. Use one explicit value on this line.",
                        [index],
                    )
            if gap < 0.20 and any(re.search(p, line, re.I) for p in PATTERNS.values()):
                issue(
                    "This line could have more than one meaning. Clarify it.", [index]
                )
            if (
                re.search(r"\b(?:instalment|due now|payable now)\b", line, re.I)
                and label != "due"
            ):
                issue("Clarify the current instalment on its own line.", [index])
        elif re.search(
            r"\b(deadline|instalment|receipt date|payment reference|due now)\b",
            line,
            re.I,
        ):
            issue("A payment instruction has no readable value.", [index])
        evidence.append({"text": line, "label": label, "index": index})
    for key in KEYS:
        if len(found[key]) > 1:
            issue(
                f"Multiple values for {KEYS[key].lower()}. Keep one clear instruction.",
                [entry["line"] for entry in found[key]],
            )
        elif key in REQUIRED and not found[key]:
            issue(f"Missing {KEYS[key].lower()}.", [])
    return {
        "lines": evidence,
        "fields": {k: v[0] for k, v in found.items() if len(v) == 1},
        "issues": issues,
        "ready": not issues,
    }


def quotes(scenario="standard"):
    rows = []
    for name, price, net, eta, expiry in engine.offers:
        if scenario == "expired":
            expiry = date(2027, 1, 10)
        if scenario == "missing" and name == "C":
            net = None
        rows.append(dict(id=name, debit=price, net=net, eta=eta, expiry=expiry))
    return rows


def compare(fields, offers, today=DAY):
    due = fields["due"]["value"]
    deadline = date.fromisoformat(fields["deadline"]["value"])
    rows, eligible = [], []
    for offer in offers:
        price, net, eta, expiry = (offer[k] for k in ("debit", "net", "eta", "expiry"))
        if None in (price, net, eta, expiry) or price <= 0:
            reason = "Missing offer terms"
        elif expiry < today or eta < today:
            reason = "Expired offer terms"
        elif net < due:
            reason = f"£{due - net:,} short"
        elif net > due:
            reason = f"£{net - due:,} over the fee"
        elif eta > deadline:
            days = (eta - deadline).days
            reason = f"{days} day{'s' if days != 1 else ''} late"
        else:
            reason = "Full fee on time"
            eligible.append(offer)
        rows.append(
            {**offer, "eligible": reason == "Full fee on time", "reason": reason}
        )
    eligible.sort(key=lambda row: (row["debit"], row["id"]))
    return {
        "rows": rows,
        "winner": eligible[0] if eligible else None,
        "runner": eligible[1]["id"] if len(eligible) > 1 else None,
        "difference": eligible[1]["debit"] - eligible[0]["debit"]
        if len(eligible) > 1
        else None,
    }
