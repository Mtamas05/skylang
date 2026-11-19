# SkyLang — Autonóm Drónküldetés és Telemetria DSL

A **SkyLang** egy domain-specifikus programozási nyelv (DSL), fordítóprogram-pipeline és 3D kinematikai szimulátor autonóm drónküldetések és repülésbiztonsági szabályok leírására. A rendszer külső parser-generátorok (ANTLR, PLY, Lark) használata **nélkül**, kézzel írt LL(1) elemzővel, dimenzió-típusrendszerrel, AST-to-AST optimalizálóval, valamint kétirányú backenddel (3D Matplotlib szimulátor és QGroundControl `QGC WPL 110` MAVLink kódgenerátor) valósítja meg a teljes fordítási láncot.

---

## 1. A nyelv célja és felhasználási területe

- **Autonóm repülési küldetések deklaratív/imperatív leírása:** felszállás, waypoint-navigáció, rácsos térképezés (lawnmower survey), fotódokumentáció és hazatérés (`rth`, `land`).
- **Fordítási idejű fizikai biztonság:** mértékegység-tudatos dimenzió-ellenőrzés (`m`, `deg`, `s`, `%`, `mps`) és statikus repülési állapotgép (`grounded` / `airborne`, `geofence` `max_alt` ellenőrzés).
- **Kettős végrehajtás:** 3D fizikai és energetikai szimuláció a küldetés validálására, valamint szabványos `QGC WPL 110` `.waypoints` fájl exportálása valós repülésvezérlők számára.

---

## 2. Lexikális elemek

| Kategória | Elemek |
|---|---|
| **Kulcsszavak** | `const`, `let`, `geofence`, `width`, `height`, `max_alt`, `home`, `lat`, `lon`, `alt`, `func`, `if`, `else`, `repeat`, `takeoff`, `land`, `rth`, `forward`, `back`, `up`, `down`, `speed`, `turn`, `hover`, `photo`, `waypoints` |
| **Operátorok** | Értékadás: `=`, aritmetika: `+`, `-`, `*`, `/`, összehasonlítás: `<`, `>`, `<=`, `>=`, `==`, `!=` |
| **Elválasztók** | `(`, `)`, `{`, `}`, `[`, `]`, `,`, `:` |
| **Literálok** | Egész és tizedes számok (`10`, `2.5`), mértékegységes literálok (`50m`, `90deg`, `2.5s`, `30%`, `5mps`), karakterláncok (`"cimke"`) |
| **Telemetria (read-only)** | `battery` (`PCT`), `altitude` (`DIST`), `heading` (`ANGLE`) |
| **Kommentek** | Egysoros `// ...` és többsoros `/* ... */` |

---

## 3. EBNF Grammatika (22 szabály, balrekurzió-mentes LL(1))

```ebnf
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
command_stmt   ::= "takeoff" expr | "land" | "rth"
                 | move_dir expr ( "speed" expr )?
                 | "turn" expr | "hover" expr
                 | "photo" "(" STRING? ")"
                 | "waypoints" "[" point_list "]"
move_dir       ::= "forward" | "back" | "up" | "down"
point_list     ::= point ( "," point )*
point          ::= "(" expr "," expr ")"
condition      ::= expr ( "<" | ">" | "<=" | ">=" | "==" | "!=" ) expr
expr           ::= term ( ( "+" | "-" ) term )*
term           ::= factor ( ( "*" | "/" ) factor )*
factor         ::= "-" factor | "(" expr ")" | UNIT_LITERAL | NUMBER | IDENT
```

### Az 5 kötelező nyelvi szerkezeti típus

| Szerkezeti típus | SkyLang EBNF példa | Szerep |
|---|---|---|
| **Szekvencia** | `const_decl`, `geofence_stmt`, `stmt_list` | Egymást követő utasítások és kötelező paraméter-sorrendek |
| **Választás** | `statement ::= ... \| ...`, `move_dir ::= "forward" \| ...` | Alternatív parancsok, irányok és operátorok |
| **Ismétlés** | `stmt_list ::= statement*`, `repeat_stmt`, `param_list` | Tetszőleges hosszúságú listák és `repeat` ciklusok |
| **Opcionális elem** | `( "else" block )?`, `( "speed" expr )?`, `STRING?` | Elhagyható `else` ág, sebesség-módosító, fotócímke |
| **Összetett / egymásba ágyazott blokk** | `block ::= "{" stmt_list "}"`, `if_stmt`, `func_decl` | Több szinten egymásba ágyazható blokkok és hatókörök |

---

## 4. A 4 lépcsős fordító-architektúra

```
Source (.sky) ──▶ Lexer ──▶ LL(1) Parser ──▶ Semantic & Dimension Analyzer ──▶ AST Optimizer ──▶ [3D Simulator | QGC WPL 110]
```

1. **Frontend (`lexer.py`, `parser.py`, `ast_nodes.py`, `diagnostics.py`):**
   - Regex alapú tokenizálás pontos `(line, col)` pozíciókkal.
   - Kézzel írt LL(1) Recursive Descent Parser `peek(1)` előretekintéssel (`IDENT = ...` vs `IDENT(...)`) és Panic-Mode Error Recovery-vel.
   - Rust/Clang stílusú magyar nyelvű hibadiagnosztika (`^` aláhúzással és javítási tippel).
2. **Szemantikai és dimenzió-elemző (`semantic.py`):**
   - Beágyazott hatókörök (`Scope`), read-only telemetria (`battery`, `altitude`, `heading`), `const` védelem.
   - Dimenzió-algebra: `DIST +/- DIST -> DIST`, `DIST * SCALAR -> DIST`, `DIST / TIME -> SPEED`, inkompatibilis műveletek (`m + deg`) tiltása.
   - Statikus repülési állapotgép (`grounded` / `airborne`, `max_alt` ellenőrzés).
3. **AST-to-AST Optimalizáló (`optimizer.py`):**
   - **Constant Folding:** konstans kifejezések (`10m + 5m * 4 -> 30m`) és összehasonlítások kiértékelése.
   - **Dead Code Elimination:** konstans hamis/igaz `if` ágak és `<= 0` iterációjú `repeat` ciklusok eltávolítása.
   - **Peephole Motion Merging:** azonos irányú és sebességű egymást követő `MoveCmd` utasítások összevonása.
4. **Kétirányú Backend (`interpreter.py`, `visualizer.py`, `wpl_compiler.py`):**
   - **3D Szimulátor:** ENU koordináta-rendszer, akkumulátor-fogyasztási modell, valós idejű geofence és `< 5%` akku védelem (`RuntimeFlightError`).
   - **Vizualizáció:** kétpaneles Matplotlib ábra (3D pálya geofence-szel + akkumulátor/magasság időprofil).
   - **WPL Generátor:** `QGC WPL 110` `.waypoints` fájl WGS84 GPS vetítéssel (`MAVLink 16, 19, 20, 21, 22, 2000`).

---

## 5. Telepítés és CLI használat

```powershell
# Virtuális környezet aktiválása (Windows)
.\.venv\Scripts\Activate.ps1

# Szintaxisfa (AST) és Graphviz .dot export
python -m skylang.main examples/mission_full.sky --ast
python -m skylang.main examples/mission_full.sky --dot

# Teljes pipeline: optimalizálás + 3D szimuláció + WPL export + PNG mentés
python -m skylang.main examples/mission_survey.sky --opt --sim --wpl --save-plot output/survey.png --no-show

# Automatizált tesztek és jegyzőkönyv generálása
pytest -v
python tests/generate_report.py
```
