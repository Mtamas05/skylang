from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum, auto
from typing import Optional

from skylang.ast_nodes import (
    AssignStmt,
    ASTNode,
    BinaryExpr,
    Condition,
    ConstDecl,
    Expr,
    FuncCallStmt,
    FuncDecl,
    GeofenceStmt,
    HomeStmt,
    HoverCmd,
    Identifier,
    IfStmt,
    LandCmd,
    Literal,
    MoveCmd,
    PhotoCmd,
    Program,
    RepeatStmt,
    RthCmd,
    Stmt,
    TakeoffCmd,
    TurnCmd,
    UnaryExpr,
    VarDecl,
    WaypointsCmd,
)
from skylang.diagnostics import DiagnosticEngine, SemanticError


class Dimension(Enum):
    """A SkyLang fizikai dimenzió- és típusrendszere."""

    DIST = auto()
    ANGLE = auto()
    TIME = auto()
    PCT = auto()
    SPEED = auto()
    SCALAR = auto()
    STRING = auto()
    BOOL = auto()
    VOID = auto()


UNIT_TO_DIMENSION: dict[str, Dimension] = {
    "m": Dimension.DIST,
    "deg": Dimension.ANGLE,
    "s": Dimension.TIME,
    "%": Dimension.PCT,
    "mps": Dimension.SPEED,
}

_NUMERIC_DIMENSIONS: frozenset[Dimension] = frozenset(
    {
        Dimension.DIST,
        Dimension.ANGLE,
        Dimension.TIME,
        Dimension.PCT,
        Dimension.SPEED,
        Dimension.SCALAR,
    }
)


def _dim_name(dim: Dimension) -> str:
    labels = {
        Dimension.DIST: "DIST (m)",
        Dimension.ANGLE: "ANGLE (deg)",
        Dimension.TIME: "TIME (s)",
        Dimension.PCT: "PCT (%)",
        Dimension.SPEED: "SPEED (mps)",
        Dimension.SCALAR: "SCALAR",
        Dimension.STRING: "STRING",
        Dimension.BOOL: "BOOL",
        Dimension.VOID: "VOID",
    }
    return labels[dim]


@dataclass
class Symbol:
    """Szimbólumtábla-bejegyzés változóhoz, konstanshoz vagy függvényhez."""

    name: str
    dimension: Optional[Dimension]
    is_const: bool = False
    read_only: bool = False
    is_func: bool = False
    is_param: bool = False
    params: list[str] = field(default_factory=list)
    requires_airborne: bool = False
    const_value: Optional[float] = None
    line: int = 0
    col: int = 0


class Scope:
    """Beágyazott hatóköröket kezelő szimbólumtábla."""

    def __init__(self, parent: Optional[Scope] = None) -> None:
        self.parent = parent
        self.symbols: dict[str, Symbol] = {}

    def define(self, symbol: Symbol) -> None:
        self.symbols[symbol.name] = symbol

    def lookup(self, name: str) -> Optional[Symbol]:
        if name in self.symbols:
            return self.symbols[name]
        if self.parent is not None:
            return self.parent.lookup(name)
        return None

    def lookup_local(self, name: str) -> Optional[Symbol]:
        return self.symbols.get(name)


