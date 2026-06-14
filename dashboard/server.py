import glob
import json
import logging
import os
import shutil
import sqlite3
import threading
import time
import traceback
from datetime import datetime, timedelta, timezone
from pathlib import Path

from flask import Flask, jsonify, request, send_file
from curl_cffi import requests

from account_details import empty_account_detail, load_account_details, save_account_detail
from account_config import load_accounts, resolve_email_state
from firefox_profiles import find_profile_for_mount, profile_mount
from provider_logic import build_cookie_header, extract_codex_email, find_email_in_payload, normalize_codex_token_usage, select_claude_org_id

# ---------------------------------------------------------------------------
# Config
# ---------------------------------------------------------------------------
REFRESH_INTERVAL = int(os.environ.get("REFRESH_INTERVAL", "300"))
DEBUG_MODE = os.environ.get("DEBUG", "false").lower() == "true"
CLAUDE_DATA_PATH = Path(os.environ.get("CLAUDE_DATA_PATH", Path.home() / ".claude"))
MOCK_DATA = os.environ.get("MOCK", "false").lower() == "true"
REQUEST_TIMEOUT = 15
FALLBACK_UA = "Mozilla/5.0 (X11; Linux x86_64; rv:145.0) Gecko/20100101 Firefox/145.0"
BASE_DIR = Path(__file__).resolve().parent
DEFAULT_ACCOUNTS_CONFIG = BASE_DIR.parent / "config" / "accounts.json"
ACCOUNTS_CONFIG = Path(os.environ.get("ACCOUNTS_CONFIG", str(DEFAULT_ACCOUNTS_CONFIG)))
DEFAULT_ACCOUNT_DETAILS_PATH = BASE_DIR.parent / "data" / "account-details.json"
ACCOUNT_DETAILS_PATH = Path(os.environ.get("ACCOUNT_DETAILS_PATH", str(DEFAULT_ACCOUNT_DETAILS_PATH)))

logging.basicConfig(
    level=logging.INFO,
    format="[%(asctime)s] %(message)s",
    datefmt="%H:%M:%S",
)
log = logging.getLogger("agent-stats")

app = Flask(__name__)

# ---------------------------------------------------------------------------
# Thread-safe cache
# ---------------------------------------------------------------------------
_lock = threading.Lock()
_cache = {
    "accounts": [],
    "config_error": None,
    "last_fetch": None,
    "next_refresh_at": None,
}
_fetch_lock = threading.Lock()
_claude_org_cache = {}
_ua_cache = {}


# ---------------------------------------------------------------------------
# Config helpers
# ---------------------------------------------------------------------------
def _load_enabled_accounts():
    return load_accounts(ACCOUNTS_CONFIG)


def _profile_path(profile_name):
    return find_profile_for_mount(profile_mount(profile_name))


def _attach_account_details(payload):
    details_by_id = load_account_details(ACCOUNT_DETAILS_PATH)
    enriched_accounts = []
    for account in payload.get("accounts") or []:
        enriched = dict(account)
        enriched["details"] = details_by_id.get(enriched.get("id"), empty_account_detail())
        enriched_accounts.append(enriched)

    enriched_payload = dict(payload)
    enriched_payload["accounts"] = enriched_accounts
    return enriched_payload


# ---------------------------------------------------------------------------
# Firefox profile readers
# ---------------------------------------------------------------------------
def _get_firefox_ua(profile_name):
    if profile_name in _ua_cache:
        return _ua_cache[profile_name]

    profile = _profile_path(profile_name)
    if not profile:
        _ua_cache[profile_name] = FALLBACK_UA
        return FALLBACK_UA

    compat = profile / "compatibility.ini"
    if compat.exists():
        try:
            for line in compat.read_text(errors="ignore").splitlines():
                if line.startswith("LastVersion="):
                    ver = line.split("=", 1)[1].split("_")[0]
                    ua = f"Mozilla/5.0 (X11; Linux x86_64; rv:{ver}) Gecko/20100101 Firefox/{ver}"
                    _ua_cache[profile_name] = ua
                    return ua
        except Exception:
            pass

    prefs = profile / "prefs.js"
    if prefs.exists():
        try:
            for line in prefs.read_text(errors="ignore").splitlines():
                if "general.useragent.override" in line and line.count('"') >= 4:
                    ua = line.split('"')[3]
                    if ua:
                        _ua_cache[profile_name] = ua
                        return ua
        except Exception:
            pass

    _ua_cache[profile_name] = FALLBACK_UA
    return FALLBACK_UA


