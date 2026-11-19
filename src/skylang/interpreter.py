from __future__ import annotations

import math
from dataclasses import dataclass, field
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
from skylang.diagnostics import DiagnosticEngine, RuntimeFlightError


@dataclass
class GeofenceConfig:
    """Repülési biztonsági zóna (geofence) határai."""

    width: float = 500.0
    height: float = 500.0
    max_alt: float = 120.0


@dataclass
class HomeConfig:
    """Bázispozíció WGS84 GPS koordinátái."""

    lat: float = 46.5456
    lon: float = 24.5625
    alt: float = 320.0


@dataclass
class DroneState:
    """A drón pillanatnyi fizikai és telemetriai állapota ENU koordináta-rendszerben."""

    x: float = 0.0
    y: float = 0.0
    z: float = 0.0
    yaw: float = 0.0
    battery: float = 100.0
    airborne: bool = False
    elapsed_time: float = 0.0
    total_distance: float = 0.0


@dataclass
class TelemetryPoint:
    """Egyetlen naplózott szimulációs lépés telemetriai adatai."""

    step: int
    action: str
    x: float
    y: float
    z: float
    yaw: float
    battery: float
    time_s: float
    event_type: str
    label: Optional[str] = None
    duration_s: float = 0.0


@dataclass
class SimulationResult:
    """A teljes repülési szimuláció eredménye."""

    state: DroneState
    geofence: GeofenceConfig
    home: HomeConfig
    telemetry: list[TelemetryPoint] = field(default_factory=list)
    photo_count: int = 0


