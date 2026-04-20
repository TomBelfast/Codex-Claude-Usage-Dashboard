# Obsidian Multi-Vault MCP Router Design

**Date:** 2026-04-20

## Goal

Add a universal Obsidian integration for `Codex` using `MCP`, with support for:

- multiple vaults
- local Windows hosts
- remote Proxmox-hosted Obsidian instances
- one consistent tool surface for agents

The system should let Codex read, write, search, patch, open, and trigger selected Obsidian commands across one or many vaults without coupling Codex directly to individual vault endpoints.

For `v1`, deployment may start with only `1` configured vault while preserving a multi-vault architecture.

## Scope

### In scope

- a central `MCP router` for Codex
- routing requests to multiple `Obsidian Local REST API` endpoints
- explicit vault selection on every vault-scoped tool call
- per-vault access policy:
  - allowed paths
  - blocked paths
  - optional read-only mode
  - command allowlist
- LAN deployment for both local and remote hosts
- support for Obsidian daily notes, tags, note search, and selected commands
- startup health checks and vault availability reporting
- audit-friendly operational logging
- ability to start `v1` with only `1` configured vault without changing the tool model

### Out of scope

- exposing vault APIs or the MCP router to the public internet
- writing a brand new Obsidian plugin
- direct Codex-to-vault connections
- implicit "current vault" behavior
- unrestricted access to all Obsidian commands
- embedding the MCP router into the existing Flask dashboard service
- automatic discovery of vaults on the network

## Context

The chosen backend is `Obsidian Local REST API`, which already provides:

- authenticated note CRUD
- targeted heading, block, and frontmatter updates
- periodic note access
- search
- tags
- command execution
- file opening in the Obsidian UI

This makes a new plugin unnecessary for `v1`. The missing piece is a stable `MCP` layer that presents these capabilities to Codex across one or many vaults with explicit routing and safety controls.

## Requirements

The router must support one or more managed vaults. Each managed vault must satisfy the following:

- it is served by its own Obsidian instance
- it has its own `Obsidian Local REST API` endpoint
- it is reachable from the router over the private LAN
- it has a dedicated API key
- it is assigned a distinct `vault_id`

Recommended deployment pattern for a multi-vault deployment:

- `vault A -> https://host-a:27124`
- `vault B -> https://host-b:27124`
- `vault C -> https://host-c:27125`

Port reuse across different hosts is acceptable. Distinct ports are only required when multiple vault-serving Obsidian instances run on the same host.

## Architecture

The system uses a single central `MCP router` as the agent-facing integration point.

### Components

#### 1. MCP Router

The router exposes a fixed set of tools to Codex. It validates the requested `vault`, applies local policy checks, forwards the request to the correct Obsidian REST endpoint, and normalizes responses and errors.

#### 2. Vault Registry

The router loads a registry of configured vaults at startup. Each vault entry defines connection details and access policy.

#### 3. REST Client Layer

The client layer talks to each configured `Obsidian Local REST API` instance over HTTPS using bearer-token authentication. It handles TLS mode, request timeouts, and response normalization.

#### 4. Policy Layer

The policy layer enforces path restrictions, read-only mode, and command allowlists before any request is sent to a vault.

#### 5. Health Layer

At startup and on demand, the router checks whether each vault is reachable and authenticated. Vault health is exposed through MCP tools.

#### 6. Audit Logging

The router logs operational metadata for each call without logging note contents by default.

## Routing Model

Every vault-scoped operation must include a `vault` parameter. The router must never assume a default vault.

This is a deliberate safety rule:

- it prevents accidental writes to the wrong vault
- it keeps agent behavior explicit and reviewable
- it scales cleanly from one configured vault to many vaults

Rejected alternative:

- one globally active vault switched outside the tool call

This model is not suitable for Codex because it creates hidden mutable state and makes cross-vault work unreliable.

## MCP Tool Surface

`v1` should expose a small, stable tool set:

- `list_vaults()`
- `ping_vault(vault)`
- `read_note(vault, path, target_type?, target?)`
- `write_note(vault, path, content, mode)`
- `patch_note(vault, path, target_type, target, operation, content, content_type?)`
- `search_notes(vault, mode, query_or_payload)`
- `daily_note(vault, period, date?, operation?, content?)`
- `list_tags(vault)`
- `run_command(vault, command_id)`
- `open_note(vault, path)`

Behavioral rules:

- `write_note.mode` is limited to `replace`, `append`, or `prepend`
- `daily_note.operation` is limited to `read`, `replace`, `append`, or `prepend`
- all write-capable tools fail on read-only vaults
- all path-based tools enforce path policy before the REST request
- all command execution goes through an allowlist
- search and daily-note helpers are wrappers over the underlying REST endpoints, not independent stateful features

## Vault Configuration

The router should use a portable config file plus environment-provided secrets.

Recommended fields per vault:

- `id`
- `name`
- `base_url`
- `api_key_env`
- `tls_mode`
- `cert_path`
- `allowed_paths`
- `blocked_paths`
- `read_only`
- `command_allowlist`
- `enabled`
- `timeout_seconds`

Configuration defaults:

