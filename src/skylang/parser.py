from __future__ import annotations

from typing import Optional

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
    LandCmd,
    Literal,
    MoveCmd,
    PhotoCmd,
    Point,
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
from skylang.diagnostics import DiagnosticEngine, SyntaxError
from skylang.tokens import Token, TokenType


_STMT_START_KEYWORDS: frozenset[TokenType] = frozenset(
    {
        TokenType.CONST,
        TokenType.LET,
        TokenType.GEOFENCE,
        TokenType.HOME,
        TokenType.FUNC,
        TokenType.IF,
        TokenType.REPEAT,
        TokenType.TAKEOFF,
        TokenType.LAND,
        TokenType.RTH,
        TokenType.FORWARD,
        TokenType.BACK,
        TokenType.UP,
        TokenType.DOWN,
        TokenType.TURN,
        TokenType.HOVER,
        TokenType.PHOTO,
        TokenType.WAYPOINTS,
    }
)

_MOVE_DIR_TOKENS: dict[TokenType, str] = {
    TokenType.FORWARD: "forward",
    TokenType.BACK: "back",
    TokenType.UP: "up",
    TokenType.DOWN: "down",
}

_COMP_OPS: dict[TokenType, str] = {
    TokenType.LT: "<",
    TokenType.GT: ">",
    TokenType.LE: "<=",
    TokenType.GE: ">=",
    TokenType.EQ: "==",
    TokenType.NE: "!=",
}