class DroneSimulator:
    """3D kinematikai és energetikai szimulátor (AST-bejárásos interpreter)."""

    _BATT_HORIZ_PER_M = 0.035
    _BATT_ASCENT_PER_M = 0.08
    _BATT_DESCENT_PER_M = 0.02
    _BATT_HOVER_PER_S = 0.15
    _BATT_PHOTO = 0.25

    def __init__(
        self,
        diagnostics: Optional[DiagnosticEngine] = None,
        default_speed: float = 5.0,
        max_steps: int = 5000,
    ) -> None:
        self.diagnostics = diagnostics
        self.default_speed = default_speed
        self.max_steps = max_steps

        self.state = DroneState()
        self.geofence = GeofenceConfig()
        self.home = HomeConfig()
        self.telemetry: list[TelemetryPoint] = []
        self.photo_count: int = 0

        self._scopes: list[dict[str, float]] = [{}]
        self._functions: dict[str, FuncDecl] = {}
        self._exec_steps: int = 0
        self._log_step: int = 0
        self._sync_telemetry_vars()

    def _sync_telemetry_vars(self) -> None:
        """A dinamikus telemetria-változók frissítése a globális környezetben."""
        global_env = self._scopes[0]
        global_env["battery"] = self.state.battery
        global_env["altitude"] = self.state.z
        global_env["heading"] = self.state.yaw

    def _record_point(
        self,
        action: str,
        event_type: str,
        label: Optional[str] = None,
        duration_s: float = 0.0,
    ) -> None:
        self._log_step += 1
        self.telemetry.append(
            TelemetryPoint(
                step=self._log_step,
                action=action,
                x=self.state.x,
                y=self.state.y,
                z=self.state.z,
                yaw=self.state.yaw,
                battery=self.state.battery,
                time_s=self.state.elapsed_time,
                event_type=event_type,
                label=label,
                duration_s=duration_s,
            )
        )
        self._sync_telemetry_vars()

    def _raise_flight_error(
        self,
        node: ASTNode,
        message: str,
        hint: Optional[str] = None,
    ) -> None:
        err = RuntimeFlightError(
            message=message,
            line=node.line,
            col=node.col,
            length=1,
            hint=hint,
        )
        if self.diagnostics is not None:
            self.diagnostics.report(err)
        raise err

    def _check_safety(self, node: ASTNode) -> None:
        half_w = self.geofence.width / 2.0
        half_h = self.geofence.height / 2.0

        if abs(self.state.x) > half_w or abs(self.state.y) > half_h:
            self._raise_flight_error(
                node,
                f"Geofence vízszintes határ átlépve: "
                f"({self.state.x:.1f}m, {self.state.y:.1f}m), "
                f"engedélyezett: X in [-{half_w:g}, {half_w:g}]m, "
                f"Y in [-{half_h:g}, {half_h:g}]m.",
                hint="Csökkentsd a repülési távolságot vagy növeld a geofence méretét.",
            )

        if self.state.z > self.geofence.max_alt:
            self._raise_flight_error(
                node,
                f"Maximális magasság (max_alt={self.geofence.max_alt:g}m) túllépve: "
                f"{self.state.z:.1f}m.",
                hint="Csökkentsd az emelkedési magasságot vagy növeld a max_alt értéket.",
            )

        if self.state.z < 0.0:
            self._raise_flight_error(
                node,
                f"Negatív repülési magasság ({self.state.z:.1f}m): talajba ütközés veszélye.",
                hint="Ellenőrizd a 'down' parancsok távolságát.",
            )

        if self.state.battery < 5.0:
            self._raise_flight_error(
                node,
                f"Kritikus akkumulátorszint ({self.state.battery:.2f}% < 5.0%). "
                "Kényszerleszállás szükséges.",
                hint="Rövidítsd le a küldetést vagy tervezz be korábbi 'rth' visszatérést.",
            )

    def run(self, program: Program) -> SimulationResult:
        """A teljes program végrehajtása és a szimulációs eredmény visszaadása."""
        self._record_point("Kezdőállapot (Home)", "init")
        for stmt in program.statements:
            self._exec_stmt(stmt)
        return SimulationResult(
            state=self.state,
            geofence=self.geofence,
            home=self.home,
            telemetry=self.telemetry,
            photo_count=self.photo_count,
        )

    def _lookup_var(self, name: str) -> float:
        for scope in reversed(self._scopes):
            if name in scope:
                return scope[name]
        return 0.0

    def _set_var(self, name: str, value: float) -> None:
        for scope in reversed(self._scopes):
            if name in scope:
                scope[name] = value
                return
        self._scopes[-1][name] = value

    def _exec_stmt(self, stmt: Stmt) -> None:
        self._exec_steps += 1
        if self._exec_steps > self.max_steps:
            self._raise_flight_error(
                stmt,
                f"Túllépett maximális végrehajtási lépésszám ({self.max_steps}).",
                hint="Ellenőrizd a ciklusok ('repeat') iterációszámát.",
            )

        if isinstance(stmt, ConstDecl):
            self._scopes[-1][stmt.name] = self._eval_expr(stmt.value)
        elif isinstance(stmt, VarDecl):
            self._scopes[-1][stmt.name] = self._eval_expr(stmt.value)
        elif isinstance(stmt, AssignStmt):
            self._set_var(stmt.name, self._eval_expr(stmt.value))
        elif isinstance(stmt, GeofenceStmt):
            self.geofence = GeofenceConfig(
                width=self._eval_expr(stmt.width),
                height=self._eval_expr(stmt.height),
                max_alt=self._eval_expr(stmt.max_alt),
            )
        elif isinstance(stmt, HomeStmt):
            self.home = HomeConfig(
                lat=self._eval_expr(stmt.lat),
                lon=self._eval_expr(stmt.lon),
                alt=self._eval_expr(stmt.alt),
            )
        elif isinstance(stmt, FuncDecl):
            self._functions[stmt.name] = stmt
        elif isinstance(stmt, FuncCallStmt):
            self._exec_func_call(stmt)
        elif isinstance(stmt, IfStmt):
            if self._eval_condition(stmt.condition):
                self._scopes.append({})
                try:
                    for s in stmt.then_body:
                        self._exec_stmt(s)
                finally:
                    self._scopes.pop()
            elif stmt.else_body is not None:
                self._scopes.append({})
                try:
                    for s in stmt.else_body:
                        self._exec_stmt(s)
                finally:
                    self._scopes.pop()
        elif isinstance(stmt, RepeatStmt):
            count = int(round(self._eval_expr(stmt.count)))
            for _ in range(max(0, count)):
                self._scopes.append({})
                try:
                    for s in stmt.body:
                        self._exec_stmt(s)
                finally:
                    self._scopes.pop()
        elif isinstance(stmt, TakeoffCmd):
            self._exec_takeoff(stmt)
        elif isinstance(stmt, LandCmd):
            self._exec_land(stmt)
        elif isinstance(stmt, RthCmd):
            self._exec_rth(stmt)
        elif isinstance(stmt, MoveCmd):
            self._exec_move(stmt)
        elif isinstance(stmt, TurnCmd):
            angle = self._eval_expr(stmt.angle)
            self.state.yaw = (self.state.yaw + angle) % 360.0
            self.state.elapsed_time += abs(angle) / 45.0
            self._record_point(f"turn {angle:g}deg", "turn")
        elif isinstance(stmt, HoverCmd):
            dur = self._eval_expr(stmt.duration)
            if dur < 0:
                self._raise_flight_error(stmt, f"Negatív lebegési idő: {dur:g}s.")
            self.state.elapsed_time += dur
            self.state.battery -= dur * self._BATT_HOVER_PER_S
            self._check_safety(stmt)
            self._record_point(f"hover {dur:g}s", "hover", duration_s=dur)
        elif isinstance(stmt, PhotoCmd):
            self.photo_count += 1
            self.state.elapsed_time += 0.5
            self.state.battery -= self._BATT_PHOTO
            self._check_safety(stmt)
            lbl = stmt.label or f"kep_{self.photo_count}"
            self._record_point(f"photo({lbl})", "photo", label=lbl)
        elif isinstance(stmt, WaypointsCmd):
            self._exec_waypoints(stmt)

    def _exec_func_call(self, stmt: FuncCallStmt) -> None:
        func = self._functions.get(stmt.name)
        if func is None:
            self._raise_flight_error(
                stmt, f"Ismeretlen függvény futásidőben: '{stmt.name}'."
            )
            return
        arg_vals = [self._eval_expr(a) for a in stmt.args]
        local_scope = dict(zip(func.params, arg_vals))
        self._scopes.append(local_scope)
        try:
            for s in func.body:
                self._exec_stmt(s)
        finally:
            self._scopes.pop()

    def _exec_takeoff(self, stmt: TakeoffCmd) -> None:
        alt = self._eval_expr(stmt.altitude)
        if alt <= 0:
            self._raise_flight_error(
                stmt, f"A felszállási magasságnak pozitívnak kell lennie ({alt:g}m)."
            )
        dz = alt - self.state.z
        self.state.z = alt
        self.state.airborne = True
        self.state.total_distance += abs(dz)
        self.state.elapsed_time += abs(dz) / 2.0
        self.state.battery -= abs(dz) * self._BATT_ASCENT_PER_M
        self._check_safety(stmt)
        self._record_point(f"takeoff {alt:g}m", "takeoff")

    def _exec_land(self, stmt: LandCmd) -> None:
        dz = abs(self.state.z)
        self.state.z = 0.0
        self.state.airborne = False
        self.state.total_distance += dz
        self.state.elapsed_time += dz / 2.0
        self.state.battery -= dz * self._BATT_DESCENT_PER_M
        self._check_safety(stmt)
        self._record_point("land", "land")

    def _exec_rth(self, stmt: RthCmd) -> None:
        dist = math.hypot(self.state.x, self.state.y)
        if dist > 1e-6:
            self.state.yaw = math.degrees(math.atan2(-self.state.y, -self.state.x)) % 360.0
        self.state.x = 0.0
        self.state.y = 0.0
        self.state.total_distance += dist
        self.state.elapsed_time += dist / self.default_speed
        self.state.battery -= dist * self._BATT_HORIZ_PER_M
        self._check_safety(stmt)
        self._record_point("rth", "rth")

    def _exec_move(self, stmt: MoveCmd) -> None:
        dist = self._eval_expr(stmt.distance)
        speed = self._eval_expr(stmt.speed) if stmt.speed is not None else self.default_speed
        if speed <= 0:
            self._raise_flight_error(
                stmt, f"A repülési sebességnek pozitívnak kell lennie ({speed:g}mps)."
            )

        rad = math.radians(self.state.yaw)
        direction = stmt.direction
        if direction == "forward":
            self.state.x += dist * math.cos(rad)
            self.state.y += dist * math.sin(rad)
            batt_cost = abs(dist) * self._BATT_HORIZ_PER_M
        elif direction == "back":
            self.state.x -= dist * math.cos(rad)
            self.state.y -= dist * math.sin(rad)
            batt_cost = abs(dist) * self._BATT_HORIZ_PER_M
        elif direction == "up":
            self.state.z += dist
            batt_cost = abs(dist) * (
                self._BATT_ASCENT_PER_M if dist >= 0 else self._BATT_DESCENT_PER_M
            )
        else:  # "down"
            self.state.z -= dist
            batt_cost = abs(dist) * (
                self._BATT_DESCENT_PER_M if dist >= 0 else self._BATT_ASCENT_PER_M
            )

        abs_d = abs(dist)
        self.state.total_distance += abs_d
        self.state.elapsed_time += abs_d / speed
        self.state.battery -= batt_cost
        self._check_safety(stmt)
        self._record_point(f"{direction} {dist:g}m @ {speed:g}mps", "move")

    def _exec_waypoints(self, stmt: WaypointsCmd) -> None:
        for pt in stmt.points:
            wx = self._eval_expr(pt.x)
            wy = self._eval_expr(pt.y)
            dx = wx - self.state.x
            dy = wy - self.state.y
            dist = math.hypot(dx, dy)
            if dist > 1e-6:
                self.state.yaw = math.degrees(math.atan2(dy, dx)) % 360.0
            self.state.x = wx
            self.state.y = wy
            self.state.total_distance += dist
            self.state.elapsed_time += dist / self.default_speed
            self.state.battery -= dist * self._BATT_HORIZ_PER_M
            self._check_safety(pt)
            self._record_point(f"waypoint ({wx:g}m, {wy:g}m)", "waypoint")

    def _eval_condition(self, cond: Condition) -> bool:
        lv = self._eval_expr(cond.left)
        rv = self._eval_expr(cond.right)
        if cond.op == "<":
            return lv < rv
        if cond.op == ">":
            return lv > rv
        if cond.op == "<=":
            return lv <= rv
        if cond.op == ">=":
            return lv >= rv
        if cond.op == "==":
            return lv == rv
        if cond.op == "!=":
            return lv != rv
        return False

    def _eval_expr(self, expr: Expr) -> float:
        if isinstance(expr, Literal):
            if isinstance(expr.value, (int, float)):
                return float(expr.value)
            return 0.0
        if isinstance(expr, Identifier):
            return self._lookup_var(expr.name)
        if isinstance(expr, UnaryExpr):
            val = self._eval_expr(expr.operand)
            return -val if expr.op == "-" else val
        if isinstance(expr, BinaryExpr):
            lv = self._eval_expr(expr.left)
            rv = self._eval_expr(expr.right)
            if expr.op == "+":
                return lv + rv
            if expr.op == "-":
                return lv - rv
            if expr.op == "*":
                return lv * rv
            if expr.op == "/":
                if rv == 0:
                    self._raise_flight_error(expr, "Nullával való osztás futásidőben.")
                return lv / rv
        return 0.0
