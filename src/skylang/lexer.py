from __future__ import annotations

import re
from typing import Optional

from skylang.diagnostics import LexicalError
from skylang.tokens import KEYWORDS, SUPPORTED_UNITS, Token, TokenType


class Lexer:
    """Reguláris kifejezésekre épülő lexikális elemző a SkyLang nyelvhez."""

    _WHITESPACE_RE = re.compile(r"[ \t\r]+")
    _LINE_COMMENT_RE = re.compile(r"//[^\n]*")
    _NUMBER_UNIT_RE = re.compile(
        r"(?P<num>\d+(?:\.\d+)?)(?P<extra_dot>\.\d+)?(?P<suffix>[A-Za-z_]+|%)?"
    )
    _IDENT_RE = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")

    _TWO_CHAR_OPS: dict[str, TokenType] = {
        "<=": TokenType.LE,
        ">=": TokenType.GE,
        "==": TokenType.EQ,
        "!=": TokenType.NE,
    }

    _ONE_CHAR_TOKENS: dict[str, TokenType] = {
        "=": TokenType.ASSIGN,
        "+": TokenType.PLUS,
        "-": TokenType.MINUS,
        "*": TokenType.STAR,
        "/": TokenType.SLASH,
        "<": TokenType.LT,
        ">": TokenType.GT,
        "(": TokenType.LPAREN,
        ")": TokenType.RPAREN,
        "{": TokenType.LBRACE,
        "}": TokenType.RBRACE,
        "[": TokenType.LBRACKET,
        "]": TokenType.RBRACKET,
        ",": TokenType.COMMA,
        ":": TokenType.COLON,
    }

    def __init__(self, source: str) -> None:
        self.source = source
        self.length = len(source)
        self.pos = 0
        self.line = 1
        self.col = 1

    def tokenize(self) -> list[Token]:
        """A teljes forráskód tokenizálása Token listává."""
        tokens: list[Token] = []

        while self.pos < self.length:
            ch = self.source[self.pos]

            if ch == "\n":
                self.pos += 1
                self.line += 1
                self.col = 1
                continue

            ws_match = self._WHITESPACE_RE.match(self.source, self.pos)
            if ws_match:
                step = ws_match.end() - self.pos
                self.pos = ws_match.end()
                self.col += step
                continue

            if self.source.startswith("//", self.pos):
                comment_match = self._LINE_COMMENT_RE.match(self.source, self.pos)
                if comment_match:
                    step = comment_match.end() - self.pos
                    self.pos = comment_match.end()
                    self.col += step
                continue

            if self.source.startswith("/*", self.pos):
                self._skip_block_comment()
                continue

            if ch == '"':
                tokens.append(self._read_string())
                continue

            if ch.isdigit():
                tokens.append(self._read_number_or_unit())
                continue

            ident_match = self._IDENT_RE.match(self.source, self.pos)
            if ident_match:
                lexeme = ident_match.group(0)
                token_type = KEYWORDS.get(lexeme, TokenType.IDENT)
                tok = Token(
                    type=token_type,
                    lexeme=lexeme,
                    value=lexeme if token_type == TokenType.IDENT else None,
                    line=self.line,
                    col=self.col,
                )
                self.pos = ident_match.end()
                self.col += len(lexeme)
                tokens.append(tok)
                continue

            two_char = self.source[self.pos : self.pos + 2]
            if two_char in self._TWO_CHAR_OPS:
                tokens.append(
                    Token(
                        type=self._TWO_CHAR_OPS[two_char],
                        lexeme=two_char,
                        line=self.line,
                        col=self.col,
                    )
                )
                self.pos += 2
                self.col += 2
                continue

            if ch in self._ONE_CHAR_TOKENS:
                tokens.append(
                    Token(
                        type=self._ONE_CHAR_TOKENS[ch],
                        lexeme=ch,
                        line=self.line,
                        col=self.col,
                    )
                )
                self.pos += 1
                self.col += 1
                continue

            raise LexicalError(
                message=f"Ismeretlen vagy érvénytelen karakter: {ch!r}",
                line=self.line,
                col=self.col,
                length=1,
                hint="Távolítsd el a nem támogatott karaktert a forráskódból.",
            )

        tokens.append(Token(type=TokenType.EOF, lexeme="", line=self.line, col=self.col))
        return tokens

    def _skip_block_comment(self) -> None:
        """Többsoros /* ... */ blokkkomment átugrása vagy hiba dobása lezáratlanság esetén."""
        start_line = self.line
        start_col = self.col
        self.pos += 2
        self.col += 2

        while self.pos < self.length:
            if self.source.startswith("*/", self.pos):
                self.pos += 2
                self.col += 2
                return
            if self.source[self.pos] == "\n":
                self.pos += 1
                self.line += 1
                self.col = 1
            else:
                self.pos += 1
                self.col += 1

        raise LexicalError(
            message="Lezáratlan többsoros blokkkomment ('/*').",
            line=start_line,
            col=start_col,
            length=2,
            hint="Zárd le a blokkkommentet '*/' karakterekkel.",
        )

    def _read_string(self) -> Token:
        """Karakterlánc literál beolvasása escape szekvenciákkal."""
        start_pos = self.pos
        start_line = self.line
        start_col = self.col
        self.pos += 1
        self.col += 1

        chars: list[str] = []
        escapes = {"n": "\n", "t": "\t", "r": "\r", '"': '"', "\\": "\\"}

        while self.pos < self.length:
            ch = self.source[self.pos]
            if ch == '"':
                self.pos += 1
                self.col += 1
                lexeme = self.source[start_pos : self.pos]
                return Token(
                    type=TokenType.STRING,
                    lexeme=lexeme,
                    value="".join(chars),
                    line=start_line,
                    col=start_col,
                )
            if ch == "\n":
                raise LexicalError(
                    message="Lezáratlan karakterlánc literál a sor végén.",
                    line=start_line,
                    col=start_col,
                    length=max(1, self.pos - start_pos),
                    hint="Zárd le a karakterláncot idézőjellel (\").",
                )
            if ch == "\\":
                self.pos += 1
                self.col += 1
                if self.pos >= self.length or self.source[self.pos] == "\n":
                    raise LexicalError(
                        message="Lezáratlan escape szekvencia a karakterláncban.",
                        line=start_line,
                        col=start_col,
                        length=max(1, self.pos - start_pos),
                        hint="Zárd le a karakterláncot idézőjellel (\").",
                    )
                esc = self.source[self.pos]
                chars.append(escapes.get(esc, esc))
                self.pos += 1
                self.col += 1
                continue

            chars.append(ch)
            self.pos += 1
            self.col += 1

        raise LexicalError(
            message="Lezáratlan karakterlánc literál a fájl végén.",
            line=start_line,
            col=start_col,
            length=max(1, self.pos - start_pos),
            hint="Zárd le a karakterláncot idézőjellel (\").",
        )

    def _read_number_or_unit(self) -> Token:
        """Egész/tizedes szám vagy mértékegységes literál beolvasása."""
        match = self._NUMBER_UNIT_RE.match(self.source, self.pos)
        assert match is not None

        start_line = self.line
        start_col = self.col
        num_str = match.group("num")
        extra_dot = match.group("extra_dot")
        suffix: Optional[str] = match.group("suffix")

        if extra_dot is not None:
            bad_lexeme = match.group(0)
            raise LexicalError(
                message=f"Érvénytelen számformátum (többszörös tizedespont): {bad_lexeme!r}",
                line=start_line,
                col=start_col,
                length=len(bad_lexeme),
                hint="Egy számban legfeljebb egy tizedespont szerepelhet (pl. 12.5).",
            )

        # Ellenőrizzük, hogy nincs-e közvetlenül utána még egy pont (pl. 10.)
        num_end = match.end("num")
        if suffix is None and num_end < self.length and self.source[num_end] == ".":
            raise LexicalError(
                message=f"Hiányos tizedes tört a pont után: {num_str + '.'!r}",
                line=start_line,
                col=start_col,
                length=len(num_str) + 1,
                hint="Adj meg számjegyeket a tizedespont után (pl. 10.0) vagy hagyd el a pontot.",
            )

        numeric_value: int | float = (
            float(num_str) if "." in num_str else int(num_str)
        )

        if suffix is not None:
            if suffix not in SUPPORTED_UNITS:
                full_bad = match.group(0)
                raise LexicalError(
                    message=f"Ismeretlen mértékegység: {suffix!r}",
                    line=start_line,
                    col=start_col + len(num_str),
                    length=len(suffix),
                    hint=f"Használj támogatott mértékegységet: {', '.join(SUPPORTED_UNITS)} (pl. {num_str}m).",
                )
            lexeme = match.group(0)
            self.pos = match.end()
            self.col += len(lexeme)
            return Token(
                type=TokenType.UNIT_LITERAL,
                lexeme=lexeme,
                value=numeric_value,
                unit=suffix,
                line=start_line,
                col=start_col,
            )

        self.pos = num_end
        self.col += len(num_str)
        return Token(
            type=TokenType.NUMBER,
            lexeme=num_str,
            value=numeric_value,
            line=start_line,
            col=start_col,
        )
