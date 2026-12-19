"""
Analizador léxico de LSON implementado como un AFD (autómata finito determinista).

El AFD reconoce estos lexemas (expresiones regulares en notación formal, que son
las que se usan para construir el árbol de expresión del manual técnico):

    SÍMBOLO   ->  { | } | [ | ] | : | ;
    CADENA    ->  " (cualquier carácter menos " y salto de línea)* "
    NÚMERO    ->  (-)? [0-9]+ ( . [0-9]+ )?
    ESPACIO   ->  (espacio | tab | \r | \n)+          (se ignora)

Estados del AFD (los nombres coinciden con el diagrama del manual técnico):

    q0  inicial
    q1  espacios en blanco                      (aceptación, se ignora)
    q2  dentro de una cadena
    q3  cadena cerrada                          (aceptación -> CADENA)
    q4  signo '-' leído
    q5  parte entera                            (aceptación -> NUMERO)
    q6  punto decimal leído
    q7  parte decimal                           (aceptación -> NUMERO)
    q8  símbolo reconocido                      (aceptación -> LLAVE_ABRE, etc.)

Transiciones:

    q0 --espacio--> q1          q1 --espacio--> q1
    q0 --"--------> q2          q2 --cualquier otro (no " ni \n)--> q2
    q0 --'-'-----> q4           q2 --"--> q3
    q0 --dígito--> q5           q4 --dígito--> q5
    q0 --símbolo-> q8           q5 --dígito--> q5     q5 --'.'--> q6
                                q6 --dígito--> q7     q7 --dígito--> q7

Si en un estado no existe transición para el carácter actual, el lexema termina:
  * si el estado es de aceptación se genera el token;
  * si no lo es (q2, q4, q6) o no se pudo salir de q0, se registra un error léxico.
"""
from __future__ import annotations


class Token:
    def __init__(self, tipo: str, lexema: str, fila: int, columna: int, valor: str | None = None):
        self.tipo = tipo
        self.lexema = lexema      # texto tal cual aparece en el archivo (las cadenas incluyen comillas)
        self.fila = fila
        self.columna = columna
        # Para CADENA, 'valor' es el contenido sin comillas; para los demás es igual al lexema
        self.valor = lexema if valor is None else valor

    def __repr__(self) -> str:
        return f"Token(tipo={self.tipo!r}, lexema={self.lexema!r}, fila={self.fila}, col={self.columna})"


