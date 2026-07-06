# Security Policy

## Important

This is an **autonomous agent system** that can call AI APIs. Treat every deployment as security-sensitive.

## Critical defaults

- **`AGENT_API_KEY` is empty by default** — all API endpoints are unauthenticated.
  Never expose the backend beyond localhost without setting a strong `AGENT_API_KEY`.
- Never commit `.env` to version control — it contains API keys.

## Hardening checklist

1. Set `AGENT_API_KEY` to a strong random value
2. Set `CORS_ORIGINS` to explicit origins
3. Put the service behind a reverse proxy with TLS for production
4. Set real API keys in `.env` from `.env.example`

## Built-in protections (v0.2.0+)

- **Governance Gate**: every tool call runs through RBAC + rate limiting + injection scan
- **Path Jail**: `read_file` / `list_dir` / `git_*` reject absolute paths, `..` traversal, and paths outside workspace
- **Write Tool Protection**: `write_file` / `edit_file` are `moderate` risk, blocked for `user` role by default; requires `TOOL_WRITE_MODE=on` to enable
- **Audit Log**: all tool calls recorded in `logs/audit.jsonl` with timestamp, decision, duration. **Note:** tool parameters are recorded verbatim — do not pass secrets as tool arguments.
- **API Key Redaction**: LLM error messages are sanitized before logging to prevent accidental key leakage
- **Rate Limit**: max 10 tool calls/minute per user (configurable via `GOVERNANCE_RATE_LIMIT` in `.env`)
- **SSE Event Validation**: frontend parses standard EventSource format with proper origin checking

## Reporting a vulnerability

Please **do not open public issues for security vulnerabilities.**
Email the maintainer with a clear description, reproduction steps, and impact.

## Supported versions

Only the latest release is supported.
