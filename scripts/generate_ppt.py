from __future__ import annotations

from pathlib import Path

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import PP_ALIGN
from pptx.util import Inches, Pt


ROOT = Path(__file__).resolve().parent.parent
OUT_PPT = ROOT / "output" / "SkyLang_Bemutato.pptx"
SURVEY_PNG = ROOT / "output" / "survey.png"
SURVEY_WPL = ROOT / "output" / "mission_survey.waypoints"

# Sötét mérnöki színpaletta
BG_DARK = RGBColor(15, 23, 42)       # #0f172a
CARD_BG = RGBColor(30, 41, 59)       # #1e293b
CODE_BG = RGBColor(17, 24, 39)       # #111827
ACCENT = RGBColor(56, 189, 248)      # #38bdf8 (cyan)
ACCENT_2 = RGBColor(52, 211, 153)    # #34d399 (emerald)
WARN = RGBColor(248, 113, 113)       # #f87171 (red)
TEXT_MAIN = RGBColor(241, 245, 249)  # #f1f5f9
TEXT_MUTED = RGBColor(148, 163, 184) # #94a3b8


def _style_bg(slide) -> None:
    bg = slide.background
    fill = bg.fill
    fill.solid()
    fill.fore_color.rgb = BG_DARK


def _add_header(slide, title: str, subtitle: str = "") -> None:
    bar = slide.shapes.add_shape(
        MSO_SHAPE.RECTANGLE, Inches(0), Inches(0), Inches(13.333), Inches(0.12)
    )
    bar.fill.solid()
    bar.fill.fore_color.rgb = ACCENT
    bar.line.fill.background()

    tb = slide.shapes.add_textbox(Inches(0.6), Inches(0.28), Inches(12.1), Inches(0.95))
    tf = tb.text_frame
    tf.word_wrap = True
    p = tf.paragraphs[0]
    p.text = title
    p.font.size = Pt(28)
    p.font.bold = True
    p.font.color.rgb = TEXT_MAIN
    p.font.name = "Segoe UI"

    if subtitle:
        p2 = tf.add_paragraph()
        p2.text = subtitle
        p2.font.size = Pt(14)
        p2.font.color.rgb = ACCENT
        p2.font.name = "Segoe UI"


def _add_card(
    slide,
    left: float,
    top: float,
    width: float,
    height: float,
    title: str,
    bullets: list[str],
    title_color: RGBColor = ACCENT,
    font_size: int = 15,
) -> None:
    shape = slide.shapes.add_shape(
        MSO_SHAPE.ROUNDED_RECTANGLE,
        Inches(left),
        Inches(top),
        Inches(width),
        Inches(height),
    )
    shape.fill.solid()
    shape.fill.fore_color.rgb = CARD_BG
    shape.line.color.rgb = RGBColor(51, 65, 85)
    shape.line.width = Pt(1)

    tf = shape.text_frame
    tf.word_wrap = True
    tf.margin_left = Inches(0.2)
    tf.margin_right = Inches(0.2)
    tf.margin_top = Inches(0.15)

    p0 = tf.paragraphs[0]
    p0.text = title
    p0.font.size = Pt(18)
    p0.font.bold = True
    p0.font.color.rgb = title_color
    p0.font.name = "Segoe UI"
    p0.space_after = Pt(8)

    for b in bullets:
        p = tf.add_paragraph()
        p.text = f"• {b}"
        p.font.size = Pt(font_size)
        p.font.color.rgb = TEXT_MAIN
        p.font.name = "Segoe UI"
        p.space_after = Pt(6)


