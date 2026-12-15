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

if __name__ == "__main__":
    t = Token("LLAVE_ABRE", "{", 1, 1)
    e = ErrorReporte("LEXICO", ",", "Carácter no permitido en LSON", 2, 5)
    print(t)
    print(e)