def _copy_sqlite(src_path, tmp_name):
    if not src_path.exists():
        return None

    tmp_dir = Path(f"/tmp/{tmp_name}")
    tmp_dir.mkdir(exist_ok=True)
    tmp_db = tmp_dir / src_path.name
    try:
        shutil.copy2(src_path, tmp_db)
        for suffix in ("-wal", "-shm"):
            companion = src_path.parent / f"{src_path.name}{suffix}"
            if companion.exists():
                shutil.copy2(companion, tmp_dir / f"{src_path.name}{suffix}")
    except (OSError, IOError) as exc:
        log.warning("Failed to copy %s: %s", src_path, exc)
        return None

    return tmp_db


def _cleanup_tmp(tmp_db):
    if not tmp_db:
        return

    for item in tmp_db.parent.iterdir():
        try:
            item.unlink()
        except OSError:
            pass


def _read_cookies(profile_name, domain):
    profile = _profile_path(profile_name)
    if not profile:
        return []

    tmp_db = _copy_sqlite(profile / "cookies.sqlite", f"cookie_read_{profile_name}")
    if not tmp_db:
        return []

    cookies = []
    try:
        conn = sqlite3.connect(str(tmp_db))
        cur = conn.execute(
            "SELECT name, value, host FROM moz_cookies WHERE host LIKE ? ORDER BY lastAccessed DESC",
            (f"%{domain}%",),
        )
        cookies = cur.fetchall()
        conn.close()
    except sqlite3.Error as exc:
        log.warning("SQLite error for %s/%s: %s", profile_name, domain, exc)
    finally:
        _cleanup_tmp(tmp_db)

    return cookies


def _cookie_string(profile_name, domain):
    return build_cookie_header(_read_cookies(profile_name, domain))


# ---------------------------------------------------------------------------
# Formatting helpers
# ---------------------------------------------------------------------------
def _remaining_from_iso(iso_str):
    if not iso_str or not isinstance(iso_str, str):
        return None
    try:
        dt = datetime.fromisoformat(iso_str.replace("Z", "+00:00"))
        return max(0, int((dt - datetime.now(timezone.utc)).total_seconds()))
    except (ValueError, TypeError, AttributeError):
        return None


def _remaining_from_unix(ts):
    if not ts:
        return None
    try:
        return max(0, int(float(ts) - datetime.now(timezone.utc).timestamp()))
    except (ValueError, TypeError):
        return None


def _unix_to_iso(ts):
    if not ts:
        return None
    try:
        return datetime.fromtimestamp(float(ts), tz=timezone.utc).isoformat()
    except (ValueError, TypeError, OSError):
        return None


def _account_result(account, *, status, plan="unknown", session=None, weekly=None, session_email=None, error=None, extra=None):
    result = {
        "id": account.id,
        "provider": account.provider,
        "label": account.label,
        "profile": account.profile,
        "status": status,
        "plan": plan,
        "session": session,
        "weekly": weekly,
        "error": error,
    }
    result.update(resolve_email_state(account.expected_email, session_email))
    if extra:
        result.update(extra)
    return result


# ---------------------------------------------------------------------------
# HTTP helpers
# ---------------------------------------------------------------------------
def _get(url, profile_name, **kwargs):
    kwargs.setdefault("impersonate", "firefox")
    kwargs.setdefault("timeout", REQUEST_TIMEOUT)
    headers = kwargs.setdefault("headers", {})
    headers.setdefault("User-Agent", _get_firefox_ua(profile_name))
    response = requests.get(url, **kwargs)
    if response.status_code >= 400:
        log.warning("HTTP %d GET %s — %s", response.status_code, url.split("?")[0], response.text[:300])
    return response


