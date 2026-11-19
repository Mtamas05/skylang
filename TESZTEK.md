# SkyLang Automatizált Tesztjegyzőkönyv

Összesített eredmény: **26 / 26 teszteset sikeres (PASS)**.

| ID | Kategória | Bemenet | Elvárt eredmény | Tényleges eredmény | Státusz |
|---|---|---|---|---|---|
| T01 | Helyes | `takeoff 20m; land` | Sikeres futás, z=0m | Sikeres futás (út: 40.0m, akku: 98.0%, WPL: 4 sor) | **PASS** |
| T02 | Helyes | `let d = 10m + 5m * 4; takeoff 10m; forward d; land` | d=30m, x=30m | Sikeres futás (út: 50.0m, akku: 98.0%, WPL: 5 sor) | **PASS** |
| T03 | Helyes | `let neg = -(10m + 5m) * 2; takeoff 10m; forward -neg; land` | neg=-30m, x=30m | Sikeres futás (út: 50.0m, akku: 98.0%, WPL: 5 sor) | **PASS** |
| T04 | Helyes | `takeoff 15m; repeat 3 {;   forward 10m; }; land` | x=30m | Sikeres futás (út: 60.0m, akku: 97.5%, WPL: 7 sor) | **PASS** |
| T05 | Helyes | `takeoff 20m; if battery > 50% {;   forward 25m; } else {;   rt...` | then ág fut, x=25m | Sikeres futás (út: 65.0m, akku: 97.1%, WPL: 5 sor) | **PASS** |
| T06 | Helyes | `takeoff 20m; if altitude < 50m {;   up 10m; }; land` | Összes megtett út=60m | Sikeres futás (út: 60.0m, akku: 97.0%, WPL: 5 sor) | **PASS** |
| T07 | Helyes | `func leg(d, a) {;   turn a;   forward d; }; takeoff 20m; leg(2...` | y=20m, yaw=90deg | Sikeres futás (út: 60.0m, akku: 97.3%, WPL: 5 sor) | **PASS** |
| T08 | Helyes | `func snap(d) {;   if battery > 10% {;     forward d;     photo...` | x=20m, 2 fotó | Sikeres futás (út: 60.0m, akku: 96.8%, WPL: 8 sor) | **PASS** |
| T09 | Helyes | `takeoff 20m; forward 40m speed 4mps; photo(); photo("cimke"); ...` | 2 fotó, idő > 10s | Sikeres futás (út: 80.0m, akku: 96.1%, WPL: 7 sor) | **PASS** |
| T10 | Helyes | `takeoff 25m; waypoints [(20m, 0m), (20m, 20m)]; land` | x=20m, y=20m | Sikeres futás (út: 90.0m, akku: 96.1%, WPL: 6 sor) | **PASS** |
| T11 | Helyes | `takeoff 20m; forward 30m; turn 90deg; forward 40m; rth; land` | Visszatérés (0,0,0)-ba | Sikeres futás (út: 160.0m, akku: 93.8%, WPL: 7 sor) | **PASS** |
| T12 | Helyes | `let x = 10m + 5m * 2; takeoff 20m; if 10m > 20m {;   forward 5...` | Összevont 35m mozgás, holt ág törölve | Sikeres futás (út: 75.0m, akku: 96.8%, WPL: 5 sor) | **PASS** |
| T13 | Helyes | `home(lat: 46.5, lon: 24.5, alt: 300m); takeoff 30m; forward 40...` | QGC WPL 110 fejléc és MAVLink parancsok | Sikeres futás (út: 140.0m, akku: 94.2%, WPL: 6 sor) | **PASS** |
| T14 | Lexikális hiba | `let x = 10m @ 2` | LexicalError | LexicalError: Ismeretlen vagy érvénytelen karakter: '@' | **PASS** |
| T15 | Lexikális hiba | `takeoff 20m; photo("lezaratlan)` | LexicalError | LexicalError: Lezáratlan karakterlánc literál a fájl végén. | **PASS** |
| T16 | Lexikális hiba | `/* lezaratlan komment; takeoff 20m` | LexicalError | LexicalError: Lezáratlan többsoros blokkkomment ('/*'). | **PASS** |
| T17 | Szintaktikai hiba | `let x 10m` | SyntaxError | SyntaxError: Várt token: '=', helyette kapott: '10m'. | **PASS** |
| T18 | Szintaktikai hiba | `takeoff 20m; if battery > 10% {;   forward 10m` | SyntaxError | SyntaxError: Várt token: '}', helyette kapott: 'fájlvége (EOF)'. | **PASS** |
| T19 | Szintaktikai hiba | `geofence(width: 100m)` | SyntaxError | SyntaxError: Várt token: ',', helyette kapott: ')'. | **PASS** |
| T20 | Szintaktikai hiba | `takeoff 20m; waypoints []; land` | SyntaxError | SyntaxError: Várt token: '(', helyette kapott: ']'. | **PASS** |
| T21 | Szemantikai hiba | `let bad = 20m + 10deg` | SemanticError | SemanticError: Inkompatibilis dimenziók a '+' műveletben: DIST (m) + ANGLE (deg). | **PASS** |
| T22 | Szemantikai hiba | `takeoff 20m; forward unknown_dist; land` | SemanticError | SemanticError: Deklarálatlan azonosító: 'unknown_dist'. | **PASS** |
| T23 | Szemantikai hiba | `battery = 90%` | SemanticError | SemanticError: A csak olvasható telemetria-változó ('battery') nem módosítható. | **PASS** |
| T24 | Szemantikai hiba | `forward 10m; takeoff 20m; land` | SemanticError | SemanticError: A(z) 'forward' parancs nem hajtható végre felszállás ('takeoff') előtt. | **PASS** |
| T25 | Futásidejű hiba | `geofence(width: 100m, height: 100m, max_alt: 50m); takeoff 20m...` | RuntimeFlightError | RuntimeFlightError: Geofence vízszintes határ átlépve: (80.0m, 0.0m), engedélyezett: X in [-50, 50]m, Y in [-50, 50]m. | **PASS** |
| T26 | Futásidejű hiba | `takeoff 20m; hover 700s; land` | RuntimeFlightError | RuntimeFlightError: Kritikus akkumulátorszint (-6.60% < 5.0%). Kényszerleszállás szükséges. | **PASS** |
