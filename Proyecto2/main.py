print("Hola esto es el inicio del proyecto y estamos arrancando !!")
from pathlib import Path
from src.lexer import LexerAFD


def main() -> None:
    # Prueba rápida del AFD por consola antes de tener la GUI lista
    ruta = Path("examples/valido_basico.agent")
    if not ruta.exists():
        print("Bloque 1 listo. Crea examples/valido_basico.agent o pasa al Bloque 2.")
        return

    contenido = ruta.read_text(encoding="utf-8")
    lexer = LexerAFD()
    tokens, errores = lexer.analizar(contenido)

    print(f"Tokens: {len(tokens)} | Errores léxicos: {len(errores)}")
    for err in errores:
        print(f"[{err.fila}:{err.columna}] {err.lexema} -> {err.descripcion}")


if __name__ == "__main__":
    main()