# ---------------------------------------------------------------------------
# Provider fetchers
# ---------------------------------------------------------------------------
def fetch_codex(account):
    cookie_str = _cookie_string(account.profile, "chatgpt.com")
    if not cookie_str:
        return _account_result(account, status="offline", error="No cookies for chatgpt.com")

    session_response = _get(
        "https://chatgpt.com/api/auth/session",
        account.profile,
        headers={"Cookie": cookie_str},
    )
    session_response.raise_for_status()
    session_payload = session_response.json()

    token = session_payload.get("accessToken")
    session_email = extract_codex_email(session_payload) or find_email_in_payload(session_payload)
    if not token:
        return _account_result(account, status="error", session_email=session_email, error="No accessToken in session response")

    usage_response = _get(
        "https://chatgpt.com/backend-api/wham/usage",
        account.profile,
        headers={"Authorization": f"Bearer {token}"},
    )
    usage_response.raise_for_status()
    usage = usage_response.json()

    rate_limit = usage.get("rate_limit") or {}
    primary = rate_limit.get("primary_window") or {}
    secondary = rate_limit.get("secondary_window") or {}

    session = {
        "usage_pct": primary.get("used_percent", primary.get("usage_percent", 0)) or 0,
        "reset_at": _unix_to_iso(primary.get("reset_at")),
        "remaining_seconds": _remaining_from_unix(primary.get("reset_at")) or primary.get("reset_after_seconds"),
    }
    weekly = {
        "usage_pct": secondary.get("used_percent", secondary.get("usage_percent", 0)) or 0,
        "reset_at": _unix_to_iso(secondary.get("reset_at")),
        "remaining_seconds": _remaining_from_unix(secondary.get("reset_at")) or secondary.get("reset_after_seconds"),
    }

    token_usage = None
    token_usage_error = None
    try:
        token_response = _get(
            "https://chatgpt.com/backend-api/wham/usage/daily-token-usage-breakdown",
            account.profile,
            headers={"Authorization": f"Bearer {token}"},
        )
        token_response.raise_for_status()
        token_usage = normalize_codex_token_usage(token_response.json())
    except Exception as exc:
        token_usage_error = str(exc)

    return _account_result(
        account,
        status="ok",
        plan=usage.get("plan_type", usage.get("plan", "unknown")),
        session=session,
        weekly=weekly,
        session_email=session_email,
        extra={
            "limit_reached": rate_limit.get("limit_reached", False),
            "credits": usage.get("credits"),
            "token_usage": token_usage,
            "token_usage_error": token_usage_error,
        },
    )


def _get_claude_org(account, headers, force_refresh=False):
    if not force_refresh and account.id in _claude_org_cache:
        return _claude_org_cache[account.id], None

    orgs_response = _get(
        "https://claude.ai/api/organizations",
        account.profile,
        headers=headers,
    )
    orgs_response.raise_for_status()
    orgs_payload = orgs_response.json()
    org_id = select_claude_org_id(orgs_payload)
    if org_id:
        _claude_org_cache[account.id] = org_id
    return org_id, find_email_in_payload(orgs_payload)


def fetch_claude(account):
    cookie_str = _cookie_string(account.profile, "claude.ai")
    if not cookie_str:
        return _account_result(account, status="offline", error="No cookies for claude.ai")

    headers = {
        "Cookie": cookie_str,
        "anthropic-client-platform": "web_claude.ai",
        "anthropic-client-version": "1.0.0",
    }

    org_id, session_email = _get_claude_org(account, headers)
    if not org_id:
        return _account_result(account, status="error", session_email=session_email, error="No organizations found")

    usage_response = _get(
        f"https://claude.ai/api/organizations/{org_id}/usage",
        account.profile,
        headers=headers,
    )
    if usage_response.status_code in (403, 404) and account.id in _claude_org_cache:
        _claude_org_cache.pop(account.id, None)
        org_id, session_email = _get_claude_org(account, headers, force_refresh=True)
        if not org_id:
            return _account_result(account, status="error", session_email=session_email, error="No organizations found")
        usage_response = _get(
            f"https://claude.ai/api/organizations/{org_id}/usage",
            account.profile,
            headers=headers,
        )

    usage_response.raise_for_status()
    usage = usage_response.json()
    if not isinstance(usage, dict):
        return _account_result(account, status="error", session_email=session_email, error="Unexpected usage response")

    def _as_dict(value):
        return value if isinstance(value, dict) else {}

    five_hour = _as_dict(usage.get("five_hour"))
    seven_day = _as_dict(usage.get("seven_day"))

    return _account_result(
        account,
        status="ok",
        plan=usage.get("plan", "Pro"),
        session={
            "usage_pct": five_hour.get("utilization", 0) or 0,
            "reset_at": five_hour.get("resets_at"),
            "remaining_seconds": _remaining_from_iso(five_hour.get("resets_at")),
        },
        weekly={
            "usage_pct": seven_day.get("utilization", 0) or 0,
            "reset_at": seven_day.get("resets_at"),
            "remaining_seconds": _remaining_from_iso(seven_day.get("resets_at")),
        },
        session_email=session_email,
        extra={
            "models": {
                "sonnet": _as_dict(usage.get("seven_day_sonnet")).get("utilization", 0) or 0,
                "opus": _as_dict(usage.get("seven_day_opus")).get("utilization", 0) or 0,
            }
        },
    )


