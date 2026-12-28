from typing import List, Tuple
from src.modelos import ErrorReporte, Token

# Diccionario de palabras reservadas y nombres de campo permitidos
PALABRAS_RESERVADAS = {
    "ORGANIZACION": "KW_ORGANIZACION",
    "AGENTE": "KW_AGENTE",
    "SUPERVISA": "KW_SUPERVISA",
    "COMUNICA": "KW_COMUNICA",
    "TAREA": "KW_TAREA",
    "nombre": "KW_NOMBRE",
    "rol": "KW_ROL",
    "objetivo": "KW_OBJETIVO",
    "organizacion": "KW_ORGANIZACION_REF",
    "descripcion": "KW_DESCRIPCION",
    "asignada_a": "KW_ASIGNADA_A",
}


class LexerAFD:
    # Analizador léxico manual basado en AFD (sin usar el módulo re)

    def analizar(self, fuente: str) -> Tuple[List[Token], List[ErrorReporte]]:
        # Método principal: recorre el texto y devuelve (tokens, errores_lexicos)
        tokens: List[Token] = []
        errores: List[ErrorReporte] = []

        n = len(fuente)
        i = 0
        fila = 1
        col = 1

        def avanzar(pasos: int = 1) -> None:
            # Avanza el cursor y actualiza fila/columna según saltos de línea
            nonlocal i, fila, col
            for _ in range(pasos):
                if i < n and fuente[i] == "\n":
                    fila += 1
                    col = 1
                else:
                    col += 1
                i += 1

        while i < n:
            ch = fuente[i]

            # Si es espacio, tab o salto de línea, solo avanza y sigue
            if ch in (" ", "\t", "\r", "\n"):
                avanzar()
                continue

            inicio_fila, inicio_col = fila, col

            # Si es llave izquierda, genera token LLAVE_IZQ
            if ch == "{":
                tokens.append(Token("LLAVE_IZQ", "{", inicio_fila, inicio_col))
                avanzar()
            # Si es llave derecha, genera token LLAVE_DER
            elif ch == "}":
                tokens.append(Token("LLAVE_DER", "}", inicio_fila, inicio_col))
                avanzar()
            # Si son dos puntos, genera token DOS_PUNTOS
            elif ch == ":":
                tokens.append(Token("DOS_PUNTOS", ":", inicio_fila, inicio_col))
                avanzar()
            # Si es punto y coma, genera token PUNTO_COMA
            elif ch == ";":
                tokens.append(Token("PUNTO_COMA", ";", inicio_fila, inicio_col))
                avanzar()
            # Si encuentra '->', genera token FLECHA de dos caracteres
            elif ch == "-" and i + 1 < n and fuente[i + 1] == ">":
                tokens.append(Token("FLECHA", "->", inicio_fila, inicio_col))
                avanzar(2)

            # Si inicia con comilla doble, lee una cadena sin permitir salto de línea
            elif ch == '"':
                avanzar()
                chars = []
                cerrada = False
                while i < n:
                    actual = fuente[i]
                    # Si hay salto de línea antes de cerrar, corta la cadena
                    if actual == "\n":
                        break
                    # Si hay escape '\"' o '\\', guarda el carácter escapado
                    if actual == "\\" and i + 1 < n and fuente[i + 1] in ('"', "\\"):
                        chars.append(fuente[i + 1])
                        avanzar(2)
                        continue
                    # Si encuentra comilla de cierre, marca cerrada y sale
                    if actual == '"':
                        cerrada = True
                        avanzar()
                        break
                    chars.append(actual)
                    avanzar()

                lexema = "".join(chars)
                # Si cerró bien crea CADENA; si no, registra error léxico
                if cerrada:
                    tokens.append(Token("CADENA", lexema, inicio_fila, inicio_col))
                else:
                    errores.append(
                        ErrorReporte(
                            "LEXICO",
                            f'"{lexema}',
                            "Cadena sin cerrar o con salto de línea.",
                            inicio_fila,
                            inicio_col,
                        )
                    )

            # Si empieza con letra o '_', lee palabra reservada o identificador
            elif ch.isalpha() or ch == "_":
                chars = [ch]
                avanzar()
                while i < n and (fuente[i].isalnum() or fuente[i] == "_"):
                    chars.append(fuente[i])
                    avanzar()
                lexema = "".join(chars)
                tipo = PALABRAS_RESERVADAS.get(lexema, "ID")
                tokens.append(Token(tipo, lexema, inicio_fila, inicio_col))

            # Cualquier otro carácter se reporta como error y se avanza 1 para recuperarse
            else:
                errores.append(
                    ErrorReporte(
                        "LEXICO",
                        ch,
                        f"Carácter inesperado '{ch}'.",
                        inicio_fila,
                        inicio_col,
                    )
                )
                avanzar()

        # Marca el final del archivo para el parser
        tokens.append(Token("EOF", "EOF", fila, col))
        return tokens, errores
