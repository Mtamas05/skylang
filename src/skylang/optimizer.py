from __future__ import annotations

from dataclasses import dataclass
from typing import Optional, Union

from skylang.ast_nodes import (
    AssignStmt,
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
    Literal,
    MoveCmd,
    Point,
    Program,
    RepeatStmt,
    Stmt,
    TakeoffCmd,
    TurnCmd,
    UnaryExpr,
    VarDecl,
    WaypointsCmd,
)


@dataclass
class OptimizationStats:
    """Az AST optimalizálási menetek statisztikái."""

    folded_constants: int = 0
    eliminated_dead_branches: int = 0
    merged_motions: int = 0

    def total(self) -> int:
        return self.folded_constants + self.eliminated_dead_branches + self.merged_motions


def _clean_number(val: float) -> Union[int, float]:
    """Egész számként adja vissza az értéket, ha nincs törtrésze."""
    if val.is_integer():
        return int(val)
    return round(val, 6)


def _same_speed(a: Optional[Expr], b: Optional[Expr]) -> bool:
    """Eldönti, hogy két opcionális sebesség-kifejezés statikusan megegyezik-e."""
    if a is None and b is None:
        return True
    if a is None or b is None:
        return False
    if isinstance(a, Literal) and isinstance(b, Literal):
        return a.value == b.value and a.unit == b.unit
    if isinstance(a, Identifier) and isinstance(b, Identifier):
        return a.name == b.name
    return False