class SemanticAnalyzer:
    """Szemantikai elemző dimenzió-típusrendszerrel és statikus repülési állapotgéppel."""

    def __init__(self, diagnostics: Optional[DiagnosticEngine] = None) -> None:
        self.diagnostics = diagnostics
        self.errors: list[SemanticError] = []
        self.global_scope = Scope()
        self.current_scope = self.global_scope
        self.flight_state: str = "grounded"
        self.max_alt: Optional[float] = None
        self._in_func_body: bool = False
        self._func_requires_airborne: bool = False

        # Beépített, csak olvasható telemetria-változók
        for name, dim in (
            ("battery", Dimension.PCT),
            ("altitude", Dimension.DIST),
            ("heading", Dimension.ANGLE),
        ):
            self.global_scope.define(
                Symbol(name=name, dimension=dim, read_only=True)
            )

    def _report(
        self,
        node: ASTNode,
        message: str,
        hint: Optional[str] = None,
        length: int = 1,
    ) -> None:
        err = SemanticError(
            message=message,
            line=node.line,
            col=node.col,
            length=length,
            hint=hint,
        )
        self.errors.append(err)
        if self.diagnostics is not None:
            self.diagnostics.report(err)

    def analyze(self, program: Program) -> list[SemanticError]:
        """A teljes AST szemantikai és dimenzió-ellenőrzése."""
        for stmt in program.statements:
            self._analyze_stmt(stmt)
        return self.errors

    def _analyze_stmt(self, stmt: Stmt) -> None:
        if isinstance(stmt, ConstDecl):
            self._analyze_const_decl(stmt)
        elif isinstance(stmt, VarDecl):
            self._analyze_var_decl(stmt)
        elif isinstance(stmt, AssignStmt):
            self._analyze_assign_stmt(stmt)
        elif isinstance(stmt, GeofenceStmt):
            self._analyze_geofence_stmt(stmt)
        elif isinstance(stmt, HomeStmt):
            self._analyze_home_stmt(stmt)
        elif isinstance(stmt, FuncDecl):
            self._analyze_func_decl(stmt)
        elif isinstance(stmt, FuncCallStmt):
            self._analyze_func_call_stmt(stmt)
        elif isinstance(stmt, IfStmt):
            self._analyze_if_stmt(stmt)
        elif isinstance(stmt, RepeatStmt):
            self._analyze_repeat_stmt(stmt)
        elif isinstance(stmt, TakeoffCmd):
            self._analyze_takeoff(stmt)
        elif isinstance(stmt, LandCmd):
            self._require_airborne(stmt, "land")
            if not self._in_func_body:
                self.flight_state = "grounded"
        elif isinstance(stmt, RthCmd):
            self._require_airborne(stmt, "rth")
        elif isinstance(stmt, MoveCmd):
            self._require_airborne(stmt, stmt.direction)
            self._expect_dim(
                stmt.distance,
                Dimension.DIST,
                f"A '{stmt.direction}' mozgásparancs távolságának DIST (m) dimenziójúnak kell lennie.",
            )
            if stmt.speed is not None:
                self._expect_dim(
                    stmt.speed,
                    Dimension.SPEED,
                    "A 'speed' paraméternek SPEED (mps) dimenziójúnak kell lennie.",
                )
        elif isinstance(stmt, TurnCmd):
            self._require_airborne(stmt, "turn")
            self._expect_dim(
                stmt.angle,
                Dimension.ANGLE,
                "A 'turn' parancs szögének ANGLE (deg) dimenziójúnak kell lennie.",
            )
        elif isinstance(stmt, HoverCmd):
            self._require_airborne(stmt, "hover")
            self._expect_dim(
                stmt.duration,
                Dimension.TIME,
                "A 'hover' parancs időtartamának TIME (s) dimenziójúnak kell lennie.",
            )
        elif isinstance(stmt, PhotoCmd):
            self._require_airborne(stmt, "photo")
        elif isinstance(stmt, WaypointsCmd):
            self._require_airborne(stmt, "waypoints")
            for pt in stmt.points:
                self._expect_dim(
                    pt.x,
                    Dimension.DIST,
                    "A waypoint X koordinátájának DIST (m) dimenziójúnak kell lennie.",
                )
                self._expect_dim(
                    pt.y,
                    Dimension.DIST,
                    "A waypoint Y koordinátájának DIST (m) dimenziójúnak kell lennie.",
                )

    def _require_airborne(self, node: ASTNode, cmd_name: str) -> None:
        if self._in_func_body:
            self._func_requires_airborne = True
            return
        if self.flight_state != "airborne":
            self._report(
                node,
                f"A(z) '{cmd_name}' parancs nem hajtható végre felszállás ('takeoff') előtt.",
                hint="Adj meg egy 'takeoff <magasság>' parancsot a repülési műveletek előtt.",
                length=len(cmd_name),
            )

    def _analyze_const_decl(self, stmt: ConstDecl) -> None:
        dim = self._eval_expr(stmt.value)
        existing = self.current_scope.lookup_local(stmt.name)
        if existing is not None:
            self._report(
                stmt,
                f"A(z) '{stmt.name}' azonosító már létezik ebben a hatókörben.",
                hint="Válassz egy másik konstansnevet.",
                length=len(stmt.name),
            )
            return
        const_val = self._try_eval_numeric(stmt.value)
        self.current_scope.define(
            Symbol(
                name=stmt.name,
                dimension=dim,
                is_const=True,
                const_value=const_val,
                line=stmt.line,
                col=stmt.col,
            )
        )

    def _analyze_var_decl(self, stmt: VarDecl) -> None:
        dim = self._eval_expr(stmt.value)
        existing = self.current_scope.lookup_local(stmt.name)
        if existing is not None:
            self._report(
                stmt,
                f"A(z) '{stmt.name}' változó már deklarálva lett ebben a hatókörben.",
                hint="Használj értékadást ('=') újradeklarálás ('let') helyett, vagy válassz másik nevet.",
                length=len(stmt.name),
            )
            return
        self.current_scope.define(
            Symbol(
                name=stmt.name,
                dimension=dim,
                is_const=False,
                line=stmt.line,
                col=stmt.col,
            )
        )

    def _analyze_assign_stmt(self, stmt: AssignStmt) -> None:
        sym = self.current_scope.lookup(stmt.name)
        rhs_dim = self._eval_expr(stmt.value)
        if sym is None:
            self._report(
                stmt,
                f"Deklarálatlan változó módosítása: '{stmt.name}'.",
                hint=f"Deklaráld először a változót: 'let {stmt.name} = ...'.",
                length=len(stmt.name),
            )
            return
        if sym.read_only:
            self._report(
                stmt,
                f"A csak olvasható telemetria-változó ('{stmt.name}') nem módosítható.",
                hint="A telemetria-változók (battery, altitude, heading) csak olvashatók.",
                length=len(stmt.name),
            )
            return
        if sym.is_const:
            self._report(
                stmt,
                f"A(z) '{stmt.name}' konstans értéke nem írható felül.",
                hint="Ha módosítani szeretnéd az értéket, használj 'let' változót 'const' helyett.",
                length=len(stmt.name),
            )
            return
        if sym.is_func:
            self._report(
                stmt,
                f"A(z) '{stmt.name}' függvénynek nem adható érték.",
                length=len(stmt.name),
            )
            return
        if sym.dimension is not None and rhs_dim is not None and sym.dimension != rhs_dim:
            self._report(
                stmt.value,
                f"Típus/dimenzió eltérés a(z) '{stmt.name}' értékadásakor: "
                f"várt {_dim_name(sym.dimension)}, kapott {_dim_name(rhs_dim)}.",
                hint="Használj azonos mértékegységű/dimenziójú kifejezést.",
            )

    def _analyze_geofence_stmt(self, stmt: GeofenceStmt) -> None:
        self._expect_dim(
            stmt.width,
            Dimension.DIST,
            "A geofence 'width' paraméterének DIST (m) dimenziójúnak kell lennie.",
        )
        self._expect_dim(
            stmt.height,
            Dimension.DIST,
            "A geofence 'height' paraméterének DIST (m) dimenziójúnak kell lennie.",
        )
        max_alt_dim = self._expect_dim(
            stmt.max_alt,
            Dimension.DIST,
            "A geofence 'max_alt' paraméterének DIST (m) dimenziójúnak kell lennie.",
        )
        if max_alt_dim == Dimension.DIST:
            val = self._try_eval_numeric(stmt.max_alt)
            if val is not None:
                self.max_alt = val

    def _analyze_home_stmt(self, stmt: HomeStmt) -> None:
        self._expect_dim(
            stmt.lat,
            Dimension.SCALAR,
            "A home 'lat' koordinátájának SCALAR dimenziójúnak kell lennie.",
        )
        self._expect_dim(
            stmt.lon,
            Dimension.SCALAR,
            "A home 'lon' koordinátájának SCALAR dimenziójúnak kell lennie.",
        )
        self._expect_dim(
            stmt.alt,
            Dimension.DIST,
            "A home 'alt' magasságának DIST (m) dimenziójúnak kell lennie.",
        )

    def _analyze_func_decl(self, stmt: FuncDecl) -> None:
        if self.current_scope.lookup_local(stmt.name) is not None:
            self._report(
                stmt,
                f"A(z) '{stmt.name}' függvény vagy azonosító már létezik ebben a hatókörben.",
                length=len(stmt.name),
            )
            return

        func_sym = Symbol(
            name=stmt.name,
            dimension=Dimension.VOID,
            is_func=True,
            params=list(stmt.params),
            line=stmt.line,
            col=stmt.col,
        )
        self.current_scope.define(func_sym)

        prev_scope = self.current_scope
        prev_in_func = self._in_func_body
        prev_req_air = self._func_requires_airborne

        self.current_scope = Scope(parent=prev_scope)
        self._in_func_body = True
        self._func_requires_airborne = False

        seen_params: set[str] = set()
        for param_name in stmt.params:
            if param_name in seen_params:
                self._report(
                    stmt,
                    f"Ismétlődő paraméternév a(z) '{stmt.name}' függvényben: '{param_name}'.",
                    length=len(stmt.name),
                )
            else:
                seen_params.add(param_name)
                self.current_scope.define(
                    Symbol(
                        name=param_name,
                        dimension=None,
                        is_param=True,
                        line=stmt.line,
                        col=stmt.col,
                    )
                )

        for body_stmt in stmt.body:
            self._analyze_stmt(body_stmt)

        func_sym.requires_airborne = self._func_requires_airborne
        self.current_scope = prev_scope
        self._in_func_body = prev_in_func
        self._func_requires_airborne = prev_req_air

    def _analyze_func_call_stmt(self, stmt: FuncCallStmt) -> None:
        sym = self.current_scope.lookup(stmt.name)
        for arg in stmt.args:
            self._eval_expr(arg)

        if sym is None:
            self._report(
                stmt,
                f"Deklarálatlan függvény hívása: '{stmt.name}'.",
                hint=f"Definiáld a függvényt hívás előtt: 'func {stmt.name}(...) {{ ... }}'.",
                length=len(stmt.name),
            )
            return
        if not sym.is_func:
            self._report(
                stmt,
                f"A(z) '{stmt.name}' nem függvény, így nem hívható meg.",
                length=len(stmt.name),
            )
            return
        if len(stmt.args) != len(sym.params):
            self._report(
                stmt,
                f"Hibás argumentumszám a(z) '{stmt.name}' függvényhívásban: "
                f"várt {len(sym.params)}, kapott {len(stmt.args)}.",
                hint=f"A függvény paraméterei: ({', '.join(sym.params)}).",
                length=len(stmt.name),
            )
        if sym.requires_airborne and not self._in_func_body and self.flight_state != "airborne":
            self._report(
                stmt,
                f"A(z) '{stmt.name}' függvény repülési parancsokat tartalmaz, ezért nem hívható 'takeoff' előtt.",
                hint="Hívd meg a függvényt a 'takeoff' parancs után.",
                length=len(stmt.name),
            )

    def _analyze_if_stmt(self, stmt: IfStmt) -> None:
        self._analyze_condition(stmt.condition)
        pre_state = self.flight_state

        prev_scope = self.current_scope
        self.current_scope = Scope(parent=prev_scope)
        for s in stmt.then_body:
            self._analyze_stmt(s)
        then_state = self.flight_state
        self.current_scope = prev_scope

        else_state = pre_state
        if stmt.else_body is not None:
            self.flight_state = pre_state
            self.current_scope = Scope(parent=prev_scope)
            for s in stmt.else_body:
                self._analyze_stmt(s)
            else_state = self.flight_state
            self.current_scope = prev_scope

        if not self._in_func_body:
            if then_state == "grounded" and else_state == "grounded":
                self.flight_state = "grounded"
            elif then_state == "airborne" or else_state == "airborne":
                self.flight_state = "airborne"

    def _analyze_repeat_stmt(self, stmt: RepeatStmt) -> None:
        self._expect_dim(
            stmt.count,
            Dimension.SCALAR,
            "A 'repeat' ciklus számlálójának SCALAR dimenziójúnak kell lennie.",
        )
        prev_scope = self.current_scope
        self.current_scope = Scope(parent=prev_scope)
        for s in stmt.body:
            self._analyze_stmt(s)
        self.current_scope = prev_scope

    def _analyze_takeoff(self, stmt: TakeoffCmd) -> None:
        alt_dim = self._expect_dim(
            stmt.altitude,
            Dimension.DIST,
            "A 'takeoff' magasságának DIST (m) dimenziójúnak kell lennie.",
        )
        if not self._in_func_body:
            if self.flight_state == "airborne":
                self._report(
                    stmt,
                    "Dupla 'takeoff' parancs: a drón már a levegőben van.",
                    hint="Távolítsd el a felesleges 'takeoff' parancsot, vagy szállj le előtte ('land').",
                    length=len("takeoff"),
                )
            if alt_dim == Dimension.DIST and self.max_alt is not None:
                alt_val = self._try_eval_numeric(stmt.altitude)
                if alt_val is not None and alt_val > self.max_alt:
                    self._report(
                        stmt.altitude,
                        f"A felszállási magasság ({alt_val:g}m) meghaladja a geofence max_alt ({self.max_alt:g}m) határát.",
                        hint=f"Csökkentsd a felszállási magasságot legfeljebb {self.max_alt:g}m értékre.",
                    )
            self.flight_state = "airborne"

    def _analyze_condition(self, cond: Condition) -> Dimension:
        left_dim = self._eval_expr(cond.left)
        right_dim = self._eval_expr(cond.right)
        if left_dim is not None and right_dim is not None:
            if left_dim != right_dim:
                self._report(
                    cond,
                    f"Inkompatibilis dimenziók az összehasonlításban ('{cond.op}'): "
                    f"{_dim_name(left_dim)} és {_dim_name(right_dim)}.",
                    hint="Csak azonos dimenziójú értékek hasonlíthatók össze.",
                )
        return Dimension.BOOL

    def _expect_dim(
        self, expr: Expr, expected: Dimension, message: str
    ) -> Optional[Dimension]:
        actual = self._eval_expr(expr)
        if actual is not None and actual != expected:
            self._report(
                expr,
                f"{message} (Kapott: {_dim_name(actual)})",
                hint=f"Adj meg {_dim_name(expected)} típusú kifejezést.",
            )
            return None
        return actual

    def _eval_expr(self, expr: Expr) -> Optional[Dimension]:
        if isinstance(expr, Literal):
            if expr.unit is not None:
                return UNIT_TO_DIMENSION.get(expr.unit)
            if isinstance(expr.value, str):
                return Dimension.STRING
            return Dimension.SCALAR

        if isinstance(expr, Identifier):
            sym = self.current_scope.lookup(expr.name)
            if sym is None:
                self._report(
                    expr,
                    f"Deklarálatlan azonosító: '{expr.name}'.",
                    hint=f"Deklaráld a(z) '{expr.name}' változót vagy konstanst használat előtt.",
                    length=len(expr.name),
                )
                return None
            if sym.is_func:
                self._report(
                    expr,
                    f"A(z) '{expr.name}' függvény nem használható kifejezésként.",
                    length=len(expr.name),
                )
                return None
            return sym.dimension

        if isinstance(expr, UnaryExpr):
            inner_dim = self._eval_expr(expr.operand)
            if inner_dim is None:
                return None
            if inner_dim not in _NUMERIC_DIMENSIONS:
                self._report(
                    expr,
                    f"Az unáris '{expr.op}' operátor nem alkalmazható {_dim_name(inner_dim)} típusra.",
                )
                return None
            return inner_dim

        if isinstance(expr, BinaryExpr):
            left_dim = self._eval_expr(expr.left)
            right_dim = self._eval_expr(expr.right)
            if left_dim is None or right_dim is None:
                return None

            op = expr.op
            if op in ("+", "-"):
                if left_dim in _NUMERIC_DIMENSIONS and left_dim == right_dim:
                    return left_dim
                self._report(
                    expr,
                    f"Inkompatibilis dimenziók a '{op}' műveletben: "
                    f"{_dim_name(left_dim)} {op} {_dim_name(right_dim)}.",
                    hint="Összeadás és kivonás csak azonos dimenziók között végezhető.",
                )
                return None

            if op == "*":
                if left_dim == Dimension.SCALAR and right_dim in _NUMERIC_DIMENSIONS:
                    return right_dim
                if right_dim == Dimension.SCALAR and left_dim in _NUMERIC_DIMENSIONS:
                    return left_dim
                self._report(
                    expr,
                    f"Érvénytelen szorzás dimenziók között: "
                    f"{_dim_name(left_dim)} * {_dim_name(right_dim)}.",
                    hint="Mértékegységes érték csak dimenziómentes számmal (SCALAR) szorozható.",
                )
                return None

            if op == "/":
                right_val = self._try_eval_numeric(expr.right)
                if right_val is not None and right_val == 0:
                    self._report(
                        expr.right,
                        "Nullával való osztás nem megengedett.",
                        hint="Használj nullától különböző osztót.",
                    )
                    return None
                if right_dim == Dimension.SCALAR and left_dim in _NUMERIC_DIMENSIONS:
                    return left_dim
                if left_dim == Dimension.DIST and right_dim == Dimension.TIME:
                    return Dimension.SPEED
                self._report(
                    expr,
                    f"Érvénytelen osztás dimenziók között: "
                    f"{_dim_name(left_dim)} / {_dim_name(right_dim)}.",
                    hint="Használj SCALAR osztót, vagy DIST / TIME műveletet SPEED előállításához.",
                )
                return None

        return None

    def _try_eval_numeric(self, expr: Expr) -> Optional[float]:
        """Egyszerű konstans numerikus érték kiértékelése statikus ellenőrzéshez."""
        if isinstance(expr, Literal) and isinstance(expr.value, (int, float)):
            return float(expr.value)
        if isinstance(expr, Identifier):
            sym = self.current_scope.lookup(expr.name)
            if sym is not None and sym.is_const:
                return sym.const_value
            return None
        if isinstance(expr, UnaryExpr) and expr.op == "-":
            val = self._try_eval_numeric(expr.operand)
            return -val if val is not None else None
        if isinstance(expr, BinaryExpr):
            left = self._try_eval_numeric(expr.left)
            right = self._try_eval_numeric(expr.right)
            if left is None or right is None:
                return None
            if expr.op == "+":
                return left + right
            if expr.op == "-":
                return left - right
            if expr.op == "*":
                return left * right
            if expr.op == "/" and right != 0:
                return left / right
        return None