FETCHERS = {
    "codex": fetch_codex,
    "claude": fetch_claude,
}


# ---------------------------------------------------------------------------
# Claude Code local session reader
# ---------------------------------------------------------------------------
def fetch_claude_code_local():
    projects_path = CLAUDE_DATA_PATH / "projects"
    now = datetime.now(timezone.utc)
    session_window = timedelta(hours=5)
    cutoff = now - timedelta(hours=192)

    sessions = {}

    pattern = str(projects_path / "**" / "*.jsonl")
    for fpath in glob.glob(pattern, recursive=True):
        try:
            mtime = datetime.fromtimestamp(os.path.getmtime(fpath), tz=timezone.utc)
            if mtime < cutoff:
                continue
        except OSError:
            continue

        project = os.path.basename(os.path.dirname(fpath))
        session_id = os.path.basename(fpath).replace(".jsonl", "")

        try:
            with open(fpath, encoding="utf-8", errors="ignore") as f:
                for line in f:
                    try:
                        d = json.loads(line)
                    except Exception:
                        continue
                    if d.get("type") != "assistant":
                        continue
                    ts_str = d.get("timestamp")
                    if not ts_str:
                        continue
                    try:
                        ts = datetime.fromisoformat(ts_str.replace("Z", "+00:00"))
                    except Exception:
                        continue
                    if ts < cutoff:
                        continue

                    msg = d.get("message") or {}
                    usage = msg.get("usage") or {}
                    input_tok = usage.get("input_tokens", 0) or 0
                    output_tok = usage.get("output_tokens", 0) or 0
                    cache_create = usage.get("cache_creation_input_tokens", 0) or 0
                    cache_read = usage.get("cache_read_input_tokens", 0) or 0
                    model = msg.get("model", "")

                    if session_id not in sessions:
                        sessions[session_id] = {
                            "id": session_id,
                            "project": project,
                            "start": ts,
                            "last": ts,
                            "input_tokens": 0,
                            "output_tokens": 0,
                            "cache_creation": 0,
                            "cache_read": 0,
                            "messages": 0,
                            "model": model,
                        }
                    s = sessions[session_id]
                    if ts < s["start"]:
                        s["start"] = ts
                    if ts > s["last"]:
                        s["last"] = ts
                    s["input_tokens"] += input_tok
                    s["output_tokens"] += output_tok
                    s["cache_creation"] += cache_create
                    s["cache_read"] += cache_read
                    s["messages"] += 1
                    if model:
                        s["model"] = model
        except Exception:
            continue

    active, recent = [], []
    for s in sessions.values():
        expires_at = s["start"] + session_window
        remaining_s = (expires_at - now).total_seconds()
        elapsed_s = (now - s["start"]).total_seconds()
        elapsed_pct = min(100, max(0, elapsed_s / session_window.total_seconds() * 100))
        total_tok = s["input_tokens"] + s["output_tokens"]
        entry = {
            "id": s["id"][:8],
            "project": s["project"],
            "start": s["start"].isoformat(),
            "expires_at": expires_at.isoformat(),
            "last_message": s["last"].isoformat(),
            "remaining_s": max(0, remaining_s),
            "elapsed_pct": round(elapsed_pct, 1),
            "input_tokens": s["input_tokens"],
            "output_tokens": s["output_tokens"],
            "cache_creation": s["cache_creation"],
            "cache_read": s["cache_read"],
            "total_tokens": total_tok,
            "messages": s["messages"],
            "model": s["model"],
            "active": remaining_s > 0,
        }
        if remaining_s > 0:
            active.append(entry)
        elif s["last"] > now - timedelta(hours=24):
            recent.append(entry)

    active.sort(key=lambda x: x["remaining_s"])

    today_str = now.strftime("%Y-%m-%d")
    today_stats = {}
    stats_path = CLAUDE_DATA_PATH / "stats-cache.json"
    try:
        with open(stats_path, encoding="utf-8") as f:
            stats = json.load(f)
        for day in stats.get("dailyActivity", []):
            if day.get("date") == today_str:
                today_stats = day
                break
    except Exception:
        pass

    return {
        "active_sessions": active,
        "recent_sessions": recent[:5],
        "today": today_stats,
        "fetched_at": now.isoformat(),
    }


