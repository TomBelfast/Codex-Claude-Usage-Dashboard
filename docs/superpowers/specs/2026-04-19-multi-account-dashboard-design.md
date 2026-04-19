# Multi-Account Dashboard Design

**Date:** 2026-04-19

## Goal

Extend the dashboard from a single shared Firefox session to a reliable multi-account setup for:

- `4` Codex accounts
- `2` Claude accounts

The UI should show separate tiles for each account and display the logged-in email.

## Scope

### In scope

- `4` independent Firefox services in Docker Compose
- Per-account mapping from dashboard tiles to Firefox profiles
- Separate dashboard tiles for `Codex 1-4` and `Claude 1-2`
- Account email display in the UI
- Stable persisted sessions per Firefox via separate Docker volumes
- Updated setup workflow and docs

### Out of scope

- Kimi and Z-AI in `v1`
- Cursor integration in `v1`
- Antigravity integration in `v1`
- One-Firefox multi-container/multi-profile isolation

## Architecture

The system will use `4` separate Firefox containers for reliability. Each Firefox gets its own persistent volume and noVNC port. The Python dashboard reads each Firefox profile independently and fetches account usage per mapped tile.

Instead of assuming exactly one `codex` and one `claude` source, the backend will load a configuration file describing account tiles and which Firefox profile each tile should use.

## Account Mapping

`config/accounts.json` defines the visible dashboard accounts.

Each account entry contains:

- `id`
- `provider`
- `label`
- `profile`
- `expected_email`
- `enabled`

Example mapping:

- `codex_1 -> firefox_1`
- `claude_1 -> firefox_1`
- `codex_2 -> firefox_2`
- `claude_2 -> firefox_2`
- `codex_3 -> firefox_3`
- `codex_4 -> firefox_4`

This explicit mapping avoids hidden assumptions and supports future reconfiguration without code changes.

## Email Handling

The UI must always show an email for each configured tile. To keep `v1` reliable:

- `expected_email` is the primary configured value
- the backend will attempt provider-side email extraction when available
- if runtime email matches configured email, mark it verified
- if runtime email is unavailable, still display configured email
- if runtime email conflicts with configured email, mark the tile with a mismatch warning

This keeps the UX stable without making the whole dashboard depend on undocumented identity fields.

## API Shape

The backend response changes from fixed provider keys to a list:

```json
{
  "accounts": [
    {
      "id": "codex_1",
      "provider": "codex",
      "label": "Codex 1",
      "profile": "firefox_1",
      "email": "a@example.com",
      "email_source": "session",
      "email_verified": true,
      "status": "ok",
      "plan": "plus",
      "session": { "usage_pct": 12.5, "reset_at": "...", "remaining_seconds": 3600 },
      "weekly": { "usage_pct": 44.0, "reset_at": "...", "remaining_seconds": 86400 },
      "last_success": "...",
      "error": null
    }
  ],
  "last_fetch": "...",
  "next_refresh_at": "..."
}
```

## UI

The dashboard will show separate tiles for:

- `Codex 1`
- `Codex 2`
- `Codex 3`
- `Codex 4`
- `Claude 1`
- `Claude 2`

Each tile shows:

- label
- email
- plan
- session usage
- weekly usage
- tile status
- small profile hint such as `firefox_1`

The setup banner will explain which noVNC port corresponds to which Firefox service and which accounts should be logged in there.

## Docker Layout

Compose will define:

- `firefox_1` on `5801`
- `firefox_2` on `5802`
- `firefox_3` on `5803`
- `firefox_4` on `5804`
- `dashboard` on `8777`

Each Firefox service gets an independent volume:

- `firefox_1_data`
- `firefox_2_data`
- `firefox_3_data`
- `firefox_4_data`

The dashboard mounts each volume read-only under a distinct path.

## Error Handling

- Missing cookies for a mapped provider: show `offline`
- Fetch failure with previous success: show `stale`
- Email mismatch: show `warning` state on the tile
- Missing Claude login in a Firefox that still contains a Codex login: Codex continues working independently

## Deferred Integrations

### Cursor Pro

Deferred to later. On 2026-04-19, the official material found supports:

- pricing and usage visibility on the dashboard
- official Admin API for `Teams/Enterprise`

But there is no confirmed public official usage API for individual `Cursor Pro` accounts in the sources reviewed.

Sources:

- https://cursor.com/pricing/
- https://docs.cursor.com/account/rate-limits
- https://docs.cursor.com/account/teams/admin-api

### Antigravity / Google AI Pro

Deferred to later. On 2026-04-19, official sources confirm higher rate limits and five-hour quota refresh for Pro/Ultra, but no confirmed public individual usage API suitable for a reliable dashboard integration was found in the reviewed sources.

Sources:

- https://blog.google/feed/new-antigravity-rate-limits-pro-ultra-subsribers/
- https://one.google.com/intl/pt_pt/about/google-ai-plans/
