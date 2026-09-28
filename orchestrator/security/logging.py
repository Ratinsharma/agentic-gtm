"""Privacy-preserving structured logging helpers.

Only allowlisted, sanitized fields are ever written: event name, HTTP status,
error type, record count, request id, a hashed principal tag and a masked
client address. There is deliberately no field for a request body, header,
cookie, query string or secret, so a caller cannot leak one by mistake, and
every value is validated before it reaches the log line so a crafted input can
never forge a new field or split a line.
"""
import hashlib
import logging
import re
from datetime import datetime, timezone
from typing import Optional, TextIO

# Field values must be short, printable, separator-free ASCII. Anything else is
# dropped rather than escaped: a value that cannot be sanitized is not logged.
_SAFE_VALUE = re.compile(r"\A[A-Za-z0-9._:@/+-]{1,64}\Z")
_PRINCIPAL_VALUE = re.compile(r"\Aprincipal:sha256:[0-9a-f]{8,32}\Z")
_CLIENT_VALUE = re.compile(r"\A(client:)?[0-9A-Fa-f:./]{1,64}\Z")


class TimestampFormatter(logging.Formatter):
    """Formatter that keeps the line structured *and* time-stamped.

    A security log without a timestamp cannot answer "which account hit
    `login_locked` last Tuesday?", which is the first question of any incident
    review. The default `%(message)s` format used elsewhere in the repo threw
    that away, so both servers share this one instead.
    """

    def formatTime(self, record: logging.LogRecord, datefmt: Optional[str] = None) -> str:
        moment = datetime.fromtimestamp(record.created, tz=timezone.utc)
        return moment.isoformat(timespec="milliseconds").replace("+00:00", "Z")


def stdout_formatter() -> logging.Formatter:
    """The repo-wide stdout log format: UTC timestamp, level, structured body."""
    return TimestampFormatter("%(asctime)s %(levelname)s %(name)s %(message)s")


def configure_stdout(level: str = "INFO", stream: Optional[TextIO] = None) -> None:
    """Install the shared stdout format for the root logger, once.

    Used by the web entrypoint so a container's stdout carries timestamps
    without every call site having to remember a formatter.
    """
    handler = logging.StreamHandler(stream)
    handler.setFormatter(stdout_formatter())
    root = logging.getLogger()
    for existing in list(root.handlers):
        root.removeHandler(existing)
    root.addHandler(handler)
    root.setLevel(getattr(logging, level.upper(), logging.INFO))


def _safe_value(value: object) -> Optional[str]:
    """Return the value when it is safe to log verbatim, otherwise ``None``."""
    if value is None or isinstance(value, bool):
        return None
    if not isinstance(value, str):
        value = str(value)
    return value if _SAFE_VALUE.match(value) else None


def principal_tag(identifier: Optional[str]) -> Optional[str]:
    """Return a stable, non-reversible tag for an account identifier.

    Used instead of an email address so logs stay correlatable without holding
    personal data.
    """
    if not isinstance(identifier, str) or not identifier.strip():
        return None
    digest = hashlib.sha256(identifier.strip().casefold().encode("utf-8")).hexdigest()
    return f"principal:sha256:{digest[:16]}"


def client_tag(address: Optional[str]) -> Optional[str]:
    """Return a masked client address (IPv4 /24, IPv6 /48) for triage.

    Rate-limit and lockout investigations still work from the masked value,
    while the exact host stays out of the logs.
    """
    if not isinstance(address, str) or not address.strip():
        return None
    text = address.strip()
    if ":" in text:
        groups = text.split(":")
        return ":".join(groups[:3]) + "::/48"
    parts = text.split(".")
    if len(parts) == 4 and all(part.isdigit() for part in parts):
        return f"{parts[0]}.{parts[1]}.{parts[2]}.0/24"
    return None


def _int_field(value: object) -> Optional[int]:
    return value if isinstance(value, int) and not isinstance(value, bool) else None


def log_safe_event(
    logger: logging.Logger,
    level: int,
    event: str,
    *,
    status_code: Optional[int] = None,
    error_type: Optional[str] = None,
    record_count: Optional[int] = None,
    request_id: Optional[str] = None,
    principal: Optional[str] = None,
    reason: Optional[str] = None,
    client: Optional[str] = None,
) -> None:
    """Log only allowlisted, sanitized count, status and correlation fields.

    ``principal`` must be a tag produced by :func:`principal_tag` (a raw
    identifier is dropped) and ``client`` is masked by :func:`client_tag` before
    it is written, so no caller can leak an address by passing it unfiltered.
    """
    fields = [f"event={_safe_value(event) or 'unknown'}"]
    for key, value in (
        ("request_id", _safe_value(request_id)),
        ("reason", _safe_value(reason)),
    ):
        if value is not None:
            fields.append(f"{key}={value}")
    if principal is not None and _PRINCIPAL_VALUE.match(principal):
        fields.append(principal)
    masked_client = client_tag(client)
    if masked_client is not None and _CLIENT_VALUE.match(masked_client):
        fields.append(f"client={masked_client}")
    safe_status = _int_field(status_code)
    if safe_status is not None:
        fields.append(f"status_code={safe_status}")
    safe_count = _int_field(record_count)
    if safe_count is not None:
        fields.append(f"record_count={safe_count}")
    safe_error = _safe_value(error_type)
    if safe_error is not None:
        fields.append(f"error_type={safe_error}")
    logger.log(level, "%s", " ".join(fields))


def log_safe_exception(
    logger: logging.Logger,
    level: int,
    event: str,
    error: BaseException,
    *,
    record_count: Optional[int] = None,
    request_id: Optional[str] = None,
    principal: Optional[str] = None,
) -> None:
    """Log an exception type and HTTP status without serializing provider data."""
    response = getattr(error, "response", None)
    status_code = getattr(response, "status_code", None)
    log_safe_event(
        logger,
        level,
        event,
        status_code=status_code if isinstance(status_code, int) else None,
        error_type=type(error).__name__,
        record_count=record_count,
        request_id=request_id,
        principal=principal,
    )
