from __future__ import annotations

from dataclasses import dataclass
from typing import Callable, Optional

import pytest

from skylang.ast_nodes import Literal, MoveCmd, Program, VarDecl
from skylang.diagnostics import (
    DiagnosticEngine,
    LexicalError,
    RuntimeFlightError,
    SemanticError,
    SyntaxError,
)
from skylang.interpreter import DroneSimulator, SimulationResult
from skylang.lexer import Lexer
from skylang.optimizer import ASTOptimizer, OptimizationStats
from skylang.parser import Parser
from skylang.semantic import SemanticAnalyzer
from skylang.wpl_compiler import WPLCompiler


@dataclass
class PipelineOutput:
    program: Program
    opt_program: Program
    opt_stats: OptimizationStats
    sim_result: SimulationResult
    wpl_text: str


def run_full_pipeline(source: str) -> PipelineOutput:
    """Futtatja a teljes fordító- és szimulációs pipeline-t (Lexer -> Parser -> Semantic -> Opt -> Sim -> WPL)."""
    diag = DiagnosticEngine(source=source, filename="<teszt>")
    tokens = Lexer(source).tokenize()

    parser = Parser(tokens, diagnostics=diag)
    program = parser.parse()
    if parser.errors:
        raise parser.errors[0]

    analyzer = SemanticAnalyzer(diagnostics=diag)
    sem_errors = analyzer.analyze(program)
    if sem_errors:
        raise sem_errors[0]

    opt_program, opt_stats = ASTOptimizer().optimize(program)
    sim_result = DroneSimulator(diagnostics=diag).run(opt_program)
    wpl_text = WPLCompiler().compile(sim_result)
    return PipelineOutput(
        program=program,
        opt_program=opt_program,
        opt_stats=opt_stats,
        sim_result=sim_result,
        wpl_text=wpl_text,
    )


@dataclass(frozen=True)
class TestCaseSpec:
    __test__ = False
    case_id: str
    category: str
    description: str
    source: str
    expected: str
    expected_error: Optional[type[Exception]] = None
    validator: Optional[Callable[[PipelineOutput], None]] = None


def _v_t01(out: PipelineOutput) -> None:
    assert out.sim_result.state.z == pytest.approx(0.0)
    assert out.sim_result.state.airborne is False
    assert out.sim_result.state.total_distance == pytest.approx(40.0)


def _v_t02(out: PipelineOutput) -> None:
    var_decl = out.opt_program.statements[0]
    assert isinstance(var_decl, VarDecl)
    assert isinstance(var_decl.value, Literal)
    assert var_decl.value.value == 30
    assert var_decl.value.unit == "m"
    assert out.sim_result.state.x == pytest.approx(30.0)


def _v_t03(out: PipelineOutput) -> None:
    assert out.sim_result.state.x == pytest.approx(30.0)
    var_decl = out.opt_program.statements[0]
    assert isinstance(var_decl, VarDecl)
    assert isinstance(var_decl.value, Literal)
    assert var_decl.value.value == -30


def _v_t04(out: PipelineOutput) -> None:
    assert out.sim_result.state.x == pytest.approx(30.0)
    assert out.sim_result.state.z == pytest.approx(0.0)


def _v_t05(out: PipelineOutput) -> None:
    assert out.sim_result.state.x == pytest.approx(25.0)


def _v_t06(out: PipelineOutput) -> None:
    assert out.sim_result.state.total_distance == pytest.approx(60.0)


def _v_t07(out: PipelineOutput) -> None:
    assert out.sim_result.state.y == pytest.approx(20.0)
    assert out.sim_result.state.yaw == pytest.approx(90.0)


def _v_t08(out: PipelineOutput) -> None:
    assert out.sim_result.state.x == pytest.approx(20.0)
    assert out.sim_result.photo_count == 2


def _v_t09(out: PipelineOutput) -> None:
    assert out.sim_result.photo_count == 2
    assert out.sim_result.state.elapsed_time > 10.0


def _v_t10(out: PipelineOutput) -> None:
    assert out.sim_result.state.x == pytest.approx(20.0)
    assert out.sim_result.state.y == pytest.approx(20.0)


def _v_t11(out: PipelineOutput) -> None:
    assert out.sim_result.state.x == pytest.approx(0.0)
    assert out.sim_result.state.y == pytest.approx(0.0)
    assert out.sim_result.state.z == pytest.approx(0.0)


