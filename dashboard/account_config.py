import json
from dataclasses import dataclass
from pathlib import Path


SUPPORTED_PROVIDERS = {"codex", "claude", "openrouter"}
SUPPORTED_PROFILES = {
    "firefox_1",
    "firefox_2",
    "firefox_3",
    "firefox_4",
    "firefox_5",
    "firefox_6",
    "firefox_7",
    "firefox_8",
    "firefox_9",
    "firefox_10",
    "none",
}


@dataclass(frozen=True)
class AccountConfig:
    id: str
    provider: str
    label: str
    profile: str
    expected_email: str
    enabled: bool = True
    api_key: str = ""


def load_accounts(path):
    config_path = Path(path)
    raw = json.loads(config_path.read_text(encoding="utf-8"))
    entries = raw.get("accounts")
    if not isinstance(entries, list):
        raise ValueError("accounts.json must contain an 'accounts' list")

    accounts = []
    seen_ids = set()
    for entry in entries:
        account = _parse_account(entry)
        if account.id in seen_ids:
            raise ValueError(f"Duplicate account id: {account.id}")
        seen_ids.add(account.id)
        if account.enabled:
            accounts.append(account)
    return accounts


def resolve_email_state(expected_email, session_email):
    expected = _normalize_email(expected_email)
    session = _normalize_email(session_email)
    if session:
        return {
            "email": session,
            "email_source": "session",
            "email_verified": session == expected,
            "email_mismatch": bool(expected and session != expected),
        }
    return {
        "email": expected or "",
        "email_source": "configured" if expected else "unavailable",
        "email_verified": False,
        "email_mismatch": False,
    }


def _parse_account(entry):
    if not isinstance(entry, dict):
        raise ValueError("Each account entry must be an object")

    required = ["id", "provider", "label", "profile", "expected_email"]
    missing = [field for field in required if not entry.get(field)]
    if missing:
        raise ValueError(f"Missing required account fields: {', '.join(missing)}")

    provider = str(entry["provider"]).strip().lower()
    if provider not in SUPPORTED_PROVIDERS:
        raise ValueError(f"Unsupported provider: {provider}")

    profile = str(entry["profile"]).strip()
    if profile not in SUPPORTED_PROFILES:
        raise ValueError(f"Unsupported profile: {profile}")

    return AccountConfig(
        id=str(entry["id"]).strip(),
        provider=provider,
        label=str(entry["label"]).strip(),
        profile=profile,
        expected_email=_normalize_email(entry["expected_email"]) or "",
        enabled=bool(entry.get("enabled", True)),
        api_key=str(entry.get("api_key", "")).strip(),
    )


def _normalize_email(value):
    if value is None:
        return None
    email = str(value).strip().lower()
    return email or None
