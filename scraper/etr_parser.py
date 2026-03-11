"""
scraper/etr_parser.py — ETR string parser

Parses Kubra ETR (Estimated Time of Restoration) strings into a typed tuple
at write time so downstream queries don't need format detection.

Exports:
    parse_etr(raw) -> tuple[str, int | None]
"""
import logging
import re
from datetime import datetime, timezone

logger = logging.getLogger(__name__)

# Quick pre-check regex before calling the heavier fromisoformat()
_ISO_RE = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}")


def parse_etr(raw: str | None) -> tuple[str, int | None]:
    """Parse a raw ETR string into (etr_type, etr_timestamp).

    ETR formats and their outputs:
        None          -> ("null", None)
        "ETR-EXP"     -> ("expired", None)
        ISO 8601 str  -> ("timestamp", <epoch seconds as int>)
        anything else -> ("unknown", None)  [+ warning logged]

    Args:
        raw: Verbatim ETR value from Kubra (may be None).

    Returns:
        A (etr_type, etr_timestamp) tuple where etr_type is one of
        "null", "expired", "timestamp", or "unknown".
    """
    if raw is None:
        return ("null", None)

    if raw == "ETR-EXP":
        return ("expired", None)

    if _ISO_RE.match(raw):
        try:
            # Python 3.11+ handles 'Z' natively; for 3.10 compatibility replace it
            normalized = raw.replace("Z", "+00:00")
            dt = datetime.fromisoformat(normalized)
            # Convert to UTC epoch seconds
            epoch = int(dt.astimezone(timezone.utc).timestamp())
            return ("timestamp", epoch)
        except ValueError:
            pass  # fall through to unknown

    logger.warning("parse_etr: unrecognised ETR format %r — storing as unknown", raw)
    return ("unknown", None)