def _v_t12(out: PipelineOutput) -> None:
    assert out.opt_stats.folded_constants >= 2
    assert out.opt_stats.eliminated_dead_branches >= 1
    assert out.opt_stats.merged_motions >= 1
    moves = [s for s in out.opt_program.statements if isinstance(s, MoveCmd)]
    assert len(moves) == 1
    assert isinstance(moves[0].distance, Literal)
    assert moves[0].distance.value == 35


def _v_t13(out: PipelineOutput) -> None:
    lines = out.wpl_text.strip().splitlines()
    assert lines[0] == "QGC WPL 110"
    assert len(lines) >= 6
    cmds = [line.split("\t")[3] for line in lines[1:]]
    assert "16" in cmds  # Home / Waypoint
    assert "22" in cmds  # Takeoff
    assert "20" in cmds  # RTH
    assert "21" in cmds  # Land


TEST_CASES: list[TestCaseSpec] = [
    # --- 13 helyes teszt (T01-T13) ---
    TestCaseSpec(
        "T01",
        "Helyes",
        "Minimális takeoff + land",
        "takeoff 20m\nland",
        "Sikeres futás, z=0m",
        validator=_v_t01,
    ),
    TestCaseSpec(
        "T02",
        "Helyes",
        "Aritmetikai precedencia (10m + 5m * 4 == 30m)",
        "let d = 10m + 5m * 4\ntakeoff 10m\nforward d\nland",
        "d=30m, x=30m",
        validator=_v_t02,
    ),
    TestCaseSpec(
        "T03",
        "Helyes",
        "Unáris mínusz és zárójelezés",
        "let neg = -(10m + 5m) * 2\ntakeoff 10m\nforward -neg\nland",
        "neg=-30m, x=30m",
        validator=_v_t03,
    ),
    TestCaseSpec(
        "T04",
        "Helyes",
        "Repeat ciklus számlálóval",
        "takeoff 15m\nrepeat 3 {\n  forward 10m\n}\nland",
        "x=30m",
        validator=_v_t04,
    ),
    TestCaseSpec(
        "T05",
        "Helyes",
        "If-else elágazás",
        "takeoff 20m\nif battery > 50% {\n  forward 25m\n} else {\n  rth\n}\nland",
        "then ág fut, x=25m",
        validator=_v_t05,
    ),
    TestCaseSpec(
        "T06",
        "Helyes",
        "If opcionális else nélkül",
        "takeoff 20m\nif altitude < 50m {\n  up 10m\n}\nland",
        "Összes megtett út=60m",
        validator=_v_t06,
    ),
    TestCaseSpec(
        "T07",
        "Helyes",
        "Paraméteres függvénydefiníció és hívás",
        "func leg(d, a) {\n  turn a\n  forward d\n}\ntakeoff 20m\nleg(20m, 90deg)\nland",
        "y=20m, yaw=90deg",
        validator=_v_t07,
    ),
    TestCaseSpec(
        "T08",
        "Helyes",
        "Mélyen egymásba ágyazott szerkezetek (repeat -> func -> if)",
        "func snap(d) {\n  if battery > 10% {\n    forward d\n    photo(\"p\")\n  }\n}\ntakeoff 20m\nrepeat 2 {\n  snap(10m)\n}\nland",
        "x=20m, 2 fotó",
        validator=_v_t08,
    ),
    TestCaseSpec(
        "T09",
        "Helyes",
        "Opcionális módosítók (speed, photo(), photo(\"cimke\"))",
        "takeoff 20m\nforward 40m speed 4mps\nphoto()\nphoto(\"cimke\")\nland",
        "2 fotó, idő > 10s",
        validator=_v_t09,
    ),
    TestCaseSpec(
        "T10",
        "Helyes",
        "Waypoints lista",
        "takeoff 25m\nwaypoints [(20m, 0m), (20m, 20m)]\nland",
        "x=20m, y=20m",
        validator=_v_t10,
    ),
    TestCaseSpec(
        "T11",
        "Helyes",
        "RTH visszatérés",
        "takeoff 20m\nforward 30m\nturn 90deg\nforward 40m\nrth\nland",
        "Visszatérés (0,0,0)-ba",
        validator=_v_t11,
    ),
    TestCaseSpec(
        "T12",
        "Helyes",
        "AST optimalizáló (Folding + DCE + Motion Merging)",
        "let x = 10m + 5m * 2\ntakeoff 20m\nif 10m > 20m {\n  forward 50m\n}\nforward 20m\nforward 15m\nland",
        "Összevont 35m mozgás, holt ág törölve",
        validator=_v_t12,
    ),
    TestCaseSpec(
        "T13",
        "Helyes",
        "QGC WPL 110 .waypoints generálás",
        "home(lat: 46.5, lon: 24.5, alt: 300m)\ntakeoff 30m\nforward 40m\nrth\nland",
        "QGC WPL 110 fejléc és MAVLink parancsok",
        validator=_v_t13,
    ),
    # --- 13 hibás teszt (T14-T26) ---
    TestCaseSpec(
        "T14",
        "Lexikális hiba",
        "Érvénytelen karakter (@)",
        "let x = 10m @ 2",
        "LexicalError",
        expected_error=LexicalError,
    ),
    TestCaseSpec(
        "T15",
        "Lexikális hiba",
        "Lezáratlan string literál",
        'takeoff 20m\nphoto("lezaratlan)',
        "LexicalError",
        expected_error=LexicalError,
    ),
    TestCaseSpec(
        "T16",
        "Lexikális hiba",
        "Lezáratlan többsoros blokkkomment",
        "/* lezaratlan komment\ntakeoff 20m",
        "LexicalError",
        expected_error=LexicalError,
    ),
    TestCaseSpec(
        "T17",
        "Szintaktikai hiba",
        "Hiányzó '=' értékadásnál",
        "let x 10m",
        "SyntaxError",
        expected_error=SyntaxError,
    ),
    TestCaseSpec(
        "T18",
        "Szintaktikai hiba",
        "Lezáratlan '{' blokk",
        "takeoff 20m\nif battery > 10% {\n  forward 10m",
        "SyntaxError",
        expected_error=SyntaxError,
    ),
    TestCaseSpec(
        "T19",
        "Szintaktikai hiba",
        "Hibás geofence szintaxis",
        "geofence(width: 100m)",
        "SyntaxError",
        expected_error=SyntaxError,
    ),
    TestCaseSpec(
        "T20",
        "Szintaktikai hiba",
        "Üres waypoints [] lista",
        "takeoff 20m\nwaypoints []\nland",
        "SyntaxError",
        expected_error=SyntaxError,
    ),
    TestCaseSpec(
        "T21",
        "Szemantikai hiba",
        "Dimenzió-inkompatibilitás (20m + 10deg)",
        "let bad = 20m + 10deg",
        "SemanticError",
        expected_error=SemanticError,
    ),
    TestCaseSpec(
        "T22",
        "Szemantikai hiba",
        "Deklarálatlan változó használata",
        "takeoff 20m\nforward unknown_dist\nland",
        "SemanticError",
        expected_error=SemanticError,
    ),
    TestCaseSpec(
        "T23",
        "Szemantikai hiba",
        "Read-only telemetria (battery) felülírása",
        "battery = 90%",
        "SemanticError",
        expected_error=SemanticError,
    ),
    TestCaseSpec(
        "T24",
        "Szemantikai hiba",
        "Takeoff előtti mozgás",
        "forward 10m\ntakeoff 20m\nland",
        "SemanticError",
        expected_error=SemanticError,
    ),
    TestCaseSpec(
        "T25",
        "Futásidejű hiba",
        "Geofence határ átlépése repülés közben",
        "geofence(width: 100m, height: 100m, max_alt: 50m)\ntakeoff 20m\nforward 80m\nland",
        "RuntimeFlightError",
        expected_error=RuntimeFlightError,
    ),
    TestCaseSpec(
        "T26",
        "Futásidejű hiba",
        "Kritikus akkumulátor-merülés (< 5%)",
        "takeoff 20m\nhover 700s\nland",
        "RuntimeFlightError",
        expected_error=RuntimeFlightError,
    ),
]


@pytest.mark.parametrize("spec", TEST_CASES, ids=[c.case_id for c in TEST_CASES])
def test_skylang_pipeline(spec: TestCaseSpec) -> None:
    if spec.expected_error is not None:
        with pytest.raises(spec.expected_error):
            run_full_pipeline(spec.source)
    else:
        output = run_full_pipeline(spec.source)
        if spec.validator is not None:
            spec.validator(output)
