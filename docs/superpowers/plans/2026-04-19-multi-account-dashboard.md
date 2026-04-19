# Multi-Account Dashboard Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build a reliable `4 Codex + 2 Claude` dashboard backed by `4` isolated Firefox profiles in Docker.

**Architecture:** Move from fixed single-provider state to configured account tiles mapped to distinct Firefox profile mounts. Keep provider fetching per account independent so one broken session does not block other tiles.

**Tech Stack:** Docker Compose, Python 3.12, Flask, Gunicorn, curl_cffi, vanilla HTML/CSS/JS

---

### Task 1: Add configuration and profile layout

**Files:**
- Create: `config/accounts.json`
- Modify: `docker-compose.yml`
- Modify: `.env.example`

- [ ] Add an account mapping file for `codex_1..4` and `claude_1..2`.
- [ ] Replace the single Firefox service with `firefox_1..4`, separate noVNC ports, and separate persistent volumes.
- [ ] Mount the four Firefox volumes into the dashboard as read-only profile roots.

### Task 2: Add test coverage for account config and provider mapping

**Files:**
- Create: `dashboard/tests/test_account_config.py`
- Create: `dashboard/tests/test_provider_mapping.py`
- Modify: `dashboard/requirements.txt`

- [ ] Write failing tests for account config loading, validation, and provider/profile grouping.
- [ ] Run the tests to confirm they fail for the expected missing functionality.
- [ ] Add the minimal runtime helpers needed to make those tests pass.

### Task 3: Refactor backend to account-based fetching

**Files:**
- Create: `dashboard/account_config.py`
- Create: `dashboard/firefox_profiles.py`
- Modify: `dashboard/server.py`

- [ ] Extract account loading and validation out of `server.py`.
- [ ] Add profile-aware cookie/localStorage readers that accept a profile root instead of using one implicit profile.
- [ ] Replace the fixed cache structure with an `accounts` list and shared metadata fields.
- [ ] Preserve stale-data behavior per account.

### Task 4: Add provider fetchers with email reporting

**Files:**
- Modify: `dashboard/server.py`
- Modify: `docs/api-endpoints.md`

- [ ] Update Codex fetching to return per-account data and best-effort email extraction from the session payload.
- [ ] Update Claude fetching to return per-account data and configured-email fallback with mismatch reporting.
- [ ] Ensure one provider failure does not block the remaining accounts in the same refresh cycle.

### Task 5: Rebuild the frontend around configured account tiles

**Files:**
- Modify: `dashboard/dashboard.html`

- [ ] Change the frontend data model from fixed provider keys to the `accounts[]` list.
- [ ] Render separate tiles for `Codex 1-4` and `Claude 1-2`.
- [ ] Show email, verification state, plan, usage bars, and source Firefox profile in each tile.
- [ ] Update the setup banner to explain the `5801-5804` login workflow.

### Task 6: Update docs and verify end-to-end

**Files:**
- Modify: `README.md`
- Modify: `docs/architecture.md`
- Modify: `docs/cookie-flow.md`

- [ ] Update setup instructions, account config examples, and noVNC port mapping.
- [ ] Run Python tests for the new helper modules.
- [ ] Run the app locally via Docker Compose and verify all services start.
- [ ] Capture any remaining gaps and fix them before completion.
