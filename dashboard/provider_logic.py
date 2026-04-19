import re


EMAIL_RE = re.compile(r"([A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,})", re.IGNORECASE)


def extract_codex_email(session_payload):
    if not isinstance(session_payload, dict):
        return None

    user = session_payload.get("user")
    if isinstance(user, dict):
        email = user.get("email")
        if email:
            return str(email).strip().lower() or None

    return None


def build_cookie_header(cookie_rows):
    seen = set()
    parts = []
    for name, value, host in cookie_rows:
        key = (name, host)
        if key in seen:
            continue
        seen.add(key)
        parts.append(f"{name}={value}")
    return "; ".join(parts)


def find_email_in_payload(value):
    if isinstance(value, dict):
        for key in ("email", "email_address", "primary_email"):
            email = value.get(key)
            if isinstance(email, str) and "@" in email:
                return email.strip().lower() or None
        for child in value.values():
            found = find_email_in_payload(child)
            if found:
                return found
        return None

    if isinstance(value, list):
        for item in value:
            found = find_email_in_payload(item)
            if found:
                return found
        return None

    if isinstance(value, str):
        match = EMAIL_RE.search(value)
        if match:
            return match.group(1).strip().lower()

    return None


def select_claude_org_id(org_payload):
    if isinstance(org_payload, list):
        for org in org_payload:
            if not isinstance(org, dict):
                continue
            capabilities = org.get("capabilities", [])
            if "chat" in capabilities:
                return org.get("uuid")
        for org in org_payload:
            if isinstance(org, dict) and org.get("uuid"):
                return org.get("uuid")
        return None

    if isinstance(org_payload, dict):
        if org_payload.get("uuid"):
            return org_payload.get("uuid")
        data = org_payload.get("data")
        if isinstance(data, list):
            return select_claude_org_id(data)

    return None