# ---------------------------------------------------------------------------
# Fetch orchestration
# ---------------------------------------------------------------------------
def _do_fetch():
    if not _fetch_lock.acquire(blocking=False):
        return

    try:
        try:
            accounts = _load_enabled_accounts()
            config_error = None
        except Exception as exc:
            accounts = []
            config_error = str(exc)
            log.error("Failed to load account config %s: %s", ACCOUNTS_CONFIG, exc)

        with _lock:
            previous = {account["id"]: account for account in _cache.get("accounts") or []}

        now = datetime.now(timezone.utc)
        results = []
        statuses = []

        for account in accounts:
            fetcher = FETCHERS.get(account.provider)
            if not fetcher:
                continue

            try:
                data = fetcher(account)
                
                # If MOCK mode is on and we are offline, inject fake but pretty data
                if MOCK_DATA and data.get("status") == "offline":
                    import random
                    data["status"] = "ok"
                    data["plan"] = "Pro" if account.provider == "claude" else "Plus"
                    data["session"] = {
                        "usage_pct": random.randint(10, 80),
                        "remaining_seconds": random.randint(300, 7200),
                        "reset_at": (now + timedelta(minutes=random.randint(5, 120))).isoformat()
                    }
                    data["weekly"] = {
                        "usage_pct": random.randint(5, 40),
                        "remaining_seconds": 0,
                    }
                    if account.provider == "claude":
                        data["extra"] = {"models": {"sonnet": random.randint(1, 20), "opus": 0}}
                    data["session_email"] = account.expected_email
                    data["email_match"] = True

                if data.get("status") == "ok":
                    data["last_success"] = now.isoformat()
                results.append(data)
                statuses.append(f"{account.id}: {data.get('status')}")
            except Exception as exc:
                log.error("Fetch error for %s\n%s", account.id, traceback.format_exc())
                prev = previous.get(account.id)
                if prev and prev.get("last_success"):
                    stale = dict(prev)
                    stale["status"] = "stale"
                    stale["error"] = str(exc)
                    results.append(stale)
                    statuses.append(f"{account.id}: stale")
                else:
                    results.append(_account_result(account, status="error", error=str(exc)))
                    statuses.append(f"{account.id}: error")

        payload = {
            "accounts": results,
            "config_error": config_error,
            "last_fetch": now.isoformat(),
            "next_refresh_at": (now + timedelta(seconds=REFRESH_INTERVAL)).isoformat(),
        }
        with _lock:
            _cache.update(payload)

        if statuses:
            log.info(" | ".join(statuses))
        elif config_error:
            log.info("config error: %s", config_error)
    finally:
        _fetch_lock.release()


def _background_loop():
    while True:
        _do_fetch()
        time.sleep(REFRESH_INTERVAL)


# ---------------------------------------------------------------------------
# Flask routes
# ---------------------------------------------------------------------------
@app.route("/")
def index():
    return send_file("dashboard.html")

@app.route("/cinematic")
def cinematic():
    return send_file("cinematic.html")


@app.route("/favicon.ico")
@app.route("/favicon.svg")
def favicon():
    response = send_file(BASE_DIR / "favicon.svg", mimetype="image/svg+xml", max_age=0)
    response.cache_control.no_store = True
    return response


@app.route("/api/data")
def api_data():
    with _lock:
        payload = dict(_cache)
    return jsonify(_attach_account_details(payload))


@app.route("/api/refresh", methods=["GET", "POST"])
def api_refresh():
    _do_fetch()
    with _lock:
        payload = dict(_cache)
    return jsonify(_attach_account_details(payload))


@app.route("/api/account-details/<account_id>", methods=["PUT"])
def api_account_details(account_id):
    try:
        known_ids = {account.id for account in _load_enabled_accounts()}
    except Exception as exc:
        return jsonify({"error": str(exc)}), 500

    if account_id not in known_ids:
        return jsonify({"error": "Unknown account"}), 404

    try:
        details = save_account_detail(ACCOUNT_DETAILS_PATH, account_id, request.get_json(silent=True) or {})
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400

    return jsonify({"id": account_id, "details": details})


_claude_code_cache: dict = {"data": None, "ts": 0.0}
_CLAUDE_CODE_TTL = 60  # seconds

