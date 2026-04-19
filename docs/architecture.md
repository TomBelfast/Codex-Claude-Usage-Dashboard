# Architecture

## Data Flow

```
┌───────────────────────────────────────────────────────────────────────┐
│ Docker Host                                                           │
│                                                                       │
│  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐   │
│  │ firefox_1   │  │ firefox_2   │  │ firefox_3   │  │ firefox_4   │   │
│  │ :5801       │  │ :5802       │  │ :5803       │  │ :5804       │   │
│  └──────┬──────┘  └──────┬──────┘  └──────┬──────┘  └──────┬──────┘   │
│         │                │                │                │          │
│         └──────────────┬─┴────────────────┴────────────────┘          │
│                        │                                               │
│                        ▼                                               │
│                 ┌────────────────┐                                     │
│                 │ Dashboard      │                                     │
│                 │ Python/Flask   │                                     │
│                 │ :8777          │                                     │
│                 └───────┬────────┘                                     │
│                         ▼                                              │
│                 ┌────────────────┐                                     │
│                 │ External APIs  │                                     │
│                 │ chatgpt.com    │                                     │
│                 │ claude.ai      │                                     │
│                 └────────────────┘                                     │
└───────────────────────────────────────────────────────────────────────┘
```

## Components

### Firefox Containers

Each `jlesage/firefox` service:

- exposes one noVNC UI on `5801` to `5804`
- owns one persistent Docker volume
- stores its own Firefox profile and cookies
- can hold one Codex session and optionally one Claude session

### Dashboard (Python/Flask/Gunicorn)

- mounts all Firefox volumes read-only under `/firefox/firefox_1` to `/firefox/firefox_4`
- reads `config/accounts.json` to know which tile maps to which profile
- fetches Codex or Claude usage per configured account
- keeps per-account stale data if a single fetch fails
- exposes:
  - `GET /`
  - `GET /api/data`
  - `GET /api/refresh`
  - `GET /api/cookies` when `DEBUG=true`

### Dashboard UI

- one tile per configured account
- shows configured/runtime email, usage bars, status, and source profile
- setup banner points to the correct noVNC port per profile

## Shared Storage

```
firefox_1_data -> /firefox/firefox_1 (ro)
firefox_2_data -> /firefox/firefox_2 (ro)
firefox_3_data -> /firefox/firefox_3 (ro)
firefox_4_data -> /firefox/firefox_4 (ro)
```
