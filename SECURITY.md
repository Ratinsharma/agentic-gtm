# Security Policy

## Supported Versions

Only the current code on `main` receives security fixes. There are no versioned releases and no backports.

| Ref               | Supported |
| ----------------- | --------- |
| `main` (HEAD)     | Yes       |
| Any older commit  | No        |

## Reporting a Vulnerability

Please **do not** open a public GitHub issue for security reports.

- **Email:** ratinsharma99@gmail.com
- **Include:** description of the issue, affected files/commits, reproduction steps, and potential impact.
- **PGP / encrypted disclosure:** available on request (reply to your first email).

### Response SLA

| Stage                      | Target              |
| -------------------------- | ------------------- |
| Acknowledgement            | ≤ **5 business days** |
| Initial triage / status    | ≤ 5 business days     |
| Fix or mitigation planning | Best effort, agreed per report |

If you receive no acknowledgement within 5 business days, reply to the same thread to escalate.

## Scope

**In scope**

- Vulnerabilities in this repository's own code (`orchestrator/`, `workflows/`, `tests/`, scripts, configs).
- Committed secrets or credentials — report immediately.
- Dependency vulnerabilities declared in `requirements.txt` or `pyproject.toml`. The Security workflow runs `pip-audit` against the runtime requirements and project dependencies. Please disclose in private first if you believe an advisory is being missed.

**Out of scope**

- Third-party services and integrations (Slack, SendGrid, Notion, Google, OpenAI, Anthropic, LinkedIn, etc.) — report to the vendor.
- Vulnerable dependencies with no upstream fix published (we can only pin or upgrade once a fix exists).
- Social engineering, physical attacks, and denial-of-service against infrastructure this project does not operate.
- Scanner findings with no demonstrated impact in this codebase.

## Production Secret Policy

When deployed on Render, production credentials and tokens must be configured only in the service's encrypted environment secret fields. Do not place secrets in source control, `.env` files copied into an image, build arguments, non-secret environment fields, command-line arguments, generated CSV/JSON exports, or logs. `.env.example` contains names only and must never contain real values.

Production operators must rotate every API token, password, private key, and connected-app credential at least every **90 days**, even when no incident is suspected. Suspected exposure, accidental logging, staff departure, provider compromise, or any other security incident requires **immediate revocation and rotation**, without waiting for the 90-day interval. Revoke the old credential, review access and provider logs, preserve sanitized incident evidence, and follow the reporting process above.

## Logging and Export Privacy

Operational logs may include record counts, stable non-secret identifiers, event names, and sanitized status/error types. They must not include request or response bodies, authorization headers, prompts, email addresses, deal/objection bodies, or provider error bodies. CSV exports must treat all cells as untrusted and apply the formula-injection control in `orchestrator/security/csv_safe.py` before writing.

## Security Tooling Policy

Security scanners are development and CI tooling, not runtime dependencies. Install the bounded tool versions with `python -m pip install -e ".[security]"`; Python 3.10+ remains the minimum runtime. The pre-commit configuration and `.github/workflows/security.yml` define dependency audit, Bandit, and secret-scan policy. A report may only state that a scan passed when that scan actually ran; if a tool is unavailable, report it as not run rather than passed.

## Honest Limitations

This is unreleased, pre-1.0 open-source software. If deployed on Render, deployment operators remain responsible for availability, incident response, access controls, and patch timing. The response targets above are a best-effort maintenance commitment for the repository itself, not a contractual support agreement.
