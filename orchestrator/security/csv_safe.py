"""CSV formula-injection protection."""
import unicodedata
from collections.abc import Mapping


def sanitize_csv_value(value: object) -> object:
    """Prefix formula-like strings while leaving non-string values unchanged."""
    if not isinstance(value, str):
        return value

    for character in value:
        if character in "\t\r":
            return f"'{value}"
        is_leading_noise = character.isspace() or unicodedata.category(character).startswith(
            "C"
        )
        if not is_leading_noise:
            return f"'{value}" if character in "=+-@" else value
    return value


def sanitize_csv_row(row: Mapping[str, object]) -> dict[str, object]:
    """Return a CSV row with every value passed through formula-injection protection."""
    return {key: sanitize_csv_value(value) for key, value in row.items()}