class ErrorReporte:
    def __init__(self, categoria: str, lexema: str, descripcion: str, fila: int, columna: int):
        self.categoria = categoria  # LEXICO | ESTRUCTURA | MATEMATICO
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
    ESPACIOS = " \t\r\n\ufeff"  # '\ufeff' es la marca BOM que a veces agrega el Bloc de notas

    # Estados del AFD
    Q0 = "q0"
    Q_ESPACIO = "q1"
    Q_CADENA = "q2"
    Q_CADENA_FIN = "q3"
    Q_SIGNO = "q4"
    Q_ENTERO = "q5"
    Q_PUNTO = "q6"
    Q_DECIMAL = "q7"
    Q_SIMBOLO = "q8"

    def __init__(self, texto: str):
        self.texto = texto
        self.longitud = len(texto)
        self.pos = 0
        self.fila = 1
        self.columna = 1
        self.tokens: list[Token] = []
        self.errores: list[ErrorReporte] = []

    # ------------------------------------------------------------------ utilidades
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
        elif ch != "\ufeff":
            self.columna += 1
        return ch

    @staticmethod
    def _es_digito(ch) -> bool:
        return ch is not None and "0" <= ch <= "9"

    def _error(self, descripcion: str, lexema: str, fila: int, columna: int):
        self.errores.append(ErrorReporte("LEXICO", lexema, descripcion, fila, columna))

    # ------------------------------------------------------------------ función de transición
    def _transicion(self, estado: str, ch):
        """Devuelve el siguiente estado o None si no hay transición para 'ch'."""
        if ch is None:  # fin del archivo
            return None

        if estado == self.Q0:
            if ch in self.ESPACIOS:
                return self.Q_ESPACIO
            if ch == '"':
                return self.Q_CADENA
            if ch == "-":
                return self.Q_SIGNO
            if self._es_digito(ch):
                return self.Q_ENTERO
            if ch in self.SIMBOLOS:
                return self.Q_SIMBOLO
            return None

        if estado == self.Q_ESPACIO:
            return self.Q_ESPACIO if ch in self.ESPACIOS else None

        if estado == self.Q_CADENA:
            if ch == '"':
                return self.Q_CADENA_FIN
            if ch == "\n":  # las cadenas no pueden tener saltos de línea
                return None
            return self.Q_CADENA

        if estado == self.Q_SIGNO:
            return self.Q_ENTERO if self._es_digito(ch) else None

        if estado == self.Q_ENTERO:
            if self._es_digito(ch):
                return self.Q_ENTERO
            if ch == ".":
                return self.Q_PUNTO
            return None

        if estado == self.Q_PUNTO:
            return self.Q_DECIMAL if self._es_digito(ch) else None

        if estado == self.Q_DECIMAL:
            return self.Q_DECIMAL if self._es_digito(ch) else None

        # q3 (cadena cerrada) y q8 (símbolo) no tienen transiciones de salida
        return None

    # ------------------------------------------------------------------ análisis
    def analizar(self):
        self.pos = 0
        self.fila = 1
        self.columna = 1
        self.tokens = []
        self.errores = []

        while self.pos < self.longitud:
            estado = self.Q0
            lexema = ""
            fila_ini, col_ini = self.fila, self.columna

            # Se consumen caracteres mientras exista transición
            while True:
                siguiente = self._transicion(estado, self._actual())
                if siguiente is None:
                    break
                lexema += self._avanzar()
                estado = siguiente

            self._cerrar_lexema(estado, lexema, fila_ini, col_ini)

        return self.tokens, self.errores

    def _cerrar_lexema(self, estado: str, lexema: str, fila: int, col: int):
        """Decide si el lexema termina en un estado de aceptación o es un error."""
        if estado == self.Q_ESPACIO:
            return  # los espacios se ignoran

        if estado == self.Q_SIMBOLO:
            self.tokens.append(Token(self.SIMBOLOS[lexema], lexema, fila, col))
            return

        if estado == self.Q_CADENA_FIN:
            self.tokens.append(Token("CADENA", lexema, fila, col, valor=lexema[1:-1]))
            return

        if estado == self.Q_ENTERO:
            self.tokens.append(Token("NUMERO", lexema, fila, col))
            return

        if estado == self.Q_DECIMAL:
            if self._actual() == ".":
                # Caso 1.2.3: se consume todo el número mal formado para dar un solo error
                while self._actual() is not None and (self._es_digito(self._actual()) or self._actual() == "."):
                    lexema += self._avanzar()
                self._error("Número decimal mal formado (tiene más de un punto)", lexema, fila, col)
            else:
                self.tokens.append(Token("NUMERO", lexema, fila, col))
            return

        if estado == self.Q_CADENA:
            self._error("Cadena sin cerrar (falta la comilla de cierre o tiene un salto de línea)", lexema, fila, col)
            return

        if estado == self.Q_SIGNO:
            self._error("Signo '-' sin dígitos a continuación", lexema, fila, col)
            return

        if estado == self.Q_PUNTO:
            self._error("Número decimal incompleto: falta un dígito después del punto", lexema, fila, col)
            return

        # Estado q0: ninguna transición válida, se consume el carácter para avanzar
        ch = self._avanzar()
        if ch.isalpha() or ch == "_":
            palabra = ch
            while self._actual() is not None and (self._actual().isalnum() or self._actual() == "_"):
                palabra += self._avanzar()
            self._error(f"Texto sin comillas dobles: '{palabra}'", palabra, fila, col)
        elif ch == ",":
            self._error("Coma no permitida: en LSON los elementos se separan con ';'", ch, fila, col)
        else:
            self._error(f"Carácter no válido en LSON: '{ch}'", ch, fila, col)


if __name__ == "__main__":
    muestra = '{\n  "Operacion": "SUMA";\n  "Valor1": 4.5;\n  "Valor2": -10\n}'
    lexer = AnalizadorLexicoAFD(muestra)
    toks, errs = lexer.analizar()
    for t in toks:
        print(t)
    print("Errores:", errs)