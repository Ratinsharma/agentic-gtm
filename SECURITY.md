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
- Dependency vulnerabilities in `requirements.txt` / `requirements-dev.txt`. These are surfaced and patched via [Dependabot](.github/dependabot.yml), which checks **pip** and **github-actions** ecosystems **weekly**. Please disclose in private first if you believe an advisory is being missed.

**Out of scope**

- Third-party services and integrations (Slack, SendGrid, Notion, Google, OpenAI, Anthropic, LinkedIn, etc.) — report to the vendor.
- Vulnerable dependencies with no upstream fix published (we can only pin or upgrade once a fix exists).
- Social engineering, physical attacks, and denial-of-service against infrastructure this project does not operate.
- Scanner findings with no demonstrated impact in this codebase.

## Honest Limitations

This is unreleased, pre-1.0 open-source software. There is **no production deployment and no production SLA**: no uptime guarantee, no guaranteed patch window for a live service, because none is operated. The response targets above are a best-effort maintenance commitment for the repository itself, not a contractual support agreement.
