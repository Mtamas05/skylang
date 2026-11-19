from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional


class SkyLangError(Exception):
    """Alaposztály minden SkyLang fordítási és futásidejű hibához."""

    category: str = "Fordítási hiba"

    def __init__(
        self,
        message: str,
        line: int = 1,
        col: int = 1,
        length: int = 1,
        hint: Optional[str] = None,
    ) -> None:
        super().__init__(message)
        self.message = message
        self.line = max(1, line)
        self.col = max(1, col)
        self.length = max(1, length)
        self.hint = hint

    def __str__(self) -> str:
        base = f"[{self.category}] ({self.line}. sor, {self.col}. oszlop): {self.message}"
        if self.hint:
            return f"{base} (Tipp: {self.hint})"
        return base


class LexicalError(SkyLangError):
    """Lexikális elemzés során keletkező hiba."""

    category: str = "Lexikális hiba"


class SyntaxError(SkyLangError):
    """Szintaktikai elemzés során keletkező hiba."""

    category: str = "Szintaktikai hiba"


class SemanticError(SkyLangError):
    """Szemantikai és dimenzió-ellenőrzési hiba."""

    category: str = "Szemantikai hiba"


class RuntimeFlightError(SkyLangError):
    """Futásidejű szimulációs és repülésbiztonsági hiba."""

    category: str = "Futásidejű repülési hiba"


@dataclass
class DiagnosticEngine:
    """Rust/Clang stílusú hibadiagnosztikai megjelenítő és hibagyűjtő."""

    source: str
    filename: str = "<bemenet>"
    errors: list[SkyLangError] = field(default_factory=list)
    _lines: list[str] = field(init=False, repr=False)

    def __post_init__(self) -> None:
        self._lines = self.source.splitlines()

    def report(self, error: SkyLangError) -> None:
        """Hiba regisztrálása a diagnosztikai motorban."""
        self.errors.append(error)

    def has_errors(self) -> bool:
        """Igaz, ha legalább egy hiba regisztrálva lett."""
        return len(self.errors) > 0

    def clear(self) -> None:
        """Összes tárolt hiba törlése."""
        self.errors.clear()

    def format_error(self, error: SkyLangError) -> str:
        """Egyetlen hiba formázása Rust/Clang stílusban."""
        header = (
            f"[{error.category}] Hiba ({error.line}. sor, {error.col}. oszlop): "
            f"{error.message}"
        )
        location = f"  --> {self.filename}:{error.line}:{error.col}"

        line_num_str = str(error.line)
        gutter_pad = " " * len(line_num_str)

        if 1 <= error.line <= len(self._lines):
            raw_line = self._lines[error.line - 1]
        else:
            raw_line = ""

        # Tabulátorok egységesítése az oszlop-igazítás érdekében
        display_line = raw_line.replace("\t", "    ")
        prefix = raw_line[: max(0, error.col - 1)]
        visual_col = len(prefix.replace("\t", "    ")) + 1
        caret_offset = " " * max(0, visual_col - 1)
        carets = "^" * max(1, error.length)

        parts = [
            header,
            location,
            f" {gutter_pad} |",
            f" {line_num_str} | {display_line}",
            f" {gutter_pad} | {caret_offset}{carets}",
        ]
        if error.hint:
            parts.append(f" {gutter_pad} = Tipp: {error.hint}")

        return "\n".join(parts)

    def format_all(self) -> str:
        """Az összes összegyűjtött hiba formázott szövege."""
        if not self.errors:
            return ""
        formatted = [self.format_error(err) for err in self.errors]
        summary = f"\nÖsszesen {len(self.errors)} hiba található."
        return "\n\n".join(formatted) + "\n" + summary
