from __future__ import annotations

from afd_lexer import ErrorReporte, Token


def formatear_numero(valor) -> str:
    """Muestra un número sin ruido decimal: 1000 -> '1000', 9.82 -> '9.82', 4.0 -> '4'."""
    if valor is None:
        return "N/A"
    if isinstance(valor, float):
        valor = round(valor, 10) + 0.0  # el "+ 0.0" convierte -0.0 en 0.0
        if valor == int(valor) and abs(valor) < 1e15:
            return str(int(valor))
    return str(valor)


class NodoOperacion:
    # Guarda una operación y sus operandos (pueden ser números u otra operación anidada)
    def __init__(self, operacion: str, valor1=None, valor2=None, fila: int = 1, columna: int = 1):
        self.operacion = operacion
        self.valor1 = valor1  # número o NodoOperacion si viene anidado
        self.valor2 = valor2
        self.fila = fila
        self.columna = columna
        self.resultado = None
        self.estado = "PENDIENTE"
        self.valido = True  # False si el parser encontró errores de estructura en esta operación

    def operandos_texto(self) -> str:
        partes = []
        for v in (self.valor1, self.valor2):
            if v is None:
                continue
            partes.append(v.expresion() if isinstance(v, NodoOperacion) else formatear_numero(v))
        return ", ".join(partes)

    def expresion(self) -> str:
        return f"{self.operacion}({self.operandos_texto()})"

    def __repr__(self) -> str:
        return (
            f"NodoOperacion(op={self.operacion!r}, v1={self.valor1!r}, "
            f"v2={self.valor2!r}, fila={self.fila}, col={self.columna})"
        )


