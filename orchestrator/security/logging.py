"""Privacy-preserving structured logging helpers."""
import logging
from typing import Optional


def log_safe_event(
    logger: logging.Logger,
    level: int,
    event: str,
    *,
    status_code: Optional[int] = None,
    error_type: Optional[str] = None,
    record_count: Optional[int] = None,
) -> None:
    """Log only allowlisted count and status fields."""
    fields = [f"event={event}"]
    if status_code is not None:
        fields.append(f"status_code={status_code}")
    if error_type is not None:
        fields.append(f"error_type={error_type}")
    if record_count is not None:
        fields.append(f"record_count={record_count}")
    logger.log(level, "%s", " ".join(fields))


def log_safe_exception(
    logger: logging.Logger,
    level: int,
    event: str,
    error: BaseException,
    *,
    record_count: Optional[int] = None,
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
    )