class ASTOptimizer:
    """AST-to-AST optimalizáló: Constant Folding, Dead Code Elimination és Peephole Motion Merging."""

    def optimize(self, program: Program) -> tuple[Program, OptimizationStats]:
        """Lefuttatja a három optimalizálási menetet és visszaadja az optimalizált AST-t."""
        stats = OptimizationStats()

        # 1. menet: Constant Folding
        folded_stmts = [self._fold_stmt(s, stats) for s in program.statements]

        # 2. menet: Dead Code Elimination
        dce_stmts = self._dce_stmt_list(folded_stmts, stats)

        # 3. menet: Peephole Motion Merging
        merged_stmts = self._merge_stmt_list(dce_stmts, stats)

        return (
            Program(statements=merged_stmts, line=program.line, col=program.col),
            stats,
        )

    # ------------------------------------------------------------------
    # 1. menet: Constant Folding
    # ------------------------------------------------------------------

    def _fold_stmt(self, stmt: Stmt, stats: OptimizationStats) -> Stmt:
        if isinstance(stmt, ConstDecl):
            return ConstDecl(
                name=stmt.name,
                value=self._fold_expr(stmt.value, stats),
                line=stmt.line,
                col=stmt.col,
            )
        if isinstance(stmt, VarDecl):
            return VarDecl(
                name=stmt.name,
                value=self._fold_expr(stmt.value, stats),
                line=stmt.line,
                col=stmt.col,
            )
        if isinstance(stmt, AssignStmt):
            return AssignStmt(
                name=stmt.name,
                value=self._fold_expr(stmt.value, stats),
                line=stmt.line,
                col=stmt.col,
            )
        if isinstance(stmt, GeofenceStmt):
            return GeofenceStmt(
                width=self._fold_expr(stmt.width, stats),
                height=self._fold_expr(stmt.height, stats),
                max_alt=self._fold_expr(stmt.max_alt, stats),
                line=stmt.line,
                col=stmt.col,
            )
        if isinstance(stmt, HomeStmt):
            return HomeStmt(
                lat=self._fold_expr(stmt.lat, stats),
                lon=self._fold_expr(stmt.lon, stats),
                alt=self._fold_expr(stmt.alt, stats),
                line=stmt.line,
                col=stmt.col,
            )
        if isinstance(stmt, FuncDecl):
            return FuncDecl(
                name=stmt.name,
                params=list(stmt.params),
                body=[self._fold_stmt(s, stats) for s in stmt.body],
                line=stmt.line,
                col=stmt.col,
            )
        if isinstance(stmt, FuncCallStmt):
            return FuncCallStmt(
                name=stmt.name,
                args=[self._fold_expr(a, stats) for a in stmt.args],
                line=stmt.line,
                col=stmt.col,
            )
        if isinstance(stmt, IfStmt):
            cond = Condition(
                left=self._fold_expr(stmt.condition.left, stats),
                op=stmt.condition.op,
                right=self._fold_expr(stmt.condition.right, stats),
                line=stmt.condition.line,
                col=stmt.condition.col,
            )
            then_body = [self._fold_stmt(s, stats) for s in stmt.then_body]
            else_body = (
                [self._fold_stmt(s, stats) for s in stmt.else_body]
                if stmt.else_body is not None
                else None
            )
            return IfStmt(
                condition=cond,
                then_body=then_body,
                else_body=else_body,
                line=stmt.line,
                col=stmt.col,
            )
        if isinstance(stmt, RepeatStmt):
            return RepeatStmt(
                count=self._fold_expr(stmt.count, stats),
                body=[self._fold_stmt(s, stats) for s in stmt.body],
                line=stmt.line,
                col=stmt.col,
            )
        if isinstance(stmt, TakeoffCmd):
            return TakeoffCmd(
                altitude=self._fold_expr(stmt.altitude, stats),
                line=stmt.line,
                col=stmt.col,
            )
        if isinstance(stmt, MoveCmd):
            return MoveCmd(
                direction=stmt.direction,
                distance=self._fold_expr(stmt.distance, stats),
                speed=self._fold_expr(stmt.speed, stats)
                if stmt.speed is not None
                else None,
                line=stmt.line,
                col=stmt.col,
            )
        if isinstance(stmt, TurnCmd):
            return TurnCmd(
                angle=self._fold_expr(stmt.angle, stats),
                line=stmt.line,
                col=stmt.col,
            )
        if isinstance(stmt, HoverCmd):
            return HoverCmd(
                duration=self._fold_expr(stmt.duration, stats),
                line=stmt.line,
                col=stmt.col,
            )
        if isinstance(stmt, WaypointsCmd):
            return WaypointsCmd(
                points=[
                    Point(
                        x=self._fold_expr(p.x, stats),
                        y=self._fold_expr(p.y, stats),
                        line=p.line,
                        col=p.col,
                    )
                    for p in stmt.points
                ],
                line=stmt.line,
                col=stmt.col,
            )
        return stmt

    def _fold_expr(self, expr: Expr, stats: OptimizationStats) -> Expr:
        if isinstance(expr, UnaryExpr):
            operand = self._fold_expr(expr.operand, stats)
            if (
                expr.op == "-"
                and isinstance(operand, Literal)
                and isinstance(operand.value, (int, float))
            ):
                stats.folded_constants += 1
                return Literal(
                    value=_clean_number(-float(operand.value)),
                    unit=operand.unit,
                    line=expr.line,
                    col=expr.col,
                )
            return UnaryExpr(op=expr.op, operand=operand, line=expr.line, col=expr.col)

        if isinstance(expr, BinaryExpr):
            left = self._fold_expr(expr.left, stats)
            right = self._fold_expr(expr.right, stats)

            if (
                isinstance(left, Literal)
                and isinstance(right, Literal)
                and isinstance(left.value, (int, float))
                and isinstance(right.value, (int, float))
            ):
                lv = float(left.value)
                rv = float(right.value)
                lu = left.unit
                ru = right.unit
                op = expr.op

                if op == "+" and lu == ru:
                    stats.folded_constants += 1
                    return Literal(_clean_number(lv + rv), lu, line=expr.line, col=expr.col)
                if op == "-" and lu == ru:
                    stats.folded_constants += 1
                    return Literal(_clean_number(lv - rv), lu, line=expr.line, col=expr.col)
                if op == "*":
                    if lu is None:
                        stats.folded_constants += 1
                        return Literal(_clean_number(lv * rv), ru, line=expr.line, col=expr.col)
                    if ru is None:
                        stats.folded_constants += 1
                        return Literal(_clean_number(lv * rv), lu, line=expr.line, col=expr.col)
                if op == "/" and rv != 0:
                    if ru is None:
                        stats.folded_constants += 1
                        return Literal(_clean_number(lv / rv), lu, line=expr.line, col=expr.col)
                    if lu == "m" and ru == "s":
                        stats.folded_constants += 1
                        return Literal(_clean_number(lv / rv), "mps", line=expr.line, col=expr.col)

            return BinaryExpr(left=left, op=expr.op, right=right, line=expr.line, col=expr.col)

        return expr

    # ------------------------------------------------------------------
    # 2. menet: Dead Code Elimination
    # ------------------------------------------------------------------

    def _eval_const_condition(
        self, cond: Condition, stats: OptimizationStats
    ) -> Optional[bool]:
        left, right = cond.left, cond.right
        if (
            isinstance(left, Literal)
            and isinstance(right, Literal)
            and isinstance(left.value, (int, float))
            and isinstance(right.value, (int, float))
            and left.unit == right.unit
        ):
            lv = float(left.value)
            rv = float(right.value)
            stats.folded_constants += 1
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
        return None

    def _dce_stmt_list(
        self, stmts: list[Stmt], stats: OptimizationStats
    ) -> list[Stmt]:
        result: list[Stmt] = []
        for stmt in stmts:
            if isinstance(stmt, FuncDecl):
                result.append(
                    FuncDecl(
                        name=stmt.name,
                        params=stmt.params,
                        body=self._dce_stmt_list(stmt.body, stats),
                        line=stmt.line,
                        col=stmt.col,
                    )
                )
            elif isinstance(stmt, IfStmt):
                cond_val = self._eval_const_condition(stmt.condition, stats)
                if cond_val is True:
                    stats.eliminated_dead_branches += 1
                    result.extend(self._dce_stmt_list(stmt.then_body, stats))
                elif cond_val is False:
                    stats.eliminated_dead_branches += 1
                    if stmt.else_body is not None:
                        result.extend(self._dce_stmt_list(stmt.else_body, stats))
                else:
                    result.append(
                        IfStmt(
                            condition=stmt.condition,
                            then_body=self._dce_stmt_list(stmt.then_body, stats),
                            else_body=(
                                self._dce_stmt_list(stmt.else_body, stats)
                                if stmt.else_body is not None
                                else None
                            ),
                            line=stmt.line,
                            col=stmt.col,
                        )
                    )
            elif isinstance(stmt, RepeatStmt):
                if (
                    isinstance(stmt.count, Literal)
                    and isinstance(stmt.count.value, (int, float))
                    and float(stmt.count.value) <= 0
                ):
                    stats.eliminated_dead_branches += 1
                    continue
                result.append(
                    RepeatStmt(
                        count=stmt.count,
                        body=self._dce_stmt_list(stmt.body, stats),
                        line=stmt.line,
                        col=stmt.col,
                    )
                )
            else:
                result.append(stmt)
        return result

    # ------------------------------------------------------------------
    # 3. menet: Peephole Motion Merging
    # ------------------------------------------------------------------

    def _merge_stmt_list(
        self, stmts: list[Stmt], stats: OptimizationStats
    ) -> list[Stmt]:
        result: list[Stmt] = []
        for stmt in stmts:
            if isinstance(stmt, FuncDecl):
                stmt = FuncDecl(
                    name=stmt.name,
                    params=stmt.params,
                    body=self._merge_stmt_list(stmt.body, stats),
                    line=stmt.line,
                    col=stmt.col,
                )
            elif isinstance(stmt, IfStmt):
                stmt = IfStmt(
                    condition=stmt.condition,
                    then_body=self._merge_stmt_list(stmt.then_body, stats),
                    else_body=(
                        self._merge_stmt_list(stmt.else_body, stats)
                        if stmt.else_body is not None
                        else None
                    ),
                    line=stmt.line,
                    col=stmt.col,
                )
            elif isinstance(stmt, RepeatStmt):
                stmt = RepeatStmt(
                    count=stmt.count,
                    body=self._merge_stmt_list(stmt.body, stats),
                    line=stmt.line,
                    col=stmt.col,
                )

            if (
                result
                and isinstance(result[-1], MoveCmd)
                and isinstance(stmt, MoveCmd)
                and result[-1].direction == stmt.direction
                and _same_speed(result[-1].speed, stmt.speed)
            ):
                prev = result[-1]
                if (
                    isinstance(prev.distance, Literal)
                    and isinstance(stmt.distance, Literal)
                    and isinstance(prev.distance.value, (int, float))
                    and isinstance(stmt.distance.value, (int, float))
                    and prev.distance.unit == stmt.distance.unit
                ):
                    merged_dist: Expr = Literal(
                        value=_clean_number(
                            float(prev.distance.value) + float(stmt.distance.value)
                        ),
                        unit=prev.distance.unit,
                        line=prev.distance.line,
                        col=prev.distance.col,
                    )
                else:
                    merged_dist = BinaryExpr(
                        left=prev.distance,
                        op="+",
                        right=stmt.distance,
                        line=prev.distance.line,
                        col=prev.distance.col,
                    )
                result[-1] = MoveCmd(
                    direction=prev.direction,
                    distance=merged_dist,
                    speed=prev.speed,
                    line=prev.line,
                    col=prev.col,
                )
                stats.merged_motions += 1
            else:
                result.append(stmt)

        return result
