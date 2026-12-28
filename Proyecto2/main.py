print("Hola esto es el inicio del proyecto y estamos arrancando !!")
from pathlib import Path
from src.lexer import LexerAFD


import tkinter as tk
from src.app_gui import AppAgentesGUI


def main() -> None:
    # Crea la ventana principal y arranca el ciclo de eventos de Tkinter
    root = tk.Tk()
    AppAgentesGUI(root)
    root.mainloop()


if __name__ == "__main__":
    main()