class Parser:
    """Kézzel írt LL(1) Recursive Descent Parser a SkyLang nyelvhez."""

    def __init__(
        self,
        tokens: list[Token],
        diagnostics: Optional[DiagnosticEngine] = None,
    ) -> None:
        self.tokens = tokens
        self.diagnostics = diagnostics
        self.pos = 0
        self.errors: list[SyntaxError] = []

    def current(self) -> Token:
        """Az aktuális token visszaadása."""
        return self.peek(0)

    def peek(self, offset: int = 0) -> Token:
        """Előretekintés adott számú tokennel (alapértelmezés szerint 0)."""
        idx = self.pos + offset
        if idx >= len(self.tokens):
            return self.tokens[-1]
        return self.tokens[idx]

    def advance(self) -> Token:
        """Aktuális token elfogyasztása és továbblépés."""
        tok = self.current()
        if tok.type != TokenType.EOF:
            self.pos += 1
        return tok

    def _error_at(
        self,
        tok: Token,
        message: str,
        hint: Optional[str] = None,
    ) -> SyntaxError:
        length = max(1, len(tok.lexeme)) if tok.lexeme else 1
        return SyntaxError(
            message=message,
            line=tok.line,
            col=tok.col,
            length=length,
            hint=hint,
        )

    def _expect(
        self,
        token_type: TokenType,
        expected_desc: str,
        hint: Optional[str] = None,
    ) -> Token:
        tok = self.current()
        if tok.type == token_type:
            return self.advance()
        got = tok.lexeme if tok.lexeme else "fájlvége (EOF)"
        raise self._error_at(
            tok,
            f"Várt token: {expected_desc}, helyette kapott: {got!r}.",
            hint=hint,
        )

    def _record_error(self, err: SyntaxError) -> None:
        self.errors.append(err)
        if self.diagnostics is not None:
            self.diagnostics.report(err)

    def _synchronize(self, start_pos: int, stop_on_rbrace: bool) -> None:
        """Panic-Mode Error Recovery: szinkronizálás a következő utasításig vagy blokkzáróig."""
        if self.pos == start_pos and self.current().type != TokenType.EOF:
            self.advance()

        while self.current().type != TokenType.EOF:
            tok_type = self.current().type
            if tok_type == TokenType.RBRACE:
                if stop_on_rbrace:
                    return
                self.advance()
                continue
            if tok_type in _STMT_START_KEYWORDS:
                return
            self.advance()

    def parse(self) -> Program:
        """program ::= stmt_list EOF"""
        start_tok = self.current()
        statements = self._parse_stmt_list(stop_on_rbrace=False)
        if self.current().type != TokenType.EOF:
            tok = self.current()
            self._record_error(
                self._error_at(
                    tok,
                    f"Váratlan token a program végén: {tok.lexeme!r}.",
                    hint="Ellenőrizd a felesleges zárójeleket vagy utasításokat.",
                )
            )
        return Program(statements=statements, line=start_tok.line, col=start_tok.col)

    def _parse_stmt_list(self, stop_on_rbrace: bool) -> list[Stmt]:
        """stmt_list ::= statement*"""
        stmts: list[Stmt] = []
        while self.current().type != TokenType.EOF:
            if stop_on_rbrace and self.current().type == TokenType.RBRACE:
                break
            start_pos = self.pos
            try:
                stmts.append(self._parse_statement())
            except SyntaxError as err:
                self._record_error(err)
                self._synchronize(start_pos, stop_on_rbrace=stop_on_rbrace)
        return stmts

    def _parse_statement(self) -> Stmt:
        """statement ::= const_decl | var_decl | assign_stmt | geofence_stmt
        | home_stmt | func_decl | func_call_stmt | if_stmt | repeat_stmt | command_stmt
        """
        tok = self.current()
        tt = tok.type

        if tt == TokenType.CONST:
            return self._parse_const_decl()
        if tt == TokenType.LET:
            return self._parse_var_decl()
        if tt == TokenType.GEOFENCE:
            return self._parse_geofence_stmt()
        if tt == TokenType.HOME:
            return self._parse_home_stmt()
        if tt == TokenType.FUNC:
            return self._parse_func_decl()
        if tt == TokenType.IF:
            return self._parse_if_stmt()
        if tt == TokenType.REPEAT:
            return self._parse_repeat_stmt()
        if tt == TokenType.IDENT:
            next_tok = self.peek(1)
            if next_tok.type == TokenType.ASSIGN:
                return self._parse_assign_stmt()
            if next_tok.type == TokenType.LPAREN:
                return self._parse_func_call_stmt()
            raise self._error_at(
                next_tok,
                f"Érvénytelen utasítás az azonosító ({tok.lexeme!r}) után: {next_tok.lexeme!r}.",
                hint="Az azonosító után '=' (értékadás) vagy '(' (függvényhívás) várható.",
            )
        if tt in (
            TokenType.TAKEOFF,
            TokenType.LAND,
            TokenType.RTH,
            TokenType.FORWARD,
            TokenType.BACK,
            TokenType.UP,
            TokenType.DOWN,
            TokenType.TURN,
            TokenType.HOVER,
            TokenType.PHOTO,
            TokenType.WAYPOINTS,
        ):
            return self._parse_command_stmt()

        got = tok.lexeme if tok.lexeme else "fájlvége (EOF)"
        raise self._error_at(
            tok,
            f"Váratlan token utasítás kezdetén: {got!r}.",
            hint="Adj meg érvényes kulcsszót (pl. let, const, takeoff, forward, if) vagy azonosítót.",
        )

    def _parse_const_decl(self) -> ConstDecl:
        """const_decl ::= "const" IDENT "=" expr"""
        kw = self._expect(TokenType.CONST, "'const'")
        ident = self._expect(
            TokenType.IDENT,
            "konstans azonosító",
            hint="Adj meg egy érvényes változónevet a 'const' után.",
        )
        self._expect(
            TokenType.ASSIGN,
            "'='",
            hint="Használj '=' operátort a konstans értékadásához.",
        )
        value = self._parse_expr()
        return ConstDecl(name=ident.lexeme, value=value, line=kw.line, col=kw.col)

    def _parse_var_decl(self) -> VarDecl:
        """var_decl ::= "let" IDENT "=" expr"""
        kw = self._expect(TokenType.LET, "'let'")
        ident = self._expect(
            TokenType.IDENT,
            "változó azonosító",
            hint="Adj meg egy érvényes változónevet a 'let' után.",
        )
        self._expect(
            TokenType.ASSIGN,
            "'='",
            hint="Használj '=' operátort a változó inicializálásához.",
        )
        value = self._parse_expr()
        return VarDecl(name=ident.lexeme, value=value, line=kw.line, col=kw.col)

    def _parse_assign_stmt(self) -> AssignStmt:
        """assign_stmt ::= IDENT "=" expr"""
        ident = self._expect(TokenType.IDENT, "változó azonosító")
        self._expect(TokenType.ASSIGN, "'='")
        value = self._parse_expr()
        return AssignStmt(name=ident.lexeme, value=value, line=ident.line, col=ident.col)

    def _parse_geofence_stmt(self) -> GeofenceStmt:
        """geofence_stmt ::= "geofence" "(" "width" ":" expr "," "height" ":" expr "," "max_alt" ":" expr ")" """
        kw = self._expect(TokenType.GEOFENCE, "'geofence'")
        self._expect(TokenType.LPAREN, "'('", hint="A geofence paramétereit '(' és ')' közé kell tenni.")
        self._expect(TokenType.WIDTH, "'width'")
        self._expect(TokenType.COLON, "':'")
        width = self._parse_expr()
        self._expect(TokenType.COMMA, "','")
        self._expect(TokenType.HEIGHT, "'height'")
        self._expect(TokenType.COLON, "':'")
        height = self._parse_expr()
        self._expect(TokenType.COMMA, "','")
        self._expect(TokenType.MAX_ALT, "'max_alt'")
        self._expect(TokenType.COLON, "':'")
        max_alt = self._parse_expr()
        self._expect(TokenType.RPAREN, "')'")
        return GeofenceStmt(
            width=width, height=height, max_alt=max_alt, line=kw.line, col=kw.col
        )

    def _parse_home_stmt(self) -> HomeStmt:
        """home_stmt ::= "home" "(" "lat" ":" expr "," "lon" ":" expr "," "alt" ":" expr ")" """
        kw = self._expect(TokenType.HOME, "'home'")
        self._expect(TokenType.LPAREN, "'('", hint="A home paramétereit '(' és ')' közé kell tenni.")
        self._expect(TokenType.LAT, "'lat'")
        self._expect(TokenType.COLON, "':'")
        lat = self._parse_expr()
        self._expect(TokenType.COMMA, "','")
        self._expect(TokenType.LON, "'lon'")
        self._expect(TokenType.COLON, "':'")
        lon = self._parse_expr()
        self._expect(TokenType.COMMA, "','")
        self._expect(TokenType.ALT, "'alt'")
        self._expect(TokenType.COLON, "':'")
        alt = self._parse_expr()
        self._expect(TokenType.RPAREN, "')'")
        return HomeStmt(lat=lat, lon=lon, alt=alt, line=kw.line, col=kw.col)

    def _parse_func_decl(self) -> FuncDecl:
        """func_decl ::= "func" IDENT "(" param_list? ")" block"""
        kw = self._expect(TokenType.FUNC, "'func'")
        name_tok = self._expect(TokenType.IDENT, "függvénynév")
        self._expect(TokenType.LPAREN, "'('")
        params: list[str] = []
        if self.current().type != TokenType.RPAREN:
            params = self._parse_param_list()
        self._expect(TokenType.RPAREN, "')'")
        body = self._parse_block()
        return FuncDecl(
            name=name_tok.lexeme, params=params, body=body, line=kw.line, col=kw.col
        )

    def _parse_param_list(self) -> list[str]:
        """param_list ::= IDENT ( "," IDENT )*"""
        params = [self._expect(TokenType.IDENT, "paraméternév").lexeme]
        while self.current().type == TokenType.COMMA:
            self.advance()
            params.append(self._expect(TokenType.IDENT, "paraméternév").lexeme)
        return params

    def _parse_func_call_stmt(self) -> FuncCallStmt:
        """func_call_stmt ::= IDENT "(" arg_list? ")" """
        name_tok = self._expect(TokenType.IDENT, "függvénynév")
        self._expect(TokenType.LPAREN, "'('")
        args: list[Expr] = []
        if self.current().type != TokenType.RPAREN:
            args = self._parse_arg_list()
        self._expect(TokenType.RPAREN, "')'")
        return FuncCallStmt(
            name=name_tok.lexeme, args=args, line=name_tok.line, col=name_tok.col
        )

    def _parse_arg_list(self) -> list[Expr]:
        """arg_list ::= expr ( "," expr )*"""
        args = [self._parse_expr()]
        while self.current().type == TokenType.COMMA:
            self.advance()
            args.append(self._parse_expr())
        return args

    def _parse_block(self) -> list[Stmt]:
        """block ::= "{" stmt_list "}" """
        self._expect(TokenType.LBRACE, "'{'", hint="A blokkot '{' karakterrel kell megnyitni.")
        stmts = self._parse_stmt_list(stop_on_rbrace=True)
        self._expect(TokenType.RBRACE, "'}'", hint="Zárd le a blokkot '}' karakterrel.")
        return stmts

    def _parse_if_stmt(self) -> IfStmt:
        """if_stmt ::= "if" condition block ( "else" block )?"""
        kw = self._expect(TokenType.IF, "'if'")
        condition = self._parse_condition()
        then_body = self._parse_block()
        else_body: Optional[list[Stmt]] = None
        if self.current().type == TokenType.ELSE:
            self.advance()
            else_body = self._parse_block()
        return IfStmt(
            condition=condition,
            then_body=then_body,
            else_body=else_body,
            line=kw.line,
            col=kw.col,
        )

    def _parse_repeat_stmt(self) -> RepeatStmt:
        """repeat_stmt ::= "repeat" expr block"""
        kw = self._expect(TokenType.REPEAT, "'repeat'")
        count = self._parse_expr()
        body = self._parse_block()
        return RepeatStmt(count=count, body=body, line=kw.line, col=kw.col)

    def _parse_command_stmt(self) -> Stmt:
        """command_stmt ::= "takeoff" expr | "land" | "rth"
        | move_dir expr ( "speed" expr )? | "turn" expr | "hover" expr
        | "photo" "(" STRING? ")" | "waypoints" "[" point_list "]"
        """
        tok = self.current()
        tt = tok.type

        if tt == TokenType.TAKEOFF:
            self.advance()
            alt = self._parse_expr()
            return TakeoffCmd(altitude=alt, line=tok.line, col=tok.col)

        if tt == TokenType.LAND:
            self.advance()
            return LandCmd(line=tok.line, col=tok.col)

        if tt == TokenType.RTH:
            self.advance()
            return RthCmd(line=tok.line, col=tok.col)

        if tt in _MOVE_DIR_TOKENS:
            direction = _MOVE_DIR_TOKENS[tt]
            self.advance()
            distance = self._parse_expr()
            speed: Optional[Expr] = None
            if self.current().type == TokenType.SPEED:
                self.advance()
                speed = self._parse_expr()
            return MoveCmd(
                direction=direction,
                distance=distance,
                speed=speed,
                line=tok.line,
                col=tok.col,
            )

        if tt == TokenType.TURN:
            self.advance()
            angle = self._parse_expr()
            return TurnCmd(angle=angle, line=tok.line, col=tok.col)

        if tt == TokenType.HOVER:
            self.advance()
            duration = self._parse_expr()
            return HoverCmd(duration=duration, line=tok.line, col=tok.col)

        if tt == TokenType.PHOTO:
            self.advance()
            self._expect(TokenType.LPAREN, "'('", hint="A photo parancs után '(' ')' szükséges.")
            label: Optional[str] = None
            if self.current().type == TokenType.STRING:
                str_tok = self.advance()
                label = str(str_tok.value)
            self._expect(TokenType.RPAREN, "')'")
            return PhotoCmd(label=label, line=tok.line, col=tok.col)

        if tt == TokenType.WAYPOINTS:
            self.advance()
            self._expect(TokenType.LBRACKET, "'['", hint="A waypoints pontlistáját '[' és ']' közé kell tenni.")
            points = self._parse_point_list()
            self._expect(TokenType.RBRACKET, "']'")
            return WaypointsCmd(points=points, line=tok.line, col=tok.col)

        raise self._error_at(tok, f"Ismeretlen repülési parancs: {tok.lexeme!r}.")

    def _parse_point_list(self) -> list[Point]:
        """point_list ::= point ( "," point )*"""
        points = [self._parse_point()]
        while self.current().type == TokenType.COMMA:
            self.advance()
            points.append(self._parse_point())
        return points

    def _parse_point(self) -> Point:
        """point ::= "(" expr "," expr ")" """
        lparen = self._expect(TokenType.LPAREN, "'('")
        x = self._parse_expr()
        self._expect(TokenType.COMMA, "','")
        y = self._parse_expr()
        self._expect(TokenType.RPAREN, "')'")
        return Point(x=x, y=y, line=lparen.line, col=lparen.col)

    def _parse_condition(self) -> Condition:
        """condition ::= expr ( "<" | ">" | "<=" | ">=" | "==" | "!=" ) expr"""
        left = self._parse_expr()
        op_tok = self.current()
        if op_tok.type not in _COMP_OPS:
            raise self._error_at(
                op_tok,
                f"Összehasonlító operátor várható (<, >, <=, >=, ==, !=), kapott: {op_tok.lexeme!r}.",
                hint="Adj meg egy érvényes összehasonlító operátort a feltételben.",
            )
        op = _COMP_OPS[op_tok.type]
        self.advance()
        right = self._parse_expr()
        return Condition(left=left, op=op, right=right, line=left.line, col=left.col)

    def _parse_expr(self) -> Expr:
        """expr ::= term ( ( "+" | "-" ) term )*"""
        node = self._parse_term()
        while self.current().type in (TokenType.PLUS, TokenType.MINUS):
            op_tok = self.advance()
            right = self._parse_term()
            node = BinaryExpr(
                left=node,
                op=op_tok.lexeme,
                right=right,
                line=node.line,
                col=node.col,
            )
        return node

    def _parse_term(self) -> Expr:
        """term ::= factor ( ( "*" | "/" ) factor )*"""
        node = self._parse_factor()
        while self.current().type in (TokenType.STAR, TokenType.SLASH):
            op_tok = self.advance()
            right = self._parse_factor()
            node = BinaryExpr(
                left=node,
                op=op_tok.lexeme,
                right=right,
                line=node.line,
                col=node.col,
            )
        return node

    def _parse_factor(self) -> Expr:
        """factor ::= "-" factor | "(" expr ")" | UNIT_LITERAL | NUMBER | IDENT"""
        tok = self.current()
        tt = tok.type

        if tt == TokenType.MINUS:
            self.advance()
            operand = self._parse_factor()
            return UnaryExpr(op="-", operand=operand, line=tok.line, col=tok.col)

        if tt == TokenType.LPAREN:
            self.advance()
            inner = self._parse_expr()
            self._expect(TokenType.RPAREN, "')'")
            return inner

        if tt == TokenType.UNIT_LITERAL:
            self.advance()
            assert tok.value is not None
            return Literal(
                value=tok.value, unit=tok.unit, line=tok.line, col=tok.col
            )

        if tt == TokenType.NUMBER:
            self.advance()
            assert tok.value is not None
            return Literal(value=tok.value, unit=None, line=tok.line, col=tok.col)

        if tt == TokenType.IDENT:
            self.advance()
            return Identifier(name=tok.lexeme, line=tok.line, col=tok.col)

        got = tok.lexeme if tok.lexeme else "fájlvége (EOF)"
        raise self._error_at(
            tok,
            f"Kifejezés (szám, mértékegységes literál, azonosító vagy '(') várható, kapott: {got!r}.",
            hint="Ellenőrizd, hogy nem hiányzik-e egy operandus a kifejezésből.",
        )