class ParserLSON:
    # Separo binarias y unarias para validar cuántos operandos exige cada operación
    OPERACIONES_BINARIAS = {"SUMA", "RESTA", "MULTIPLICACION", "DIVISION", "POTENCIA", "RAIZ", "MOD"}
    OPERACIONES_UNARIAS = {"INVERSO", "SENO", "COSENO", "TANGENTE"}
    TODAS_OPERACIONES = OPERACIONES_BINARIAS | OPERACIONES_UNARIAS

    CLAVES_PRESENTACION = {"Texto", "Color-Fondo-Nodo", "Color-Fuente-Nodo", "Forma-Nodo"}
    CIERRES = ("LLAVE_CIERRA", "CORCHETE_CIERRA")

    def __init__(self, tokens: list[Token]):
        self.tokens = tokens
        self.pos = 0
        self.errores: list[ErrorReporte] = []
        self.operaciones: list[NodoOperacion] = []
        self.presentacion: dict[str, str] = {}
        self._pos_error_sep = -1  # posición donde ya se avisó que faltaba un ';'

    # ------------------------------------------------------------------ utilidades
    def _actual(self):
        if self.pos < len(self.tokens):
            return self.tokens[self.pos]
        return None

    def _tipo(self):
        tok = self._actual()
        return tok.tipo if tok is not None else None

    def _avanzar(self):
        tok = self._actual()
        if tok is not None:
            self.pos += 1
        return tok

    def _registrar_error(self, descripcion: str, tok: Token | None):
        # Siempre registro errores de ESTRUCTURA con fila y columna para el reporte
        if tok is not None:
            self.errores.append(ErrorReporte("ESTRUCTURA", tok.lexema, descripcion, tok.fila, tok.columna))
        elif self.tokens:
            ultimo = self.tokens[-1]
            self.errores.append(ErrorReporte("ESTRUCTURA", ultimo.lexema, descripcion, ultimo.fila, ultimo.columna))
        else:
            self.errores.append(ErrorReporte("ESTRUCTURA", "EOF", descripcion, 1, 1))

    def _consumir(self, tipo_esperado: str, mensaje_error: str) -> Token | None:
        # Valida que toque el token esperado; si no, anota error y devuelve None
        tok = self._actual()
        if tok is not None and tok.tipo == tipo_esperado:
            return self._avanzar()
        self._registrar_error(mensaje_error, tok)
        return None

    def _saltar_hasta_separador(self):
        # Recuperación de errores: avanza hasta el siguiente ';' o cierre del nivel actual
        profundidad = 0
        while self._actual() is not None:
            tipo = self._actual().tipo
            if tipo in ("LLAVE_ABRE", "CORCHETE_ABRE"):
                profundidad += 1
            elif tipo in self.CIERRES:
                if profundidad == 0:
                    return
                profundidad -= 1
            elif tipo == "PUNTO_COMA" and profundidad == 0:
                return
            self._avanzar()

    def _fin_de_nivel(self) -> bool:
        return self._actual() is None or self._tipo() in self.CIERRES

    # ------------------------------------------------------------------ operandos
    def _parsear_operando(self):
        # Un operando puede ser un número o un objeto {...} con otra operación anidada
        # Devuelve (ok, valor)
        tok = self._actual()
        if tok is None:
            self._registrar_error("Se esperaba un número o una operación anidada", None)
            return False, None

        if tok.tipo == "NUMERO":
            self._avanzar()
            if "." in tok.lexema:
                return True, float(tok.lexema)
            return True, int(tok.lexema)

        if tok.tipo == "LLAVE_ABRE":
            nodo = self._parsear_objeto_operacion()
            if nodo is None:
                return False, None
            return True, nodo

        self._registrar_error(
            f"Operando no válido ({tok.lexema}). Se esperaba un número o una operación anidada",
            tok,
        )
        return False, None

    # ------------------------------------------------------------------ operación { ... }
    def _parsear_objeto_operacion(self) -> NodoOperacion | None:
        tok_abre = self._consumir("LLAVE_ABRE", "Se esperaba '{' para iniciar una operación")
        if tok_abre is None:
            self._saltar_hasta_separador()
            return None

        nombre = None
        nombre_valido = True
        valores: dict[str, object] = {}
        claves_tok: dict[str, Token] = {}
        valido = True

        while not self._fin_de_nivel():
            pos_antes = self.pos
            clave_tok = self._actual()

            if clave_tok.tipo != "CADENA":
                if self.pos != self._pos_error_sep:  # si ya se avisó de un ';' faltante aquí, no se repite
                    self._registrar_error("Se esperaba el nombre de una clave entre comillas", clave_tok)
                valido = False
                self._saltar_hasta_separador()
            else:
                self._avanzar()
                clave = clave_tok.valor

                if self._consumir("DOS_PUNTOS", f"Se esperaba ':' después de la clave '{clave}'") is None:
                    valido = False
                    self._saltar_hasta_separador()
                else:
                    repetida = clave in claves_tok
                    if repetida:
                        self._registrar_error(f"Clave repetida '{clave}' dentro de la operación", clave_tok)
                        valido = False
                    else:
                        claves_tok[clave] = clave_tok

                    if clave == "Operacion":
                        op_tok = self._consumir("CADENA", "Se esperaba el nombre de la operación entre comillas")
                        if op_tok is None:
                            valido = False
                            self._saltar_hasta_separador()
                        elif not repetida:
                            nombre = op_tok.valor
                            if nombre not in self.TODAS_OPERACIONES:
                                nombre_valido = False
                                self._registrar_error(f"Operación '{nombre}' no es válida en LSON", op_tok)
                    elif clave in ("Valor1", "Valor2"):
                        ok, valor = self._parsear_operando()
                        if not ok:
                            valido = False
                            self._saltar_hasta_separador()
                        else:
                            if isinstance(valor, NodoOperacion) and not valor.valido:
                                valido = False
                            if not repetida:
                                valores[clave] = valor
                    else:
                        self._registrar_error(f"Clave '{clave}' no reconocida dentro de una operación", clave_tok)
                        valido = False
                        self._saltar_hasta_separador()

            # En LSON los pares se separan con ';', nunca con ','
            if self._tipo() == "PUNTO_COMA":
                tok_sep = self._avanzar()
                if self._fin_de_nivel():
                    self._registrar_error("';' sobrante: no hay otro campo después del separador", tok_sep)
            elif not self._fin_de_nivel():
                self._registrar_error("Se esperaba ';' entre campos de la operación", self._actual())
                self._pos_error_sep = self.pos
                valido = False

            if self.pos == pos_antes:  # garantía de avance para no quedar en un ciclo infinito
                self._avanzar()

        if self._consumir("LLAVE_CIERRA", "Se esperaba '}' para cerrar la operación") is None:
            valido = False

        if nombre is None:
            if "Operacion" not in claves_tok:
                self._registrar_error("Falta la clave obligatoria 'Operacion'", tok_abre)
            return None
        if not nombre_valido:
            return None

        # Cantidad de operandos según el tipo de operación
        if "Valor1" not in claves_tok:
            self._registrar_error(f"La operación '{nombre}' requiere 'Valor1'", tok_abre)
            valido = False
        if nombre in self.OPERACIONES_BINARIAS and "Valor2" not in claves_tok:
            self._registrar_error(f"La operación binaria '{nombre}' requiere exactamente dos operandos: falta 'Valor2'", tok_abre)
            valido = False
        if nombre in self.OPERACIONES_UNARIAS and "Valor2" in claves_tok:
            self._registrar_error(
                f"La operación unaria '{nombre}' recibe un solo operando: sobra 'Valor2'",
                claves_tok["Valor2"],
            )
            valido = False

        nodo = NodoOperacion(nombre, valores.get("Valor1"), valores.get("Valor2"), tok_abre.fila, tok_abre.columna)
        nodo.valido = valido
        return nodo

    # ------------------------------------------------------------------ lista [ ... ]
    def _parsear_lista_operaciones(self):
        if self._consumir("CORCHETE_ABRE", "Se esperaba '[' para iniciar 'Operaciones'") is None:
            self._saltar_hasta_separador()
            return

        while not self._fin_de_nivel():
            pos_antes = self.pos
            nodo = self._parsear_objeto_operacion()
            if nodo is not None:
                self.operaciones.append(nodo)

            if self._tipo() == "PUNTO_COMA":
                tok_sep = self._avanzar()
                if self._fin_de_nivel():
                    self._registrar_error("';' sobrante: no hay otra operación después del separador", tok_sep)
            elif not self._fin_de_nivel():
                self._registrar_error("Se esperaba ';' entre operaciones", self._actual())

            if self.pos == pos_antes:
                self._avanzar()

        self._consumir("CORCHETE_CIERRA", "Se esperaba ']' para cerrar 'Operaciones'")

    # ------------------------------------------------------------------ objeto raíz
    def parsear(self):
        self.errores = []
        self.operaciones = []
        self.presentacion = {}
        self.pos = 0
        self._pos_error_sep = -1

        if self._consumir("LLAVE_ABRE", "Se esperaba '{' al inicio del archivo LSON") is None:
            return self.operaciones, self.presentacion, self.errores

        claves_vistas = set()

        while not self._fin_de_nivel():
            pos_antes = self.pos
            clave_tok = self._actual()

            if clave_tok.tipo != "CADENA":
                if self.pos != self._pos_error_sep:
                    self._registrar_error("Se esperaba una clave entre comillas en el objeto raíz", clave_tok)
                self._saltar_hasta_separador()
            else:
                self._avanzar()
                clave = clave_tok.valor

                if self._consumir("DOS_PUNTOS", f"Se esperaba ':' después de la clave '{clave}'") is None:
                    self._saltar_hasta_separador()
                elif clave in claves_vistas:
                    self._registrar_error(f"Clave raíz repetida: '{clave}'", clave_tok)
                    self._saltar_hasta_separador()
                else:
                    claves_vistas.add(clave)
                    if clave == "Operaciones":
                        self._parsear_lista_operaciones()
                    elif clave in self.CLAVES_PRESENTACION:
                        val_tok = self._consumir("CADENA", f"El valor de '{clave}' debe ir entre comillas")
                        if val_tok is not None:
                            self.presentacion[clave] = val_tok.valor
                        else:
                            self._saltar_hasta_separador()
                    else:
                        self._registrar_error(f"Clave raíz no válida: '{clave}'", clave_tok)
                        self._saltar_hasta_separador()

            if self._tipo() == "PUNTO_COMA":
                tok_sep = self._avanzar()
                if self._fin_de_nivel():
                    self._registrar_error("';' sobrante: no hay otro elemento después del separador", tok_sep)
            elif not self._fin_de_nivel():
                self._registrar_error("Se esperaba ';' entre elementos del objeto raíz", self._actual())
                self._pos_error_sep = self.pos

            if self.pos == pos_antes:
                self._avanzar()

        self._consumir("LLAVE_CIERRA", "Se esperaba '}' al final del archivo LSON")

        if self._actual() is not None:
            self._registrar_error("Hay contenido después de la llave '}' que cierra el archivo", self._actual())

        if "Operaciones" not in claves_vistas:
            self._registrar_error("El archivo LSON debe incluir la clave obligatoria 'Operaciones'", None)

        return self.operaciones, self.presentacion, self.errores


if __name__ == "__main__":
    from afd_lexer import AnalizadorLexicoAFD

    # Prueba rápida de estructura con operación anidada y presentación
    codigo_lson = """
    {
      "Operaciones": [
        {
          "Operacion": "SUMA";
          "Valor1": 4.5;
          "Valor2": 5.32
        };
        {
          "Operacion": "RESTA";
          "Valor1": 4.5;
          "Valor2": {
            "Operacion": "POTENCIA";
            "Valor1": 10;
            "Valor2": 3
          }
        }
      ];
      "Texto": "Resultado de operaciones";
      "Color-Fondo-Nodo": "Amarillo";
      "Color-Fuente-Nodo": "Rojo";
      "Forma-Nodo": "Circulo"
    }
    """
    toks, err_lex = AnalizadorLexicoAFD(codigo_lson).analizar()
    ops, pres, err_est = ParserLSON(toks).parsear()
    print("Errores léxicos:", err_lex)
    print("Errores estructura:", err_est)
    print("Presentación:", pres)
    for op in ops:
        print("Operación:", op)