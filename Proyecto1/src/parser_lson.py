from afd_lexer import ErrorReporte, Token


class NodoOperacion:
    # Guarda una operación y sus operandos (pueden ser números u otra operación anidada)
    def __init__(self, operacion: str, valor1=None, valor2=None, fila: int = 1, columna: int = 1):
        self.operacion = operacion
        self.valor1 = valor1  # Aquí meto número o un NodoOperacion si viene anidado
        self.valor2 = valor2
        self.fila = fila
        self.columna = columna
        self.resultado = None
        self.estado = "PENDIENTE"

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

    def __init__(self, tokens: list[Token]):
        self.tokens = tokens
        self.pos = 0
        self.errores: list[ErrorReporte] = []
        self.operaciones: list[NodoOperacion] = []
        self.presentacion: dict[str, str] = {}

    def _actual(self):
        if self.pos < len(self.tokens):
            return self.tokens[self.pos]
        return None

    def _avanzar(self):
        # Uso este helper para avanzar en la lista de tokens sin salirme del rango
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


#====================================================
    def _parsear_valor_operando(self):
        # Un operando puede ser un número o un objeto {...} con otra operación anidada
        tok = self._actual()
        if tok is None:
            self._registrar_error("Se esperaba un número o una operación anidada", None)
            return None

        if tok.tipo == "NUMERO":
            self._avanzar()
            if "." in tok.lexema:
                return float(tok.lexema)
            return int(tok.lexema)

        if tok.tipo == "LLAVE_ABRE":
            return self._parsear_objeto_operacion()

        self._registrar_error(
            f"Valor de operando no válido ('{tok.lexema}'). Se esperaba número u operación",
            tok,
        )
        return None

    def _parsear_objeto_operacion(self) -> NodoOperacion | None:
        tok_abre = self._consumir("LLAVE_ABRE", "Se esperaba '{' para iniciar una operación")
        if tok_abre is None:
            return None

        operacion_nombre = None
        valor1 = None
        valor2 = None
        tiene_valor1 = False
        tiene_valor2 = False

        while self._actual() is not None and self._actual().tipo != "LLAVE_CIERRA":
            clave_tok = self._consumir("CADENA", "Se esperaba el nombre de la clave entre comillas")
            if clave_tok is None:
                self._avanzar()
                continue

            if self._consumir("DOS_PUNTOS", "Se esperaba ':' después de la clave") is None:
                continue

            clave = clave_tok.lexema
            if clave == "Operacion":
                op_tok = self._consumir("CADENA", "Se esperaba el nombre de la operación entre comillas")
                if op_tok is not None:
                    operacion_nombre = op_tok.lexema
                    if operacion_nombre not in self.TODAS_OPERACIONES:
                        self._registrar_error(
                            f"Operación '{operacion_nombre}' no es válida en LSON",
                            op_tok,
                        )
            elif clave == "Valor1":
                valor1 = self._parsear_valor_operando()
                tiene_valor1 = True
            elif clave == "Valor2":
                valor2 = self._parsear_valor_operando()
                tiene_valor2 = True
            else:
                self._registrar_error(f"Clave '{clave}' no reconocida dentro de una operación", clave_tok)
                # Consumimos un token para evitar quedarnos en bucle si hay estructura rara
                if self._actual() is not None and self._actual().tipo not in ("PUNTO_COMA", "LLAVE_CIERRA"):
                    self._avanzar()

            # En LSON los pares se separan con ';', nunca con ','
            if self._actual() is not None and self._actual().tipo == "PUNTO_COMA":
                self._avanzar()
            elif self._actual() is not None and self._actual().tipo != "LLAVE_CIERRA":
                self._registrar_error("Se esperaba ';' entre campos de la operación", self._actual())

        if self._consumir("LLAVE_CIERRA", "Se esperaba '}' para cerrar la operación") is None:
            return None

        if operacion_nombre is None:
            self._registrar_error("Falta la clave obligatoria 'Operacion'", tok_abre)
            return None

        if not tiene_valor1:
            self._registrar_error(f"La operación '{operacion_nombre}' requiere 'Valor1'", tok_abre)

        if operacion_nombre in self.OPERACIONES_BINARIAS and not tiene_valor2:
            self._registrar_error(
                f"La operación binaria '{operacion_nombre}' requiere 'Valor2'",
                tok_abre,
            )

        return NodoOperacion(operacion_nombre, valor1, valor2, tok_abre.fila, tok_abre.columna)

    def _parsear_lista_operaciones(self):
        if self._consumir("CORCHETE_ABRE", "Se esperaba '[' para iniciar 'Operaciones'") is None:
            return

        while self._actual() is not None and self._actual().tipo != "CORCHETE_CIERRA":
            nodo = self._parsear_objeto_operacion()
            if nodo is not None:
                self.operaciones.append(nodo)

            if self._actual() is not None and self._actual().tipo == "PUNTO_COMA":
                self._avanzar()
            elif self._actual() is not None and self._actual().tipo != "CORCHETE_CIERRA":
                self._registrar_error("Se esperaba ';' entre operaciones", self._actual())
                self._avanzar()

        self._consumir("CORCHETE_CIERRA", "Se esperaba ']' para cerrar 'Operaciones'")

    def parsear(self):
        self.errores = []
        self.operaciones = []
        self.presentacion = {}
        self.pos = 0

        if self._consumir("LLAVE_ABRE", "Se esperaba '{' al inicio del archivo LSON") is None:
            return self.operaciones, self.presentacion, self.errores

        tiene_operaciones = False

        while self._actual() is not None and self._actual().tipo != "LLAVE_CIERRA":
            clave_tok = self._consumir("CADENA", "Se esperaba una clave en el objeto raíz")
            if clave_tok is None:
                self._avanzar()
                continue

            if self._consumir("DOS_PUNTOS", "Se esperaba ':' después de la clave raíz") is None:
                continue

            clave = clave_tok.lexema
            if clave == "Operaciones":
                tiene_operaciones = True
                self._parsear_lista_operaciones()
            elif clave in self.CLAVES_PRESENTACION:
                val_tok = self._consumir("CADENA", f"El valor de '{clave}' debe ir entre comillas")
                if val_tok is not None:
                    self.presentacion[clave] = val_tok.lexema
            else:
                self._registrar_error(f"Clave raíz no válida: '{clave}'", clave_tok)
                if self._actual() is not None and self._actual().tipo not in ("PUNTO_COMA", "LLAVE_CIERRA"):
                    self._avanzar()

            if self._actual() is not None and self._actual().tipo == "PUNTO_COMA":
                self._avanzar()
            elif self._actual() is not None and self._actual().tipo != "LLAVE_CIERRA":
                self._registrar_error("Se esperaba ';' entre elementos del objeto raíz", self._actual())

        self._consumir("LLAVE_CIERRA", "Se esperaba '}' al final del archivo LSON")

        if not tiene_operaciones:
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

