import os
import sys
import tkinter as tk

# Asegura que src esté en el path al ejecutar desde la raíz del proyecto
SRC_DIR = os.path.join(os.path.dirname(__file__), "src")
if SRC_DIR not in sys.path:
    sys.path.insert(0, SRC_DIR)

from interfaz import AplicacionLSON


def main():
    root = tk.Tk()
    AplicacionLSON(root, carnet="202402501")
    root.mainloop()


if __name__ == "__main__":
    main()
