from __future__ import annotations

from dataclasses import dataclass
from enum import Enum, auto
from typing import Optional, Union


class TokenType(Enum):
    """A SkyLang nyelv összes lexikális token-típusa."""

    # Kulcsszavak
    CONST = auto()
    LET = auto()
    GEOFENCE = auto()
    WIDTH = auto()
    HEIGHT = auto()
    MAX_ALT = auto()
    HOME = auto()
    LAT = auto()
    LON = auto()
    ALT = auto()
    FUNC = auto()
    IF = auto()
    ELSE = auto()
    REPEAT = auto()
    TAKEOFF = auto()
    LAND = auto()
    RTH = auto()
    FORWARD = auto()
    BACK = auto()
    UP = auto()
    DOWN = auto()
    SPEED = auto()
    TURN = auto()
    HOVER = auto()
    PHOTO = auto()
    WAYPOINTS = auto()

    # Operátorok
    ASSIGN = auto()
    PLUS = auto()
    MINUS = auto()
    STAR = auto()
    SLASH = auto()
    LT = auto()
    GT = auto()
    LE = auto()
    GE = auto()
    EQ = auto()
    NE = auto()

    # Elválasztók
    LPAREN = auto()
    RPAREN = auto()
    LBRACE = auto()
    RBRACE = auto()
    LBRACKET = auto()
    RBRACKET = auto()
    COMMA = auto()
    COLON = auto()

    # Literálok, azonosítók, fájlvége
    NUMBER = auto()
    UNIT_LITERAL = auto()
    STRING = auto()
    IDENT = auto()
    EOF = auto()


KEYWORDS: dict[str, TokenType] = {
    "const": TokenType.CONST,
    "let": TokenType.LET,
    "geofence": TokenType.GEOFENCE,
    "width": TokenType.WIDTH,
    "height": TokenType.HEIGHT,
    "max_alt": TokenType.MAX_ALT,
    "home": TokenType.HOME,
    "lat": TokenType.LAT,
    "lon": TokenType.LON,
    "alt": TokenType.ALT,
    "func": TokenType.FUNC,
    "if": TokenType.IF,
    "else": TokenType.ELSE,
    "repeat": TokenType.REPEAT,
    "takeoff": TokenType.TAKEOFF,
    "land": TokenType.LAND,
    "rth": TokenType.RTH,
    "forward": TokenType.FORWARD,
    "back": TokenType.BACK,
    "up": TokenType.UP,
    "down": TokenType.DOWN,
    "speed": TokenType.SPEED,
    "turn": TokenType.TURN,
    "hover": TokenType.HOVER,
    "photo": TokenType.PHOTO,
    "waypoints": TokenType.WAYPOINTS,
}

SUPPORTED_UNITS: tuple[str, ...] = ("mps", "deg", "m", "s", "%")


@dataclass(frozen=True)
class Token:
    """Egyetlen lexikális egység (token) adatai és forráspozíciója."""

    type: TokenType
    lexeme: str
    value: Optional[Union[int, float, str]] = None
    unit: Optional[str] = None
    line: int = 1
    col: int = 1

    def __repr__(self) -> str:
        parts = [f"Token({self.type.name}, {self.lexeme!r}"]
        if self.value is not None:
            parts.append(f", value={self.value!r}")
        if self.unit is not None:
            parts.append(f", unit={self.unit!r}")
        parts.append(f", line={self.line}, col={self.col})")
        return "".join(parts)