- `allowed_paths` is required; an empty list means deny all path access
- `blocked_paths` defaults to an empty list
- `command_allowlist` defaults to an empty list, which means no commands may run
- `read_only` defaults to `false`
- `cert_path` is required when `tls_mode` is `pinned_cert`

Example:

```yaml
vaults:
  - id: personal
    name: Personal Vault
    base_url: https://192.168.1.20:27124
    api_key_env: OBSIDIAN_API_KEY_PERSONAL
    tls_mode: pinned_cert
    cert_path: /etc/obsidian-certs/personal.crt
    allowed_paths:
      - Daily/
      - Projects/
      - Inbox/
    blocked_paths:
      - .obsidian/
      - Templates/
      - Archive/private/
    read_only: false
    command_allowlist: []
    enabled: true
    timeout_seconds: 15
```

Secrets must not be committed to the repository.

## Path Safety

Path handling must be strict.

Rules:

- normalize all incoming paths before evaluation
- reject path traversal attempts such as `../`
- evaluate `blocked_paths` before `allowed_paths`
- deny access when a path falls outside the allowlist
- deny hidden Obsidian internals such as `.obsidian/` unless explicitly allowed

This policy must be enforced in the router, not delegated to prompt discipline.

## Command Safety

`run_command` is useful but potentially broad. For `v1`, command execution must be restricted per vault.

Rules:

- no unrestricted command execution
- only explicitly allowlisted commands may run
- read-only vaults should reject mutating or high-risk commands
- command ids should be logged in audit metadata

The router should treat command execution as privileged capability, not as a general-purpose escape hatch.

## Network Model

The deployment target is a private local network only.

Assumptions:

- all Obsidian instances are reachable over LAN
- no vault endpoint is exposed to the public internet
- the MCP router is the only Codex-facing integration point

This model is intended to work both:

- on the same Windows machine as Codex and Obsidian
- from a central host talking to multiple Proxmox-hosted vault endpoints on the LAN

## TLS Model

`Obsidian Local REST API` uses HTTPS and self-signed certificates by default. The router should support:

- `strict` for fully trusted certificates
- `pinned_cert` for known self-signed certs
- `insecure_local` for explicitly accepted local-only verification bypass

Recommended default for `v1`:

- prefer `pinned_cert`
- allow `insecure_local` only by explicit configuration

## Deployment

The MCP router should be a small standalone service, separate from the existing Flask dashboard.

Reasons:

- the dashboard and the router solve different problems
- MCP lifecycle and dashboard HTTP lifecycle are independent
- keeping the router separate makes deployment simpler on both Windows and Proxmox
- the router can evolve without coupling to dashboard release cadence

Deployment targets:

- local process on Windows
- container or service on a Proxmox-managed Linux host

The same configuration format should work in both environments.

## Startup and Health Checks

At startup, the router should validate:

- config schema
- presence of required environment variables
- endpoint reachability
- authentication success
- TLS handling mode

Vault health should be surfaced to Codex via `list_vaults()` and `ping_vault(vault)`.

Health statuses:

- `healthy`
- `unreachable`
- `auth_failed`
- `tls_failed`
- `disabled`

## Error Model

The router should return stable, machine-readable errors.

Suggested error codes:

- `vault_not_found`
- `vault_disabled`
- `path_not_allowed`
- `path_blocked`
- `read_only_vault`
- `command_not_allowed`
- `remote_unreachable`
- `auth_failed`
- `tls_validation_failed`
- `obsidian_api_error`
- `invalid_request`

Responses should preserve enough detail for debugging without leaking secrets.

## Logging and Audit

Default logs should include:

- timestamp
- vault id
- tool name
- target path if applicable
- command id if applicable
- result status
- latency

Default logs should not include:

- full note contents
- API keys
- authorization headers

## Testing

`v1` should include:

- config validation tests
- path policy tests
- read-only enforcement tests
- command allowlist tests
- error mapping tests
- integration tests using mocked Obsidian REST responses

Optional smoke tests may be run against a real local vault, but they should not be required for the default test suite.

## Success Criteria

The design is successful when:

- Codex can use one MCP endpoint to work with one or many vaults
- every vault operation is explicit about its target vault
- local Windows and remote Proxmox hosts use the same architecture
- unsafe paths and commands are blocked centrally
- the router remains independent from the existing dashboard service

## Alternatives Considered

### Direct REST integration without MCP

Rejected for the main user workflow. It would work for scripts, but not for the desired Codex tool integration experience.

### Writing a new Obsidian plugin

Rejected for `v1`. `Obsidian Local REST API` already covers the needed capabilities, so a new plugin would duplicate existing functionality.

### Single active vault model

Rejected. It creates hidden state and is a poor fit for agent-driven workflows.

## Sources

Reviewed on `2026-04-20`:

- `Obsidian Local REST API` interactive docs: https://coddingtonbear.github.io/obsidian-local-rest-api/
- `Obsidian Local REST API` README: https://github.com/coddingtonbear/obsidian-local-rest-api
- network-access discussion referencing bind-address usage: https://github.com/coddingtonbear/obsidian-local-rest-api/discussions/166
- alternative plugin with built-in REST + MCP model: https://github.com/dsebastien/obsidian-cli-rest
