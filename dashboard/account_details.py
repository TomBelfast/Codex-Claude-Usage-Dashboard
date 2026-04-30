import json
import re
from pathlib import Path


ACCOUNT_DETAIL_FIELDS = ("email", "password", "added_date", "purchase_link")
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
URL_SCHEME_RE = re.compile(r"^[a-z][a-z0-9+.-]*://", re.IGNORECASE)


def empty_account_detail():
    return {field: "" for field in ACCOUNT_DETAIL_FIELDS}


def normalize_account_detail(payload):
    if not isinstance(payload, dict):
        raise ValueError("account detail payload must be an object")

    detail = empty_account_detail()
    for field in ACCOUNT_DETAIL_FIELDS:
        value = payload.get(field, "")
        detail[field] = str(value).strip() if value is not None else ""

    if detail["added_date"] and not DATE_RE.match(detail["added_date"]):
        raise ValueError("added_date must use YYYY-MM-DD")

    if detail["purchase_link"] and not URL_SCHEME_RE.match(detail["purchase_link"]):
        detail["purchase_link"] = f"https://{detail['purchase_link']}"

    return detail


def load_account_details(path):
    detail_path = Path(path)
    if not detail_path.exists():
        return {}

    raw = json.loads(detail_path.read_text(encoding="utf-8"))
    entries = raw.get("accounts") if isinstance(raw, dict) else None
    if not isinstance(entries, dict):
        return {}

    details = {}
    for account_id, payload in entries.items():
        if isinstance(account_id, str) and isinstance(payload, dict):
            details[account_id] = normalize_account_detail(payload)
    return details


def save_account_detail(path, account_id, payload):
    if not account_id:
        raise ValueError("account_id is required")

    detail_path = Path(path)
    details = load_account_details(detail_path)
    details[str(account_id)] = normalize_account_detail(payload)

    detail_path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = detail_path.with_suffix(f"{detail_path.suffix}.tmp")
    tmp_path.write_text(
        json.dumps({"accounts": details}, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    tmp_path.replace(detail_path)
    return details[str(account_id)]
