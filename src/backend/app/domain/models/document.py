from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class ExportFile:
    content: bytes
    media_type: str
    filename: str
    inline: bool = False


@dataclass(frozen=True)
class PdfSection:
    title: str | None
    headers: Sequence[str]
    rows: Sequence[Sequence[Any]]
    numeric_columns: frozenset[int] = frozenset()
    footer: Sequence[Any] | None = None
    widths: Sequence[float] | None = None  # relative column widths