def _add_code_box(
    slide,
    left: float,
    top: float,
    width: float,
    height: float,
    title: str,
    code: str,
    font_size: int = 12,
    text_color: RGBColor = ACCENT_2,
) -> None:
    shape = slide.shapes.add_shape(
        MSO_SHAPE.ROUNDED_RECTANGLE,
        Inches(left),
        Inches(top),
        Inches(width),
        Inches(height),
    )
    shape.fill.solid()
    shape.fill.fore_color.rgb = CODE_BG
    shape.line.color.rgb = ACCENT
    shape.line.width = Pt(1)

    tf = shape.text_frame
    tf.word_wrap = True
    tf.margin_left = Inches(0.18)
    tf.margin_right = Inches(0.18)
    tf.margin_top = Inches(0.12)

    p0 = tf.paragraphs[0]
    p0.text = title
    p0.font.size = Pt(14)
    p0.font.bold = True
    p0.font.color.rgb = ACCENT
    p0.font.name = "Segoe UI"
    p0.space_after = Pt(6)

    for line in code.splitlines():
        p = tf.add_paragraph()
        p.text = line
        p.font.size = Pt(font_size)
        p.font.color.rgb = text_color
        p.font.name = "Consolas"
        p.space_after = Pt(1)


def _add_footer(slide, page_num: int) -> None:
    tb = slide.shapes.add_textbox(Inches(0.6), Inches(7.05), Inches(12.1), Inches(0.35))
    tf = tb.text_frame
    p = tf.paragraphs[0]
    p.text = f"SkyLang Compiler & 3D Simulator  |  Formális Nyelvek és Fordítóprogramok  |  {page_num} / 9"
    p.alignment = PP_ALIGN.RIGHT
    p.font.size = Pt(10)
    p.font.color.rgb = TEXT_MUTED
    p.font.name = "Segoe UI"


