# SkyLang Compiler & 3D Simulator - Workspace Rules

## 1. Projekt Celja es Kontextus
Ez egy egyetemi Formalis Nyelvek es Forditoprogramok projekt (10-es erdemjegy celzassal).
A SkyLang egy domain-specifikus nyelv (DSL) autonom dronkuldtesek es telemetriai szabalyok leirasara.
A rendszer egy teljes forditoprogram-pipeline-t valosit meg kulso parser-generatorok (ANTLR/PLY/Lark) hasznalata NELKUL:
Source (.sky) -> Lexer -> LL(1) Parser -> AST -> Semantic & Dimension Analyzer -> AST Optimizer -> [3D Simulator Interpreter | QGC WPL 110 Waypoint Compiler]

## 2. Kodolasi es Architektura Szabalyok
- Nyelv es stilus: Python 3.10+, szigoru tipusannotaciok (typing, dataclasses, enum), tiszta, tomor kod felesleges kommentek nelkul.
- Csomagstruktura: Minden import abszolut skylang.<modul> formatumu legyen (src/skylang/).
- Hibakezeles: Soha ne dobjunk kezeletlen Python tracebacket a felhasznalonak. Minden lexikalis, szintaktikai, szemantikai es futasideju hibat a diagnostics.py formazojan keresztul jelenitsunk meg (hibakategoria, sor, oszlop, forraskod-sor alahuzasa ^ karakterekkel, valamint javitasi tipp).
- Nyelvhasznalat: A diagnosztikai uzenetek, a CLI kimenet es a dokumentacio magyar nyelvu legyen, a kodbeli osztaly- es valtozonevek angolok.

## 3. Kotelezo EBNF Grammatika (22 szabaly, balrekurzio-mentes LL(1))
A parsernek pontosan ezt a grammatikat kell megvalositania:

    program        ::= stmt_list EOF
    stmt_list      ::= statement*
    statement      ::= const_decl | var_decl | assign_stmt | geofence_stmt | home_stmt
                     | func_decl | func_call_stmt | if_stmt | repeat_stmt | command_stmt
    const_decl     ::= "const" IDENT "=" expr
    var_decl       ::= "let" IDENT "=" expr
    assign_stmt    ::= IDENT "=" expr
    geofence_stmt  ::= "geofence" "(" "width" ":" expr "," "height" ":" expr "," "max_alt" ":" expr ")"
    home_stmt      ::= "home" "(" "lat" ":" expr "," "lon" ":" expr "," "alt" ":" expr ")"
    func_decl      ::= "func" IDENT "(" param_list? ")" block
    param_list     ::= IDENT ( "," IDENT )*
    func_call_stmt ::= IDENT "(" arg_list? ")"
    arg_list       ::= expr ( "," expr )*
    block          ::= "{" stmt_list "}"
    if_stmt        ::= "if" condition block ( "else" block )?
    repeat_stmt    ::= "repeat" expr block
    command_stmt   ::= "takeoff" expr
                     | "land"
                     | "rth"
                     | move_dir expr ( "speed" expr )?
                     | "turn" expr
                     | "hover" expr
                     | "photo" "(" STRING? ")"
                     | "waypoints" "[" point_list "]"
    move_dir       ::= "forward" | "back" | "up" | "down"
    point_list     ::= point ( "," point )*
    point          ::= "(" expr "," expr ")"
    condition      ::= expr ( "<" | ">" | "<=" | ">=" | "==" | "!=" ) expr
    expr           ::= term ( ( "+" | "-" ) term )*
    term           ::= factor ( ( "*" | "/" ) factor )*
    factor         ::= "-" factor | "(" expr ")" | UNIT_LITERAL | NUMBER | IDENT

## 4. Technikai Kovetelmenyek Modulonkent
1. Lexer (lexer.py):
   - Kezeli a // egysoros es /* ... */ tobbsoros kommenteket (lezaratlan blokkkomment es string eseten LexicalError-t dob pontos sor/oszlop pozicioval).
   - Felismeri az egesz es tizedes szamokat (\d+(\.\d+)?), valamint a mertekegyseges literalokat (50m, 90deg, 2.5s, 30%, 5mps).
   - Minden tokenhez pontos (line, column) koordinatat csatol.
2. Parser (parser.py):
   - Kezzel irt LL(1) Recursive Descent Parser.
   - Az IDENT-tel kezdodo utasitasoknal 1 tokenes eloretekintessel (peek(1)) dont assign_stmt (=) es func_call_stmt (() kozott.
   - Panic-Mode Error Recovery: hiba eseten rogziti a SyntaxError-t, majd szinkronizal a kovetkezo utasitas-kezdo kulcsszoig vagy } blokkzaroig, igy egy futtatas alatt tobb szintaktikai hibat is jelent.
3. AST (ast_nodes.py):
   - Minden csomopont orzi a forraspoziciot (line, col).
   - Tartalmaz format_ast() ASCII fa-kirajzolot es to_dot() Graphviz .dot exportot.
4. Szemantikai elemzo (semantic.py):
   - Szimbolumtabla beagyazott hatokorokkel (Scope). Konstansok (const) felulirasa tiltott.
   - Beepitett, csak olvashato (read-only) globalis telemetria-valtozok elore feltoltve: battery (PCT), altitude (DIST), heading (ANGLE). Ezek modositasa assign_stmt-tel SemanticError.
   - Dimenzio-tipusellenorzes: DIST (m), ANGLE (deg), TIME (s), PCT (%), SPEED (mps vagy DIST / TIME), SCALAR.
   - Szabalyok: DIST +/- DIST -> DIST; ANGLE +/- ANGLE -> ANGLE; TIME +/- TIME -> TIME; PCT +/- PCT -> PCT; DIST * SCALAR vagy SCALAR * DIST -> DIST; DIST / TIME -> SPEED; egyeb inkompatibilis muveletek (pl. DIST + ANGLE) -> SemanticError.
   - Statikus repulesi allapotgep: mozgásparancs tiltasa takeoff elott, statikus max_alt tullepes jelzese.
5. AST Optimalizalo (optimizer.py):
   - Constant Folding: konstans literalokbol allo aritmetikai kifejezesek (pl. 10m + 5m * 4 -> 30m) es osszehasonlitasok kiertekelese forditasi idoben.
   - Dead Code Elimination: konstans hamis if agak elhagyasa (es konstans igaz if agak kibontasa).
   - Peephole Motion Merging: egy blokkon belul egymast kozvetlenul koveto, azonos iranyu es azonos sebessegu mozgásparancsok (pl. forward 20m majd forward 15m) osszevonasa (forward 35m).
6. Backend (interpreter.py, visualizer.py, wpl_compiler.py):
   - Interpreter: 3D kinematikai szimulacio (x, y, z, yaw, battery, flight_log). Alapertelmezett geofence (width: 500m, height: 500m, max_alt: 120m) es home (lat: 46.5456, lon: 24.5625, alt: 320m), ha a script nem ad meg mast. Futasideju geofence vagy alacsony akku (< 5%) eseten RuntimeFlightError.
   - Visualizer: Matplotlib 2-paneles ablak/PNG export (bal oldalon 3D repulesi palya geofence kerettel es fotopontokkal, jobb oldalon akkumulator % es magassag profil).
   - WPL Compiler: QGC WPL 110 formatumu .waypoints fajl generalasa WGS84 GPS koordinata-transzformacioval (MAVLink parancsok: 22 Takeoff, 16 Waypoint, 20 RTL, 21 Land).