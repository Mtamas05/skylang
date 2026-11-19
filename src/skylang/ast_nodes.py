from __future__ import annotations

from dataclasses import dataclass, field, fields
from typing import Any, Optional, Union


@dataclass
class ASTNode:
    """Minden AST csomópont alaposztálya forráspozícióval."""

    line: int = field(default=0, kw_only=True)
    col: int = field(default=0, kw_only=True)


@dataclass
class Expr(ASTNode):
    """Kifejezés csomópontok alaposztálya."""


@dataclass
class Stmt(ASTNode):
    """Utasítás csomópontok alaposztálya."""


@dataclass
class Program(ASTNode):
    statements: list[Stmt]


@dataclass
class ConstDecl(Stmt):
    name: str
    value: Expr


@dataclass
class VarDecl(Stmt):
    name: str
    value: Expr


@dataclass
class AssignStmt(Stmt):
    name: str
    value: Expr


@dataclass
class GeofenceStmt(Stmt):
    width: Expr
    height: Expr
    max_alt: Expr


@dataclass
class HomeStmt(Stmt):
    lat: Expr
    lon: Expr
    alt: Expr


@dataclass
class FuncDecl(Stmt):
    name: str
    params: list[str]
    body: list[Stmt]


@dataclass
class FuncCallStmt(Stmt):
    name: str
    args: list[Expr]


@dataclass
class IfStmt(Stmt):
    condition: Condition
    then_body: list[Stmt]
    else_body: Optional[list[Stmt]] = None


@dataclass
class RepeatStmt(Stmt):
    count: Expr
    body: list[Stmt]


@dataclass
class TakeoffCmd(Stmt):
    altitude: Expr


@dataclass
class LandCmd(Stmt):
    pass


@dataclass
class RthCmd(Stmt):
    pass


@dataclass
class MoveCmd(Stmt):
    direction: str
    distance: Expr
    speed: Optional[Expr] = None


@dataclass
class TurnCmd(Stmt):
    angle: Expr


@dataclass
class HoverCmd(Stmt):
    duration: Expr


@dataclass
class PhotoCmd(Stmt):
    label: Optional[str] = None


@dataclass
class Point(ASTNode):
    x: Expr
    y: Expr


@dataclass
class WaypointsCmd(Stmt):
    points: list[Point]


@dataclass
class Condition(ASTNode):
    left: Expr
    op: str
    right: Expr


@dataclass
class BinaryExpr(Expr):
    left: Expr
    op: str
    right: Expr


@dataclass
class UnaryExpr(Expr):
    op: str
    operand: Expr


@dataclass
class Literal(Expr):
    value: Union[int, float, str]
    unit: Optional[str] = None


@dataclass
class Identifier(Expr):
    name: str


def _node_label(node: ASTNode) -> str:
    """Rövid, olvasható címke egy AST csomóponthoz."""
    cls_name = type(node).__name__
    scalars: list[str] = []
    for f in fields(node):
        if f.name in ("line", "col"):
            continue
        val = getattr(node, f.name)
        if isinstance(val, ASTNode):
            continue
        if isinstance(val, list) and any(isinstance(item, ASTNode) for item in val):
            continue
        if val is None:
            continue
        if isinstance(val, list):
            scalars.append(f"{f.name}=[{', '.join(str(v) for v in val)}]")
        else:
            scalars.append(f"{f.name}={val!r}")
    pos = f" @{node.line}:{node.col}" if node.line > 0 else ""
    if scalars:
        return f"{cls_name}({', '.join(scalars)}){pos}"
    return f"{cls_name}{pos}"


def _node_children(node: ASTNode) -> list[tuple[str, Any]]:
    """Visszaadja egy csomópont gyerek AST csomópontjait vagy csomópont-listáit."""
    children: list[tuple[str, Any]] = []
    for f in fields(node):
        if f.name in ("line", "col"):
            continue
        val = getattr(node, f.name)
        if isinstance(val, ASTNode):
            children.append((f.name, val))
        elif isinstance(val, list) and any(isinstance(item, ASTNode) for item in val):
            children.append((f.name, val))
    return children


def format_ast(node: ASTNode) -> str:
    """Rekurzív ASCII fa-kirajzoló az AST megjelenítéséhez."""
    lines: list[str] = [_node_label(node)]

    def _walk_children(items: list[tuple[str, Any]], prefix: str) -> None:
        for idx, (label, val) in enumerate(items):
            is_last = idx == len(items) - 1
            connector = "└── " if is_last else "├── "
            next_prefix = prefix + ("    " if is_last else "│   ")

            if isinstance(val, ASTNode):
                lines.append(f"{prefix}{connector}{label}: {_node_label(val)}")
                _walk_children(_node_children(val), next_prefix)
            elif isinstance(val, list):
                lines.append(f"{prefix}{connector}{label} [{len(val)}]")
                for item_idx, item in enumerate(val):
                    item_last = item_idx == len(val) - 1
                    item_conn = "└── " if item_last else "├── "
                    item_next = next_prefix + ("    " if item_last else "│   ")
                    lines.append(f"{next_prefix}{item_conn}{_node_label(item)}")
                    _walk_children(_node_children(item), item_next)

    _walk_children(_node_children(node), "")
    return "\n".join(lines)


def to_dot(node: ASTNode) -> str:
    """Graphviz .dot formátumú gráf generálása az AST-ből."""
    lines: list[str] = [
        "digraph SkyLangAST {",
        '  node [shape=box, style="rounded,filled", fillcolor="#eef6ff", fontname="Consolas"];',
        '  edge [fontname="Consolas", fontsize=10];',
    ]
    counter = 0

    def _escape_dot(text: str) -> str:
        return text.replace("\\", "\\\\").replace('"', '\\"')

    def _visit(curr: ASTNode) -> str:
        nonlocal counter
        node_id = f"n{counter}"
        counter += 1
        label = _escape_dot(_node_label(curr))
        lines.append(f'  {node_id} [label="{label}"];')

        for edge_label, val in _node_children(curr):
            if isinstance(val, ASTNode):
                child_id = _visit(val)
                lines.append(f'  {node_id} -> {child_id} [label="{_escape_dot(edge_label)}"];')
            elif isinstance(val, list):
                for idx, item in enumerate(val):
                    if isinstance(item, ASTNode):
                        child_id = _visit(item)
                        lines.append(
                            f'  {node_id} -> {child_id} [label="{_escape_dot(f"{edge_label}[{idx}]")}"];'
                        )
        return node_id

    _visit(node)
    lines.append("}")
    return "\n".join(lines)
