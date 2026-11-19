from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Optional

from skylang.ast_nodes import format_ast, to_dot
from skylang.diagnostics import DiagnosticEngine, SkyLangError
from skylang.interpreter import DroneSimulator, SimulationResult
from skylang.lexer import Lexer
from skylang.optimizer import ASTOptimizer
from skylang.parser import Parser
from skylang.semantic import SemanticAnalyzer
from skylang.visualizer import FlightVisualizer
from skylang.wpl_compiler import WPLCompiler


def _configure_stdio() -> None:
    """UTF-8 kimenet biztosítása Windows konzolon is."""
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if callable(reconfigure):
            try:
                reconfigure(encoding="utf-8", errors="replace")
            except Exception:
                pass


def build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="skylang",
        description="SkyLang Autonóm Drónküldetés DSL Fordító és 3D Szimulátor",
    )
    parser.add_argument(
        "file",
        type=str,
        help="A fordítandó .sky forrásfájl elérési útja.",
    )
    parser.add_argument(
        "--ast",
        action="store_true",
        help="Az absztrakt szintaxisfa (AST) megjelenítése ASCII fa formátumban.",
    )
    parser.add_argument(
        "--dot",
        action="store_true",
        help="Az absztrakt szintaxisfa (AST) exportálása Graphviz .dot formátumban.",
    )
    parser.add_argument(
        "--opt",
        action="store_true",
        help="Az AST-to-AST optimalizáló futtatása és statisztikák megjelenítése.",
    )
    parser.add_argument(
        "--sim",
        action="store_true",
        help="3D repülési szimuláció és telemetria futtatása.",
    )
    parser.add_argument(
        "--wpl",
        action="store_true",
        help="QGC WPL 110 (.waypoints) fájl generálása az output/ könyvtárba.",
    )
    parser.add_argument(
        "--save-plot",
        type=str,
        default=None,
        help="A kétpaneles Matplotlib ábra mentése a megadott fájlba (pl. output/survey.png).",
    )
    parser.add_argument(
        "--no-show",
        action="store_true",
        help="Ne nyissa meg az interaktív Matplotlib ablakot (headless/export mód).",
    )
    return parser


def _print_summary_table(
    filename: str,
    result: SimulationResult,
    wpl_lines: Optional[int] = None,
    wpl_path: Optional[Path] = None,
    plot_path: Optional[str] = None,
) -> None:
    """Összefoglaló magyar nyelvű repülési telemetria-táblázat kiírása."""
    st = result.state
    print()
    print("=" * 56)
    print(f"  SKYLANG REPÜLÉSI TELEMETRIA ÖSSZEFOGLALÓ ({Path(filename).name})")
    print("=" * 56)
    print(f"  {'Megtett teljes út:':<32} {st.total_distance:.2f} m")
    print(f"  {'Repülési idő:':<32} {st.elapsed_time:.2f} s")
    print(f"  {'Maradék akkumulátor:':<32} {st.battery:.2f} %")
    print(f"  {'Készített képek száma:':<32} {result.photo_count} db")
    print(f"  {'Végső pozíció (X, Y, Z):':<32} ({st.x:.1f}m, {st.y:.1f}m, {st.z:.1f}m)")
    if wpl_lines is not None and wpl_path is not None:
        print(f"  {'Generált WPL sorok száma:':<32} {wpl_lines} sor ({wpl_path})")
    if plot_path is not None:
        print(f"  {'Mentett vizualizáció:':<32} {plot_path}")
    print("=" * 56)


def run_compiler(
    source: str,
    filename: str,
    show_ast: bool = False,
    show_dot: bool = False,
    optimize: bool = False,
    simulate: bool = False,
    emit_wpl: bool = False,
    save_plot: Optional[str] = None,
    no_show: bool = False,
) -> int:
    """Futtatja a teljes fordítási és szimulációs pipeline-t."""
    diagnostics = DiagnosticEngine(source=source, filename=filename)

    try:
        lexer = Lexer(source)
        tokens = lexer.tokenize()
    except SkyLangError as err:
        diagnostics.report(err)
        print(diagnostics.format_all(), file=sys.stderr)
        return 1

    parser = Parser(tokens, diagnostics=diagnostics)
    program = parser.parse()

    if diagnostics.has_errors():
        print(diagnostics.format_all(), file=sys.stderr)
        return 1

    analyzer = SemanticAnalyzer(diagnostics=diagnostics)
    analyzer.analyze(program)

    if diagnostics.has_errors():
        print(diagnostics.format_all(), file=sys.stderr)
        return 1

    if optimize:
        optimizer = ASTOptimizer()
        program, stats = optimizer.optimize(program)
        print(
            f"Optimalizálás kész: {stats.folded_constants} összevont konstans, "
            f"{stats.eliminated_dead_branches} törölt holtkód-ág, "
            f"{stats.merged_motions} összevont mozgás."
        )

    if show_ast:
        print(format_ast(program))
    if show_dot:
        if show_ast:
            print()
        print(to_dot(program))

    need_sim = simulate or emit_wpl or save_plot is not None
    if need_sim:
        simulator = DroneSimulator(diagnostics=diagnostics)
        try:
            sim_result = simulator.run(program)
        except SkyLangError:
            print(diagnostics.format_all(), file=sys.stderr)
            return 1

        wpl_lines: Optional[int] = None
        wpl_path: Optional[Path] = None
        if emit_wpl:
            stem = Path(filename).stem
            wpl_path = Path("output") / f"{stem}.waypoints"
            wpl_lines = WPLCompiler().write(sim_result, wpl_path)

        if simulate or save_plot is not None:
            visualizer = FlightVisualizer()
            visualizer.render(
                sim_result,
                title=f"SkyLang Szimuláció — {Path(filename).name}",
                save_path=save_plot,
                show=not no_show,
            )

        _print_summary_table(
            filename=filename,
            result=sim_result,
            wpl_lines=wpl_lines,
            wpl_path=wpl_path,
            plot_path=save_plot,
        )
    elif not show_ast and not show_dot and not optimize:
        print(
            f"Sikeres fordítási ellenőrzés: '{filename}' "
            f"({len(tokens) - 1} token, {len(program.statements)} legfelső szintű utasítás)."
        )

    return 0


def cli(argv: Optional[list[str]] = None) -> int:
    _configure_stdio()
    arg_parser = build_arg_parser()
    args = arg_parser.parse_args(argv)

    path = Path(args.file)
    try:
        source = path.read_text(encoding="utf-8")
    except OSError as exc:
        print(
            f"[Fájlhiba] Nem sikerült beolvasni a fájlt ({path}): {exc.strerror or exc}",
            file=sys.stderr,
        )
        return 1

    return run_compiler(
        source=source,
        filename=str(path),
        show_ast=args.ast,
        show_dot=args.dot,
        optimize=args.opt,
        simulate=args.sim,
        emit_wpl=args.wpl,
        save_plot=args.save_plot,
        no_show=args.no_show,
    )


if __name__ == "__main__":
    sys.exit(cli())
