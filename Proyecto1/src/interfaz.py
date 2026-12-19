import json
import os
import tkinter as tk
from tkinter import filedialog, messagebox, scrolledtext, ttk

from afd_lexer import AnalizadorLexicoAFD
from evaluador import EvaluadorLSON
from parser_lson import NodoOperacion, ParserLSON
from reportes import GeneradorReportes


class AplicacionLSON:
    # Interfaz principal del analizador LSON (menús Archivo y Ayuda + paneles de salida)
    def __init__(self, root: tk.Tk, carnet: str = "202402501"):
        self.root = root
        self.carnet = carnet
        self.ruta_actual: str | None = None

        self.base_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
        self.reportes_dir = os.path.join(self.base_dir, "reportes")
        self.docs_dir = os.path.join(self.base_dir, "docs")

        self.ultimo_tokens = []
        self.ultimo_errores = []
        self.ultimas_operaciones: list[NodoOperacion] = []

        self.root.title("Proyecto 1 - Analizador Léxico LSON")
        self.root.geometry("1100x700")

        self._construir_menu()
        self._construir_cuerpo()

    def _construir_menu(self):
        barra = tk.Menu(self.root)

        # Menú Archivo
        menu_archivo = tk.Menu(barra, tearoff=0)
        menu_archivo.add_command(label="Abrir", command=self.abrir_archivo)
        menu_archivo.add_command(label="Guardar", command=self.guardar_archivo)
        menu_archivo.add_command(label="Guardar como", command=self.guardar_como)
        menu_archivo.add_separator()
        menu_archivo.add_command(label="Analizar", command=self.analizar_lson)
        menu_archivo.add_command(label="Errores", command=self.mostrar_ventana_errores)
        menu_archivo.add_separator()
        menu_archivo.add_command(label="Salir", command=self.root.quit)
        barra.add_cascade(label="Archivo", menu=menu_archivo)

        # Menú Ayuda
        menu_ayuda = tk.Menu(barra, tearoff=0)
        menu_ayuda.add_command(label="Manual de Usuario", command=lambda: self._abrir_manual("Manual_Usuario.pdf"))
        menu_ayuda.add_command(label="Manual Técnico", command=lambda: self._abrir_manual("Manual_Tecnico.pdf"))
        menu_ayuda.add_separator()
        menu_ayuda.add_command(label="Temas de Ayuda", command=self.mostrar_temas_ayuda)
        barra.add_cascade(label="Ayuda", menu=menu_ayuda)

        self.root.config(menu=barra)

    def _construir_cuerpo(self):
        panel = ttk.PanedWindow(self.root, orient=tk.HORIZONTAL)
        panel.pack(fill=tk.BOTH, expand=True, padx=8, pady=8)

        # Izquierda: editor LSON
        marco_izq = ttk.LabelFrame(panel, text="Editor LSON")
        self.editor = scrolledtext.ScrolledText(marco_izq, wrap=tk.NONE, font=("Consolas", 11))
        self.editor.pack(fill=tk.BOTH, expand=True, padx=6, pady=6)
        panel.add(marco_izq, weight=1)

        # Derecha: pestañas de resultados
        notebook = ttk.Notebook(panel)

        self.txt_lexemas = scrolledtext.ScrolledText(notebook, font=("Consolas", 10))
        self.txt_errores = scrolledtext.ScrolledText(notebook, font=("Consolas", 10))
        self.txt_ops = scrolledtext.ScrolledText(notebook, font=("Consolas", 10))
        self.txt_salida = scrolledtext.ScrolledText(notebook, font=("Consolas", 10))

        notebook.add(self.txt_lexemas, text="Lexemas")
        notebook.add(self.txt_errores, text="Errores")
        notebook.add(self.txt_ops, text="Operaciones")
        notebook.add(self.txt_salida, text="Reportes / Árboles")

        panel.add(notebook, weight=1)

    def abrir_archivo(self):
        ruta = filedialog.askopenfilename(
            title="Abrir archivo LSON",
            filetypes=[("Archivos LSON", "*.lson"), ("Todos los archivos", "*.*")],
        )
        if not ruta:
            return
        with open(ruta, "r", encoding="utf-8") as f:
            contenido = f.read()
        self.editor.delete("1.0", tk.END)
        self.editor.insert("1.0", contenido)
        self.ruta_actual = ruta
        self.root.title(f"Proyecto 1 - {os.path.basename(ruta)}")

    def guardar_archivo(self):
        if not self.ruta_actual:
            self.guardar_como()
            return
        with open(self.ruta_actual, "w", encoding="utf-8") as f:
            f.write(self.editor.get("1.0", tk.END))
        messagebox.showinfo("Guardar", "Archivo guardado correctamente.")

    def guardar_como(self):
        ruta = filedialog.asksaveasfilename(
            title="Guardar archivo LSON como",
            defaultextension=".lson",
            filetypes=[("Archivos LSON", "*.lson"), ("Todos los archivos", "*.*")],
        )
        if not ruta:
            return
        self.ruta_actual = ruta
        self.guardar_archivo()

    def _formatear_operando(self, valor) -> str:
        if isinstance(valor, NodoOperacion):
            return f"{valor.operacion}({valor.resultado})"
        return str(valor)

    def analizar_lson(self):
        texto = self.editor.get("1.0", tk.END)

        # 1. Léxico (AFD manual)
        lexer = AnalizadorLexicoAFD(texto)
        tokens, err_lex = lexer.analizar()

        # 2. Estructura (Parser LSON)
        parser = ParserLSON(tokens)
        operaciones, presentacion, err_est = parser.parsear()

        # 3. Evaluación matemática
        evaluador = EvaluadorLSON(operaciones)
        ops_eval, err_mat = evaluador.evaluar_todas()

        errores_totales = err_lex + err_est + err_mat

        self.ultimo_tokens = tokens
        self.ultimo_errores = errores_totales
        self.ultimas_operaciones = ops_eval

        # 4. Reportes y árboles
        gen = GeneradorReportes(self.carnet, self.reportes_dir)
        ruta_json = gen.guardar_errores_json(errores_totales)
        ruta_html = gen.guardar_tablas_html(tokens, errores_totales, ops_eval, "Resultados LSON")
        rutas_arboles = gen.generar_arboles(ops_eval, presentacion)

        # Mostrar en pestañas
        self.txt_lexemas.delete("1.0", tk.END)
        for i, t in enumerate(tokens, start=1):
            self.txt_lexemas.insert(tk.END, f"{i}. [{t.tipo}] {t.lexema!r} (fila {t.fila}, col {t.columna})\n")

        self.txt_errores.delete("1.0", tk.END)
        for i, e in enumerate(errores_totales, start=1):
            self.txt_errores.insert(
                tk.END, f"{i}. [{e.categoria}] {e.lexema!r} -> {e.descripcion} (fila {e.fila}, col {e.columna})\n"
            )

        self.txt_ops.delete("1.0", tk.END)
        for i, op in enumerate(ops_eval, start=1):
            v1 = self._formatear_operando(op.valor1)
            v2 = f", {self._formatear_operando(op.valor2)}" if op.valor2 is not None else ""
            self.txt_ops.insert(tk.END, f"{i}. {op.operacion}({v1}{v2}) = {op.resultado} [{op.estado}]\n")

        self.txt_salida.delete("1.0", tk.END)
        self.txt_salida.insert(tk.END, f"JSON errores: {ruta_json}\nHTML tablas: {ruta_html}\nÁrboles:\n")
        for r in rutas_arboles:
            self.txt_salida.insert(tk.END, f"  - {r}\n")

        messagebox.showinfo("Análisis completo", f"Tokens: {len(tokens)} | Errores: {len(errores_totales)}")

    def mostrar_ventana_errores(self):
        win = tk.Toplevel(self.root)
        win.title("Errores del último análisis")
        win.geometry("700x380")
        area = scrolledtext.ScrolledText(win, font=("Consolas", 10))
        area.pack(fill=tk.BOTH, expand=True, padx=8, pady=8)
        if not self.ultimo_errores:
            area.insert(tk.END, "No se detectaron errores en el último análisis.")
        else:
            area.insert(tk.END, json.dumps([e.__dict__ for e in self.ultimo_errores], indent=2, ensure_ascii=False))

    def _abrir_manual(self, nombre_archivo: str):
        ruta = os.path.join(self.docs_dir, nombre_archivo)
        if os.path.exists(ruta):
            os.startfile(ruta)
        else:
            messagebox.showwarning("Documentación", f"No se encontró {nombre_archivo} en docs/.")

    def mostrar_temas_ayuda(self):
        messagebox.showinfo(
            "Temas de Ayuda",
            f"Estudiante: Manuel Angel Tíu Sanic\nCarné: {self.carnet}\nCurso: Lenguajes Formales y de Programación\nProyecto 1 - LSON",
        )
