"""Use UTF-8 for Windows CLI streams without changing POSIX or text-only streams."""
from __future__ import annotations

import sys
from typing import TextIO


def configure_windows_utf8(stream: TextIO) -> TextIO:
    """Keep injected StringIO streams usable alongside real standard streams."""
    if sys.platform == "win32" and hasattr(stream, "reconfigure"):
        stream.reconfigure(encoding="utf-8")
    return stream
