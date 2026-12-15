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


if __name__ == "__main__":
    # Prueba rápida para comprobar que el nodo y el parser inicializan bien
    nodo = NodoOperacion("SUMA", 4.5, 5.32, 2, 3)
    p = ParserLSON([])
    print(nodo)
    print("Parser listo:", p)
