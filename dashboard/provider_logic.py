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


def normalize_codex_token_usage(payload):
    if not isinstance(payload, dict):
        return None

    rows = payload.get("data")
    if not isinstance(rows, list):
        return None

    days = []
    for row in rows:
        if not isinstance(row, dict):
            continue
        day = row.get("date")
        surfaces = row.get("product_surface_usage_values") or {}
        if not isinstance(day, str) or not isinstance(surfaces, dict):
            continue

        normalized_surfaces = {}
        for name, value in surfaces.items():
            try:
                normalized_surfaces[str(name)] = round(float(value), 4)
            except (TypeError, ValueError):
                continue

        days.append(
            {
                "date": day,
                "total": round(sum(normalized_surfaces.values()), 4),
                "surfaces": normalized_surfaces,
            }
        )

    days.sort(key=lambda item: item["date"])
    if not days:
        return {
            "units": payload.get("units") or "unknown",
            "group_by": payload.get("group_by") or "day",
            "daily": [],
            "summary": {"last_24h": 0, "last_7d": 0, "last_30d": 0, "avg_7d": 0, "avg_30d": 0, "peak_day": None},
            "top_surfaces": [],
        }

    def _sum_recent(count):
        return round(sum(day["total"] for day in days[-count:]), 4)

    def _avg_recent(count):
        recent = days[-count:]
        return round(sum(day["total"] for day in recent) / len(recent), 4) if recent else 0

    surface_totals = {}
    for day in days:
        for name, value in day["surfaces"].items():
            surface_totals[name] = surface_totals.get(name, 0) + value

    peak_day = max(days, key=lambda item: item["total"])
    return {
        "units": payload.get("units") or "unknown",
        "group_by": payload.get("group_by") or "day",
        "daily": days,
        "summary": {
            "last_24h": days[-1]["total"],
            "last_7d": _sum_recent(7),
            "last_30d": _sum_recent(30),
            "avg_7d": _avg_recent(7),
            "avg_30d": _avg_recent(30),
            "peak_day": peak_day,
            "latest_date": days[-1]["date"],
            "days_observed": len(days),
        },
        "top_surfaces": [
            {"name": name, "total": round(total, 4)}
            for name, total in sorted(surface_totals.items(), key=lambda item: item[1], reverse=True)
            if total > 0
        ],
    }
