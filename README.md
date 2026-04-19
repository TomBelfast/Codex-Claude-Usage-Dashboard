# Agent Usage Dashboard

Self-hosted monitoring dashboard optimized for visual efficiency and real-time management of `OpenAI Codex` and `Claude` accounts.

`v2` (Current) is optimized for visual excellence:

- **Full-Screen Layout**: Zero-scroll interface (100vh) designed for head-up monitoring (3x2 grid).
- **Vivid Progress Monitoring**: High-intensity colors with dynamic thresholding.
- **Smart Reset Ranking**: Automatic priority queue of account resets with visual progress indicators.
- **Multi-Instance Isolation**: 4 isolated Firefox containers mapping sessions to specific AI profiles.

![Dashboard](docs/screenshot.png)

## Features

- **Responsive 100vh Grid**: Perfectly fits any screen without scrolling (optimized for 3x2 account layout).
- **Vivid Usage Bars**: Color-coded limits (0-33% Green, 34-66% Yellow, 67-100% Red) with increasing intensity and glow as limits are approached.
- **Dynamic Reset Ranking**: 
    - Top 3 upcoming resets ranked #1, #2, #3.
    - Solid background progress bars filling as reset approaches.
    - Heat-map color interpolation (Red → Yellow → Green) showing readiness at a glance.
- **Isolated Firefox sessions**: Separate containers for persistent login states.
- **Account-level mapping**: Easy configuration of mappings between Firefox profiles and AI providers.
- **Manual refresh**: Endpoint for immediate data synchronization.

## Quick Start

### Prerequisites

- Docker Desktop / Docker Engine
- Docker Compose

### Setup

1. Edit [`config/accounts.json`](config/accounts.json) and set your real email addresses.
2. Start the stack:

```bash
docker compose up -d --build
```

3. Open the Firefox noVNC sessions and log in:
   - `http://localhost:5801` → `firefox_1`
   - `http://localhost:5802` → `firefox_2`
   - `http://localhost:5803` → `firefox_3`
   - `http://localhost:5804` → `firefox_4`
4. Open `http://localhost:8777` to see the dashboard.

## Live Visual Dev Mode

Use this mode when you are iterating on layout, colors, spacing, or small Flask/UI changes and want them visible immediately without rebuilding the image each time.

Start live mode for the dashboard service only:

```bash
docker compose -f docker-compose.yml -f docker-compose.dev.yml up -d dashboard
```

What updates immediately:

- `dashboard/dashboard.html`
- `dashboard/cinematic.html`
- Python files inside `dashboard/` via `gunicorn --reload`

Workflow:

1. Keep Firefox containers running as usual.
2. Edit files in `dashboard/`.
3. Refresh `http://localhost:8777`.
4. For Python changes, wait a moment for Gunicorn to reload automatically.

When you still need a full rebuild:

- `dashboard/requirements.txt`
- `dashboard/Dockerfile`
- `docker-compose.yml`
- `docker-compose.dev.yml`
- any dependency or base image change

Return to the normal rebuilt container:

```bash
docker compose up -d --build dashboard
```

Or rebuild the whole stack:

```bash
docker compose up -d --build
```

Important:

- do not run `python dashboard/server.py` in parallel with Docker
- the live mode mounts `./dashboard` into the container, so edits are read directly from your working tree
- current visual changes should be made in the files actually served by Flask, mainly `dashboard/dashboard.html` and `dashboard/cinematic.html`

### Suggested Mapping

- `firefox_1` → `Codex 1 + Claude 1`
- `firefox_2` → `Codex 2 + Claude 2`
- `firefox_3` → `Codex 3`
- `firefox_4` → `Codex 4`

You can change that mapping in [`config/accounts.json`](config/accounts.json) without touching code.

## Configuration

The main runtime config is [`config/accounts.json`](config/accounts.json):

```json
{
  "accounts": [
    {
      "id": "codex_1",
      "provider": "codex",
      "label": "Codex 1",
      "profile": "firefox_1",
      "expected_email": "codex1@example.com",
      "enabled": true
    }
  ]
}
```

Supported values:

- `provider`: `codex` or `claude`
- `profile`: `firefox_1` to `firefox_4`

Optional environment overrides:

| Variable | Default | Description |
|----------|---------|-------------|
| `REFRESH_INTERVAL` | `300` | Data refresh interval in seconds |
| `DEBUG` | `false` | Enables `/api/cookies` |
| `TZ` | `Europe/Warsaw` | Timezone inside containers |
| `ACCOUNTS_CONFIG` | `/app/config/accounts.json` | Path to account config inside dashboard container |

## API Endpoints

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/` | GET | Dashboard UI |
| `/api/data` | GET | Current cached data |
| `/api/refresh` | GET | Force an immediate refresh |
| `/api/cookies` | GET | Cookie diagnostics (`DEBUG=true`) |

## Security Notes

This project is intended for private, trusted environments.

- `:5801` to `:5804` give full browser access to logged-in accounts
- `:8777` exposes account usage and configured emails
- do not publish these ports directly to the public internet

## Troubleshooting

- No data: open the matching Firefox window and verify the account is still logged in
- Wrong email shown: check [`config/accounts.json`](config/accounts.json) and relogin if needed
- Stale tile: the session likely expired; relogin only in the affected Firefox
- Cookie debug: set `DEBUG=true`, restart, then open `/api/cookies`
- Different data on `localhost` vs public domain: make sure no extra local process like `python dashboard/server.py` is running on port `8777`

## Deferred Integrations

`Cursor Pro` and `Antigravity` are intentionally deferred from `v1`.

- Cursor official sources reviewed on `2026-04-19` support team/admin APIs, but no confirmed public usage API for individual Pro accounts was found
- Antigravity official sources reviewed on `2026-04-19` confirm quota behavior, but no confirmed public individual usage API suitable for a reliable integration was found

Details are recorded in:

- [docs/superpowers/specs/2026-04-19-multi-account-dashboard-design.md](docs/superpowers/specs/2026-04-19-multi-account-dashboard-design.md)
- [docs/superpowers/plans/2026-04-19-multi-account-dashboard.md](docs/superpowers/plans/2026-04-19-multi-account-dashboard.md)

## Documentation

- [Architecture](docs/architecture.md)
- [Cookie Flow](docs/cookie-flow.md)
- [API Endpoints](docs/api-endpoints.md)
- [Design System](docs/design-system.md)

## License

MIT. See [LICENSE](LICENSE).