def generate_presentation() -> None:
    prs = Presentation()
    prs.slide_width = Inches(13.333)
    prs.slide_height = Inches(7.5)
    blank = prs.slide_layouts[6]

    # --- 1. dia: Címoldal ---
    s1 = prs.slides.add_slide(blank)
    _style_bg(s1)
    accent_bar = s1.shapes.add_shape(
        MSO_SHAPE.RECTANGLE, Inches(0.8), Inches(2.1), Inches(0.14), Inches(2.9)
    )
    accent_bar.fill.solid()
    accent_bar.fill.fore_color.rgb = ACCENT
    accent_bar.line.fill.background()

    tb1 = s1.shapes.add_textbox(Inches(1.2), Inches(2.0), Inches(11.0), Inches(3.2))
    tf1 = tb1.text_frame
    tf1.word_wrap = True
    p = tf1.paragraphs[0]
    p.text = "SkyLang"
    p.font.size = Pt(60)
    p.font.bold = True
    p.font.color.rgb = ACCENT
    p.font.name = "Segoe UI"

    p2 = tf1.add_paragraph()
    p2.text = "Autonóm Drón Küldetés- és Telemetria DSL\nFordítóprogram és 3D Szimulátor"
    p2.font.size = Pt(30)
    p2.font.bold = True
    p2.font.color.rgb = TEXT_MAIN
    p2.font.name = "Segoe UI"
    p2.space_before = Pt(10)

    p3 = tf1.add_paragraph()
    p3.text = "Kézzel írt LL(1) Parser • Dimenzió-típusrendszer • AST Optimalizáló • 3D Kinematikai Szimulátor • QGC WPL 110"
    p3.font.size = Pt(16)
    p3.font.color.rgb = TEXT_MUTED
    p3.font.name = "Segoe UI"
    p3.space_before = Pt(22)
    _add_footer(s1, 1)

    # --- 2. dia: A nyelv célja és példaprogram ---
    s2 = prs.slides.add_slide(blank)
    _style_bg(s2)
    _add_header(s2, "A SkyLang nyelv célja és felhasználási területe", "Domain-specifikus nyelv biztonságkritikus drónküldetésekhez")
    _add_card(
        s2, 0.6, 1.4, 5.7, 5.4,
        "Miért a SkyLang?",
        [
            "Magas szintű, olvasható küldetésleírás mérnöki mértékegységekkel (m, deg, s, %, mps).",
            "Fordítási idejű biztonság: dimenzió-hibák (pl. 20m + 10deg) és geofence-sértések kiszűrése repülés előtt.",
            "Valós idejű telemetria-alapú döntéshozatal (battery, altitude, heading).",
            "Kettős kimenet: 3D Matplotlib szimuláció és szabványos QGroundControl .waypoints export.",
        ],
    )
    _add_code_box(
        s2, 6.6, 1.4, 6.1, 5.4,
        "Példa: Autonóm ellenőrző küldetés (.sky)",
        """const CRUISE_ALT = 45m
geofence(width: 400m, height: 400m, max_alt: 100m)
home(lat: 46.5456, lon: 24.5625, alt: 320m)

func inspect(pause_t, angle) {
    hover pause_t
    photo("ellenorzopont")
    turn angle
}

takeoff CRUISE_ALT
if battery >= 25% {
    forward 60m + 15m * 2 speed 6mps
    inspect(2.5s, 90deg)
    waypoints [(50m, 50m), (100m, -20m)]
} else {
    rth
}
rth
land""",
        font_size=12,
    )
    _add_footer(s2, 2)

    # --- 3. dia: EBNF és 5 nyelvi szerkezet ---
    s3 = prs.slides.add_slide(blank)
    _style_bg(s3)
    _add_header(s3, "EBNF Nyelvtan és az 5 kötelező szerkezeti típus", "22 szabályos, balrekurzió-mentes LL(1) grammatika")
    _add_code_box(
        s3, 0.6, 1.4, 6.2, 5.4,
        "Részlet a 22 szabályos EBNF-ből",
        """program        ::= stmt_list EOF
stmt_list      ::= statement*
statement      ::= const_decl | var_decl | assign_stmt
                 | geofence_stmt | home_stmt | func_decl
                 | func_call_stmt | if_stmt | repeat_stmt
                 | command_stmt
if_stmt        ::= "if" condition block ( "else" block )?
repeat_stmt    ::= "repeat" expr block
command_stmt   ::= move_dir expr ( "speed" expr )?
                 | "photo" "(" STRING? ")"
                 | "waypoints" "[" point_list "]"
expr           ::= term ( ( "+" | "-" ) term )*
term           ::= factor ( ( "*" | "/" ) factor )*
factor         ::= "-" factor | "(" expr ")"
                 | UNIT_LITERAL | NUMBER | IDENT""",
        font_size=11,
    )
    _add_card(
        s3, 7.05, 1.4, 5.65, 5.4,
        "Az 5 kötelező szerkezet megfeleltetése",
        [
            "1. Szekvencia: const_decl, geofence_stmt, stmt_list (egymást követő utasítások).",
            "2. Választás: statement ::= ... | ..., move_dir ::= forward | back | up | down.",
            "3. Ismétlés: stmt_list ::= statement*, repeat expr block, param_list.",
            "4. Opcionális elem: (\"else\" block)?, (\"speed\" expr)?, STRING? a photo()-ban.",
            "5. Egymásba ágyazott blokkok: block ::= \"{\" stmt_list \"}\" (repeat -> func -> if).",
        ],
        font_size=14,
    )
    _add_footer(s3, 3)

    # --- 4. dia: Lexer és LL(1) Parser ---
    s4 = prs.slides.add_slide(blank)
    _style_bg(s4)
    _add_header(s4, "Lexikális és Szintaktikai Elemzés", "Külső parser-generátor nélkül, kézzel írt LL(1) Recursive Descent Parser")
    _add_card(
        s4, 0.6, 1.4, 5.9, 5.4,
        "Lexer (lexer.py)",
        [
            "Reguláris kifejezésekre épülő tokenizáló pontos (line, col) koordinátákkal.",
            "Egysoros (//) és többsoros (/* ... */) kommentek kezelése.",
            "Mértékegységes literálok felismerése: 50m, 90deg, 2.5s, 30%, 5mps.",
            "Lezáratlan blokkkomment és string esetén azonnali LexicalError pontos pozícióval.",
        ],
    )
    _add_card(
        s4, 6.8, 1.4, 5.9, 5.4,
        "LL(1) Parser & Panic-Mode Recovery (parser.py)",
        [
            "1 tokenes előretekintés (peek(1)): IDENT után '=' (AssignStmt) vagy '(' (FuncCallStmt).",
            "Operátor precedencia a grammatikába kódolva (unáris '-' > *, / > +, -).",
            "Panic-Mode Error Recovery: hiba után szinkronizál a következő kulcsszóig vagy '}'-ig.",
            "Egyetlen futtatás alatt több szintaktikai hibát is összegyűjt és megjelenít.",
        ],
    )
    _add_footer(s4, 4)

    # --- 5. dia: AST és Optimalizálás ---
    s5 = prs.slides.add_slide(blank)
    _style_bg(s5)
    _add_header(s5, "AST Felépítés és AST-to-AST Optimalizálás", "Constant Folding • Dead Code Elimination • Peephole Motion Merging")
    _add_code_box(
        s5, 0.6, 1.4, 5.9, 5.4,
        "Optimalizálás ELŐTT (.sky)",
        """let dist = 10m + 5m * 4
let spd = 100m / 10s

takeoff 25m
if 10m > 20m {
    forward 999m   // holt ág!
}
forward 20m speed spd
forward 15m speed spd
land""",
        font_size=13,
        text_color=WARN,
    )
    _add_code_box(
        s5, 6.8, 1.4, 5.9, 5.4,
        "Optimalizálás UTÁN (ASTOptimizer)",
        """let dist = 30m        // Constant Folding
let spd = 10mps       // DIST / TIME -> SPEED

takeoff 25m
// hamis if-ág és <=0 repeat eltávolítva (DCE)

forward 35m speed spd // Motion Merging (20m+15m)
land

// Statisztika: 3 konstans, 1 holt ág, 1 mozgás""",
        font_size=13,
        text_color=ACCENT_2,
    )
    _add_footer(s5, 5)

    # --- 6. dia: Szemantika és Kétirányú Backend ---
    s6 = prs.slides.add_slide(blank)
    _style_bg(s6)
    _add_header(s6, "Szemantikai Elemző és Kétirányú Backend", "Dimenzió-típusalgebra, statikus állapotgép és WPL/3D kimenetek")
    _add_card(
        s6, 0.6, 1.4, 5.9, 5.4,
        "Szemantikai Elemző (semantic.py)",
        [
            "Dimenziók: DIST, ANGLE, TIME, PCT, SPEED, SCALAR, STRING, BOOL, VOID.",
            "Algebra: DIST ± DIST -> DIST; DIST * SCALAR -> DIST; DIST / TIME -> SPEED.",
            "Tiltott műveletek: 40m + 90deg, battery < 20m, nullával osztás.",
            "Read-only telemetria (battery, altitude, heading) és const védelem.",
            "Statikus repülési állapotgép: takeoff előtti mozgás és max_alt túllépés tiltása.",
        ],
        font_size=14,
    )
    _add_card(
        s6, 6.8, 1.4, 5.9, 5.4,
        "3D Szimulátor és WPL Kódgenerátor",
        [
            "ENU 3D kinematika (x, y, z, yaw) és fizikai akkumulátor-modell.",
            "Futásidejű biztonság (RuntimeFlightError): geofence határ és < 5% akku védelem.",
            "QGC WPL 110 generátor: WGS84 GPS vetítés (6378137m Föld-sugár).",
            "MAVLink parancsok: 16 (Home/WP), 22 (Takeoff), 19 (Loiter), 2000 (Photo), 20 (RTL), 21 (Land).",
        ],
        font_size=14,
    )
    _add_footer(s6, 6)

    # --- 7. dia: Szimulációs eredmények ---
    s7 = prs.slides.add_slide(blank)
    _style_bg(s7)
    _add_header(s7, "Szimulációs Eredmények (mission_survey.sky)", "944.85 m repült út • 210.47 s idő • 62.68% maradék akku • 5 fotó")
    if SURVEY_PNG.exists():
        s7.shapes.add_picture(str(SURVEY_PNG), Inches(0.55), Inches(1.35), width=Inches(8.1))

    wpl_snippet = "QGC WPL 110\n..."
    if SURVEY_WPL.exists():
        wpl_lines = SURVEY_WPL.read_text(encoding="utf-8").splitlines()[:11]
        wpl_snippet = "\n".join(wpl_lines)
    _add_code_box(
        s7, 8.85, 1.35, 3.9, 5.45,
        "Generált QGC WPL 110 (.waypoints)",
        wpl_snippet,
        font_size=8,
    )
    _add_footer(s7, 7)

    # --- 8. dia: Tesztelés és hibakezelés ---
    s8 = prs.slides.add_slide(blank)
    _style_bg(s8)
    _add_header(s8, "Tesztelés és Rust/Clang Stílusú Hibadiagnosztika", "26 automatizált pytest teszteset (13 helyes + 13 hibás) — 100% PASS")
    _add_card(
        s8, 0.6, 1.4, 5.3, 5.4,
        "Tesztelési lefedettség (TESZTEK.md)",
        [
            "T01–T13 (Helyes): precedencia, repeat, if-else, függvények, mély beágyazás, opt, WPL.",
            "T14–T16 (Lexikális): '@' karakter, lezáratlan string, lezáratlan /* ... */.",
            "T17–T20 (Szintaktikai): hiányzó '=', lezáratlan '{', hibás geofence, üres waypoints [].",
            "T21–T24 (Szemantikai): m + deg, deklarálatlan változó, battery felülírás, takeoff előtti mozgás.",
            "T25–T26 (Futásidejű): geofence túllépés, kritikus akkumerülés (< 5%).",
        ],
        font_size=13,
    )
    _add_code_box(
        s8, 6.15, 1.4, 6.55, 5.4,
        "Rust/Clang stílusú hibaformázás (diagnostics.py)",
        """[Szemantikai hiba] Hiba (9. sor, 16. oszlop):
Inkompatibilis dimenziók a '+' műveletben:
DIST (m) + ANGLE (deg).
  --> examples\\err_semantic.sky:9:16
   |
 9 | let bad_expr = 40m + 90deg
   |                ^
   = Tipp: Összeadás és kivonás csak azonos
     dimenziók között végezhető.

[Futásidejű repülési hiba] Hiba:
Geofence vízszintes határ átlépve!""",
        font_size=11,
        text_color=WARN,
    )
    _add_footer(s8, 8)

    # --- 9. dia: Fejlesztési kihívások és megoldások ---
    s9 = prs.slides.add_slide(blank)
    _style_bg(s9)
    _add_header(s9, "Fejlesztési Kihívások és Megoldások", "Architekturális döntések az LL(1) elemzőtől a 3D szimulátorig")
    _add_card(
        s9, 0.6, 1.4, 3.85, 5.35,
        "1. LL(1) Előretekintés",
        [
            "Kihívás: Az IDENT-tel kezdődő sor lehet értékadás (x = 10m) vagy függvényhívás (f(10m)).",
            "Megoldás: peek(1) vizsgálata '=' vs '(' alapján, visszalépés (backtracking) nélkül.",
        ],
        font_size=14,
    )
    _add_card(
        s9, 4.72, 1.4, 3.85, 5.35,
        "2. Dimenziók & Függvények",
        [
            "Kihívás: A nyelvtanban a függvényparaméterek típus nélküliek, és a függvény deklarálható takeoff előtt.",
            "Megoldás: Polimorf paraméter-kezelés és requires_airborne ellenőrzés a hívás helyén.",
        ],
        font_size=14,
    )
    _add_card(
        s9, 8.85, 1.4, 3.85, 5.35,
        "3. Kinematikai Modell",
        [
            "Kihívás: Élő telemetriai feltételek (if battery < 20%) és WGS84 GPS koordináta-vetítés.",
            "Megoldás: Minden lépés után környezet-szinkronizáció és ENU -> WGS84 transzformáció.",
        ],
        font_size=14,
    )
    _add_footer(s9, 9)

    OUT_PPT.parent.mkdir(parents=True, exist_ok=True)
    prs.save(str(OUT_PPT))
    print(f"Prezentáció sikeresen legenerálva: {OUT_PPT}")


if __name__ == "__main__":
    generate_presentation()
