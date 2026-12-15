class Token:
    def __init__(self, tipo: str, lexema: str, fila: int, columna: int):
        self.tipo = tipo
        self.lexema = lexema
        self.fila = fila
        self.columna = columna

    def __repr__(self) -> str:
        return f"Token(tipo={self.tipo!r}, lexema={self.lexema!r}, fila={self.fila}, col={self.columna})"


class ErrorReporte:
    def __init__(self, categoria: str, lexema: str, descripcion: str, fila: int, columna: int):
        self.categoria = categoria
        self.lexema = lexema
        self.descripcion = descripcion
        self.fila = fila
        self.columna = columna

    def __repr__(self) -> str:
        return (
            f"ErrorReporte(cat={self.categoria!r}, lexema={self.lexema!r}, "
            f"fila={self.fila}, col={self.columna}, desc={self.descripcion!r})"
        )

class AnalizadorLexicoAFD:
    SIMBOLOS = {
        "{": "LLAVE_ABRE",
        "}": "LLAVE_CIERRA",
        "[": "CORCHETE_ABRE",
        "]": "CORCHETE_CIERRA",
        ":": "DOS_PUNTOS",
        ";": "PUNTO_COMA",
    }

    def __init__(self, texto: str):
        self.texto = texto
        self.longitud = len(texto)
        self.pos = 0
        self.fila = 1
        self.columna = 1
        self.tokens = []
        self.errores = []

    def _actual(self):
        if self.pos < self.longitud:
            return self.texto[self.pos]
        return None

    def _avanzar(self):
        ch = self._actual()
        if ch is None:
            return None
        self.pos += 1
        if ch == "\n":
            self.fila += 1
            self.columna = 1
        else:
            self.columna += 1
        return ch

    def _es_digito(self, ch) -> bool:
        return ch is not None and "0" <= ch <= "9"

    def analizar(self):
        self.tokens = []
        self.errores = []
        self.pos = 0
        self.fila = 1
        self.columna = 1

        while self.pos < self.longitud:
            ch = self._actual()

            # 1. Espacios y saltos de línea
            if ch in (" ", "\t", "\r", "\n"):
                if ch == "\r" and self.pos + 1 < self.longitud and self.texto[self.pos + 1] == "\n":
                    self.pos += 1  # Consumimos '\r' extra antes de avanzar '\n'
                self._avanzar()
                continue

            # 2. Delimitadores simples
            if ch in self.SIMBOLOS:
                tipo = self.SIMBOLOS[ch]
                f_ini, c_ini = self.fila, self.columna
                self._avanzar()
                self.tokens.append(Token(tipo, ch, f_ini, c_ini))
                continue

            # 3. Cadena entre comillas dobles
            if ch == '"':
                f_ini, c_ini = self.fila, self.columna
                lexema = self._avanzar()  # consume '"' inicial
                cerrada = False

                while self.pos < self.longitud:
                    actual = self._actual()
                    if actual == "\n":
                        break
                    lexema += self._avanzar()
                    if actual == '"':
                        cerrada = True
                        break

                if cerrada:
                    # Guardamos el contenido interno sin las comillas externas
                    contenido = lexema[1:-1]
                    self.tokens.append(Token("CADENA", contenido, f_ini, c_ini))
                else:
                    self.errores.append(
                        ErrorReporte(
                            "LEXICO",
                            lexema,
                            "Cadena sin cerrar o con salto de línea no permitido",
                            f_ini,
                            c_ini,
                        )
                    )
                continue

            # 4. Números (enteros o decimales, con signo '-' opcional)
            if ch == "-" or self._es_digito(ch):
                f_ini, c_ini = self.fila, self.columna
                lexema = ""
                error_num = False

                if ch == "-":
                    lexema += self._avanzar()
                    if not self._es_digito(self._actual()):
                        self.errores.append(
                            ErrorReporte(
                                "LEXICO",
                                lexema,
                                "Signo '-' sin dígitos numéricos válidos",
                                f_ini,
                                c_ini,
                            )
                        )
                        continue

                while self._es_digito(self._actual()):
                    lexema += self._avanzar()

                if self._actual() == ".":
                    lexema += self._avanzar()
                    if not self._es_digito(self._actual()):
                        error_num = True
                    while self._es_digito(self._actual()):
                        lexema += self._avanzar()

                # Si después del número vienen más puntos decimales pegados (ej. 1.2.3)
                while self._actual() == ".":
                    error_num = True
                    lexema += self._avanzar()
                    while self._es_digito(self._actual()):
                        lexema += self._avanzar()

                if error_num:
                    self.errores.append(
                        ErrorReporte(
                            "LEXICO",
                            lexema,
                            "Número decimal mal formado",
                            f_ini,
                            c_ini,
                        )
                    )
                else:
                    self.tokens.append(Token("NUMERO", lexema, f_ini, c_ini))
                continue

            # 5. Cualquier otro carácter no reconocido
            f_ini, c_ini = self.fila, self.columna
            malo = self._avanzar()
            self.errores.append(
                ErrorReporte(
                    "LEXICO",
                    malo,
                    f"Carácter no válido en LSON: '{malo}'",
                    f_ini,
                    c_ini,
                )
            )

        return self.tokens, self.errores
    
if __name__ == "__main__":
    muestra = '{\n  "Operacion": "SUMA";\n  "Valor1": 4.5;\n  "Valor2": -10\n}'
    lexer = AnalizadorLexicoAFD(muestra)
    toks, errs = lexer.analizar()
    for t in toks:
        print(t)
    print("Errores:", errs)



