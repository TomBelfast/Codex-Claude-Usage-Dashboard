# Cookie Flow

## How Firefox Stores Cookies

Firefox stores cookies in a SQLite file: `cookies.sqlite` inside the profile directory.

Path in the dashboard container:
```
/firefox/firefox_N/profile/cookies.sqlite
or
/firefox/firefox_N/.mozilla/firefox/<profile>/cookies.sqlite
```

Table: `moz_cookies` — columns: `name`, `value`, `host`, `path`, `expiry`, `lastAccessed`, etc.

## Profile Auto-Detection

For each mounted Firefox root (`firefox_1` to `firefox_4`), the dashboard searches in order:

1. `profile/cookies.sqlite` for the `jlesage/firefox` layout
2. `.mozilla/firefox/*.default-release/cookies.sqlite`
3. `.mozilla/firefox/*.default/cookies.sqlite`
4. first recursive hit for `cookies.sqlite`

## WAL Lock — Why We Copy

Firefox uses SQLite in WAL (Write-Ahead Logging) mode. The file is locked during writes. Direct reads from another process may:
- Return incomplete data
- Throw `database is locked`

### Safe Reading Procedure

1. **Copy all three files** to `/tmp`:
   - `cookies.sqlite`
   - `cookies.sqlite-wal`
   - `cookies.sqlite-shm`

   All three are **required**. Without `-wal` and `-shm` the data may be inconsistent or empty.

2. Use `shutil.copy2()` — preserves metadata.

3. Read from the copy:
   ```sql
   SELECT name, value FROM moz_cookies
   WHERE host LIKE '%{domain}%'
   ORDER BY lastAccessed DESC
   ```

4. Delete temp files after reading.

## Key Cookies per Service

| Service | Domain | Key Cookie | Usage |
|---------|--------|------------|-------|
| OpenAI Codex | chatgpt.com | `__Secure-next-auth.session-token` | Full cookie string → exchange for Bearer token |
| Claude | claude.ai | `sessionKey` | Full cookie string + custom headers |

## Account Mapping

The dashboard does not infer tile ownership from cookies alone. It uses `config/accounts.json` to map each UI tile to:

- provider
- Firefox profile
- expected email

Example:

- `codex_1 -> firefox_1`
- `claude_1 -> firefox_1`
- `codex_2 -> firefox_2`

## What Happens When a Session Expires

- Backend receives an auth error (401/403) from the API
- Cache keeps the last valid data for that one account and marks it stale
- Dashboard shows stale data with a visual indicator on that tile
- User reopens only the affected Firefox noVNC session (`:5801` to `:5804`)
- Endpoint `/api/cookies` (DEBUG=true) allows checking cookies per configured account