@app.route("/api/claude-code-local")
def api_claude_code_local():
    now = time.monotonic()
    if _claude_code_cache["data"] and now - _claude_code_cache["ts"] < _CLAUDE_CODE_TTL:
        return jsonify(_claude_code_cache["data"])
    try:
        data = fetch_claude_code_local()
        _claude_code_cache["data"] = data
        _claude_code_cache["ts"] = now
        return jsonify(data)
    except Exception as exc:
        log.error("claude-code-local error: %s", exc)
        return jsonify({"error": str(exc)}), 500


@app.route("/antigravity")
def antigravity_page():
    return send_file("antigravity.html")


@app.route("/api/antigravity")
def api_antigravity():
    """Return RAW usage data from Claude API for all Claude accounts."""
    try:
        accounts = _load_enabled_accounts()
    except Exception as exc:
        return jsonify({"error": str(exc)}), 500

    results = []
    for account in accounts:
        if account.provider != "claude":
            continue

        cookie_str = _cookie_string(account.profile, "claude.ai")
        if not cookie_str:
            results.append({
                "id": account.id,
                "label": account.label,
                "email": account.expected_email,
                "status": "offline",
                "error": "No cookies for claude.ai",
                "raw_usage": None,
            })
            continue

        headers = {
            "Cookie": cookie_str,
            "anthropic-client-platform": "web_claude.ai",
            "anthropic-client-version": "1.0.0",
        }

        try:
            org_id, session_email = _get_claude_org(account, headers)
            if not org_id:
                results.append({
                    "id": account.id,
                    "label": account.label,
                    "email": session_email or account.expected_email,
                    "status": "error",
                    "error": "No organizations found",
                    "raw_usage": None,
                })
                continue

            usage_response = _get(
                f"https://claude.ai/api/organizations/{org_id}/usage",
                account.profile,
                headers=headers,
            )
            usage_response.raise_for_status()
            raw_usage = usage_response.json()

            results.append({
                "id": account.id,
                "label": account.label,
                "email": session_email or account.expected_email,
                "org_id": org_id,
                "status": "ok",
                "error": None,
                "raw_usage": raw_usage,
            })
        except Exception as exc:
            results.append({
                "id": account.id,
                "label": account.label,
                "email": account.expected_email,
                "status": "error",
                "error": str(exc),
                "raw_usage": None,
            })

    return jsonify({
        "accounts": results,
        "fetched_at": datetime.now(timezone.utc).isoformat(),
    })


@app.route("/api/cookies")
def api_cookies():
    if not DEBUG_MODE:
        return jsonify({"error": "Debug mode disabled"}), 403

    try:
        accounts = _load_enabled_accounts()
    except Exception as exc:
        return jsonify({"error": str(exc)}), 500

    domains = {
        "codex": ("chatgpt.com", "__Secure-next-auth.session-token"),
        "claude": ("claude.ai", "sessionKey"),
    }
    result = {"accounts": []}
    for account in accounts:
        domain, key_cookie = domains[account.provider]
        cookies = _read_cookies(account.profile, domain)
        names = [cookie[0] for cookie in cookies]
        key_found = key_cookie in names or any(name.startswith(key_cookie + ".") for name in names)
        result["accounts"].append(
            {
                "id": account.id,
                "provider": account.provider,
                "profile": account.profile,
                "profile_path": str(_profile_path(account.profile)),
                "domain": domain,
                "total": len(cookies),
                "key_present": key_found,
                "names": names,
            }
        )
    return jsonify(result)


# ---------------------------------------------------------------------------
# Startup
# ---------------------------------------------------------------------------
def _claude_code_prefetch():
    try:
        data = fetch_claude_code_local()
        _claude_code_cache["data"] = data
        _claude_code_cache["ts"] = time.monotonic()
        log.info("Claude Code local cache warmed (%d active sessions)", len(data.get("active_sessions", [])))
    except Exception as exc:
        log.warning("Claude Code prefetch failed: %s", exc)

if os.environ.get("DISABLE_BACKGROUND_THREAD", "false").lower() != "true":
    _thread = threading.Thread(target=_background_loop, daemon=True)
    _thread.start()
    threading.Thread(target=_claude_code_prefetch, daemon=True).start()
    log.info("Agent Stats started — refresh every %ds, config=%s", REFRESH_INTERVAL, ACCOUNTS_CONFIG)


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=8777, debug=True, use_reloader=False)
