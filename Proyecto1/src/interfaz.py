from __future__ import annotations

import os
import subprocess
import sys
import tkinter as tk
import webbrowser
from tkinter import filedialog, messagebox, scrolledtext, ttk

from afd_lexer import AnalizadorLexicoAFD
from evaluador import EvaluadorLSON
from parser_lson import ParserLSON, formatear_numero
from reportes import GeneradorReportes


class AplicacionLSON:
    # Interfaz principal: barra superior (Inicio / Ayuda / Salir) sin ventanas flotantes
    NOMBRE_ESTUDIANTE = "Manuel Angel Tíu Sanic"
    CURSO = "Lenguajes Formales y de Programación"

    COLOR_BARRA = "#f3f3f3"
    COLOR_PESTANA_ACTIVA = "#ffffff"
    COLOR_PESTANA_HOVER = "#e5e5e5"

    def __init__(self, root: tk.Tk, carnet: str = "202402501"):
        self.root = root
        self.carnet = carnet
        self.ruta_actual = None

        self.base_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
        self.reportes_dir = os.path.join(self.base_dir, "reportes")
        self.docs_dir = os.path.join(self.base_dir, "docs")

        self.ultimo_tokens = []
        self.ultimo_errores = []
        self.ultimas_operaciones = []
        self.analisis_hecho = False
        self.ruta_html = None
        self.imagenes_arboles = {}  # nombre visible -> ruta del .png
        self._foto_actual = None    # evita que Tkinter recolecte la imagen

        self.root.title("Analizador Léxico LSON")
        self.root.geometry("1250x720")
        self.root.protocol("WM_DELETE_WINDOW", self.salir)

        self._configurar_estilos()
        self._construir_barra_pestanas()
        self._construir_estado()
        self._construir_paginas()
        self.mostrar_pagina("inicio")

    def _configurar_estilos(self):
        # Botones planos sin bordes negros ni resaltados
        estilo = ttk.Style(self.root)
        try:
            estilo.theme_use("clam")
        except tk.TclError:
            pass

        estilo.configure(
            "Accion.TButton",
            background=self.COLOR_PESTANA_ACTIVA,
            foreground="#111111",
            borderwidth=0,
            relief="flat",
            padding=(12, 6),
            font=("Segoe UI", 11),
        )
        estilo.map(
            "Accion.TButton",
            background=[("active", self.COLOR_PESTANA_HOVER), ("pressed", "#dcdcdc")],
            relief=[("active", "flat"), ("pressed", "flat")],
        )

    # ------------------------------------------------------------------ barra Inicio / Ayuda / Salir
    def _construir_barra_pestanas(self):
        self.barra = tk.Frame(self.root, background=self.COLOR_BARRA)
        self.barra.pack(side=tk.TOP, fill=tk.X)

        self.botones_pestana = {}
        for clave, texto in (("inicio", "Inicio"), ("ayuda", "Ayuda")):
            b = tk.Button(
                self.barra,
                text=texto,
                font=("Segoe UI", 13),
                relief=tk.FLAT,
                bd=0,
                highlightthickness=0,
                padx=18,
                pady=6,
                cursor="hand2",
                background=self.COLOR_BARRA,
                activebackground=self.COLOR_PESTANA_HOVER,
                command=lambda c=clave: self.mostrar_pagina(c),
            )
            b.pack(side=tk.LEFT)
            self.botones_pestana[clave] = b

        # Salir vive en la barra superior junto a Inicio y Ayuda
        btn_salir = tk.Button(
            self.barra,
            text="Salir",
            font=("Segoe UI", 12),
            relief=tk.FLAT,
            bd=0,
            highlightthickness=0,
            padx=16,
            pady=6,
            cursor="hand2",
            background=self.COLOR_BARRA,
            activebackground="#e8d5d5",
            command=self.salir,
        )
        btn_salir.pack(side=tk.RIGHT, padx=(0, 6))

    def mostrar_pagina(self, clave: str):
        """Cambia entre Inicio y Ayuda dentro de la misma ventana."""
        pagina = self.paginas.get(clave) if hasattr(self, "paginas") else None
        if pagina is None:
            return
        pagina.tkraise()
        for c, boton in self.botones_pestana.items():
            activo = c == clave
            boton.configure(
                background=self.COLOR_PESTANA_ACTIVA if activo else self.COLOR_BARRA,
                font=("Segoe UI", 13, "bold") if activo else ("Segoe UI", 13),
            )

    def _construir_estado(self):
        self.estado_var = tk.StringVar(value="Abre o escribe un archivo LSON y pulsa Analizar.")
        ttk.Label(self.root, textvariable=self.estado_var, anchor="w").pack(
            side=tk.BOTTOM, fill=tk.X, padx=10, pady=(0, 6)
        )

    def _construir_paginas(self):
        self.contenedor = tk.Frame(self.root)
        self.contenedor.pack(side=tk.TOP, fill=tk.BOTH, expand=True)
        self.contenedor.rowconfigure(0, weight=1)
        self.contenedor.columnconfigure(0, weight=1)

        pagina_inicio = tk.Frame(self.contenedor, background=self.COLOR_PESTANA_ACTIVA)
        pagina_ayuda = tk.Frame(self.contenedor, background=self.COLOR_PESTANA_ACTIVA)
        for p in (pagina_inicio, pagina_ayuda):
            p.grid(row=0, column=0, sticky="nsew")

        self.paginas = {"inicio": pagina_inicio, "ayuda": pagina_ayuda}
        self._construir_pagina_inicio(pagina_inicio)
        self._construir_pagina_ayuda(pagina_ayuda)

    # ------------------------------------------------------------------ página INICIO
    def _crear_boton_plano(self, padre, texto, comando):
        return ttk.Button(padre, text=texto, command=comando, style="Accion.TButton", cursor="hand2")

    def _crear_tabla(self, padre, columnas):
        """columnas: lista de (id, titulo, ancho). Devuelve (marco, tabla)."""
        marco = ttk.Frame(padre)
        tabla = ttk.Treeview(marco, columns=[c[0] for c in columnas], show="headings")
        for ident, titulo, ancho in columnas:
            tabla.heading(ident, text=titulo)
            tabla.column(ident, width=ancho, anchor="w")
        sb_y = ttk.Scrollbar(marco, orient="vertical", command=tabla.yview)
        sb_x = ttk.Scrollbar(marco, orient="horizontal", command=tabla.xview)
        tabla.configure(yscrollcommand=sb_y.set, xscrollcommand=sb_x.set)
        tabla.grid(row=0, column=0, sticky="nsew")
        sb_y.grid(row=0, column=1, sticky="ns")
        sb_x.grid(row=1, column=0, sticky="ew")
        marco.rowconfigure(0, weight=1)
        marco.columnconfigure(0, weight=1)
        return marco, tabla

    def _construir_pagina_inicio(self, pagina):
        panel = ttk.PanedWindow(pagina, orient=tk.HORIZONTAL)
        panel.pack(fill=tk.BOTH, expand=True, padx=8, pady=8)

        # Izquierda: título, barra horizontal única de acciones y editor LSON
        marco_izq = tk.Frame(panel, background="white")
        tk.Label(marco_izq, text="Editor LSON", font=("Segoe UI", 14), background="white").pack(pady=(4, 4))

        fila_acciones = tk.Frame(marco_izq, background="white")
        fila_acciones.pack(fill=tk.X, padx=6, pady=(0, 6))
        acciones = (
            ("Cargar Archivo", self.abrir_archivo),
            ("Analizar", self.analizar_lson),
            ("Errores", self.ir_a_errores),
            ("Guardar", self.guardar_archivo),
            ("Guardar como", self.guardar_como),
        )
        for texto, cmd in acciones:
            self._crear_boton_plano(fila_acciones, texto, cmd).pack(side=tk.LEFT, padx=(0, 6))

        self.editor = scrolledtext.ScrolledText(
            marco_izq,
            wrap=tk.NONE,
            font=("Consolas", 11),
            undo=True,
            relief=tk.FLAT,
            bd=0,
            highlightthickness=0,
        )
        self.editor.pack(fill=tk.BOTH, expand=True, padx=6, pady=6)
        panel.add(marco_izq, weight=1)

        # Derecha: pestañas de resultados
        self.notebook = ttk.Notebook(panel)
        panel.add(self.notebook, weight=1)

        marco, self.tabla_lexemas = self._crear_tabla(
            self.notebook,
            [
                ("n", "No.", 50),
                ("lexema", "Lexema", 180),
                ("tipo", "Tipo de token", 130),
                ("fila", "Fila", 50),
                ("col", "Columna", 70),
            ],
        )
        self.notebook.add(marco, text="Lexemas")

        marco, self.tabla_errores = self._crear_tabla(
            self.notebook,
            [
                ("n", "No.", 40),
                ("cat", "Categoría", 90),
                ("lexema", "Lexema", 110),
                ("desc", "Descripción", 360),
                ("fila", "Fila", 45),
                ("col", "Col.", 45),
            ],
        )
        self.marco_errores = marco
        self.notebook.add(marco, text="Errores")

        marco, self.tabla_ops = self._crear_tabla(
            self.notebook,
            [
                ("n", "No.", 40),
                ("op", "Operación", 120),
                ("operandos", "Operandos", 230),
                ("res", "Resultado", 110),
                ("estado", "Estado", 90),
            ],
        )
        self.notebook.add(marco, text="Operaciones")

        self._construir_pestana_arboles()
        self._construir_pestana_reportes()

    def _construir_pestana_arboles(self):
        marco = ttk.Frame(self.notebook)
        barra = ttk.Frame(marco)
        barra.pack(fill=tk.X, padx=6, pady=6)
        ttk.Label(barra, text="Árbol:").pack(side=tk.LEFT)
        self.combo_arboles = ttk.Combobox(barra, state="readonly", width=42)
        self.combo_arboles.pack(side=tk.LEFT, padx=6)
        self.combo_arboles.bind("<<ComboboxSelected>>", lambda _e: self._mostrar_arbol_seleccionado())

        zona = ttk.Frame(marco)
        zona.pack(fill=tk.BOTH, expand=True)
        self.canvas_arbol = tk.Canvas(zona, background="white", highlightthickness=0, bd=0)
        sb_y = ttk.Scrollbar(zona, orient="vertical", command=self.canvas_arbol.yview)
        sb_x = ttk.Scrollbar(zona, orient="horizontal", command=self.canvas_arbol.xview)
        self.canvas_arbol.configure(yscrollcommand=sb_y.set, xscrollcommand=sb_x.set)
        self.canvas_arbol.grid(row=0, column=0, sticky="nsew")
        sb_y.grid(row=0, column=1, sticky="ns")
        sb_x.grid(row=1, column=0, sticky="ew")
        zona.rowconfigure(0, weight=1)
        zona.columnconfigure(0, weight=1)
        self.notebook.add(marco, text="Árboles")

    def _construir_pestana_reportes(self):
        marco = ttk.Frame(self.notebook)
        botones = ttk.Frame(marco)
        botones.pack(fill=tk.X, padx=6, pady=6)
        self._crear_boton_plano(botones, "Abrir reporte HTML", self.abrir_reporte_html).pack(
            side=tk.LEFT, padx=(0, 6)
        )
        self._crear_boton_plano(
            botones, "Abrir carpeta de reportes", lambda: self._abrir_en_sistema(self.reportes_dir)
        ).pack(side=tk.LEFT)
        self.txt_reportes = scrolledtext.ScrolledText(
            marco, font=("Consolas", 10), height=10, relief=tk.FLAT, bd=0, highlightthickness=0
        )
        self.txt_reportes.pack(fill=tk.BOTH, expand=True, padx=6, pady=(0, 6))
        self.notebook.add(marco, text="Reportes")

    # ------------------------------------------------------------------ página AYUDA
    def _construir_pagina_ayuda(self, pagina):
        tk.Label(pagina, text="Ayuda", font=("Segoe UI", 18, "bold"), background="white").pack(pady=(20, 4))
        tk.Label(
            pagina,
            text="Documentación e información del proyecto",
            font=("Segoe UI", 11),
            background="white",
            foreground="#555555",
        ).pack(pady=(0, 16))

        fila = tk.Frame(pagina, background="white")
        fila.pack(pady=6)
        self._crear_boton_plano(fila, "Manual de Usuario", lambda: self._abrir_manual("Manual_Usuario.pdf")).pack(
            side=tk.LEFT, padx=12
        )
        self._crear_boton_plano(fila, "Manual Técnico", lambda: self._abrir_manual("Manual_Tecnico.pdf")).pack(
            side=tk.LEFT, padx=12
        )
        self._crear_boton_plano(fila, "Abrir carpeta docs/", lambda: self._abrir_en_sistema(self.docs_dir)).pack(
            side=tk.LEFT, padx=12
        )

        temas = tk.LabelFrame(
            pagina, text="Temas de Ayuda", font=("Segoe UI", 12), background="white", padx=30, pady=16
        )
        temas.pack(pady=24)
        datos = (
            ("Nombre:", self.NOMBRE_ESTUDIANTE),
            ("Carnet:", self.carnet),
            ("Curso:", self.CURSO),
            ("Proyecto:", "Analizador Léxico en LSON"),
        )
        for i, (campo, valor) in enumerate(datos):
            tk.Label(
                temas, text=campo, font=("Segoe UI", 12, "bold"), background="white", anchor="e"
            ).grid(row=i, column=0, sticky="e", padx=(0, 10), pady=3)
            tk.Label(temas, text=valor, font=("Segoe UI", 12), background="white", anchor="w").grid(
                row=i, column=1, sticky="w", pady=3
            )

    # ------------------------------------------------------------------ archivos
    def abrir_archivo(self):
        ruta = filedialog.askopenfilename(
            title="Abrir archivo LSON",
            filetypes=[("Archivos LSON", "*.lson"), ("Todos los archivos", "*.*")],
        )
        if not ruta:
            return
        try:
            with open(ruta, "r", encoding="utf-8-sig") as f:
                contenido = f.read()
        except (OSError, UnicodeDecodeError) as exc:
            messagebox.showerror("Abrir", f"No se pudo abrir el archivo:\n{exc}")
            return
        self.editor.delete("1.0", tk.END)
        self.editor.insert("1.0", contenido)
        self.editor.edit_reset()
        self.ruta_actual = ruta
        self.root.title(f"Proyecto 1 - {os.path.basename(ruta)}")
        self.estado_var.set(f"Archivo cargado: {ruta}")
        self.mostrar_pagina("inicio")

    def guardar_archivo(self) -> bool:
        if not self.ruta_actual:
            return self.guardar_como()
        try:
            with open(self.ruta_actual, "w", encoding="utf-8") as f:
                f.write(self.editor.get("1.0", "end-1c")) 
                
        except OSError as exc:
            messagebox.showerror("Guardar", f"No se pudo guardar el archivo:\n{exc}")
            return False
        self.estado_var.set(f"Archivo guardado: {self.ruta_actual}")
        messagebox.showinfo("Guardar", "Archivo guardado correctamente.")
        return True

    def guardar_como(self) -> bool:
        ruta = filedialog.asksaveasfilename(
            title="Guardar archivo LSON como",
            defaultextension=".lson",
            filetypes=[("Archivos LSON", "*.lson"), ("Todos los archivos", "*.*")],
        )
        if not ruta:
            return False
        anterior = self.ruta_actual
        self.ruta_actual = ruta
        if not self.guardar_archivo():
            self.ruta_actual = anterior
            return False
        self.root.title(f"Proyecto 1 - {os.path.basename(ruta)}")
        return True

    def salir(self):
        self.root.destroy()

    # ------------------------------------------------------------------ análisis
    @staticmethod
    def _limpiar_tabla(tabla):
        for item in tabla.get_children():
            tabla.delete(item)

    def _llenar_errores(self, tabla, errores):
        self._limpiar_tabla(tabla)
        for i, er in enumerate(errores, start=1):
            tabla.insert("", tk.END, values=(i, er.categoria, er.lexema, er.descripcion, er.fila, er.columna))

    def ir_a_errores(self):
        """Muestra la pestaña de errores en la misma ventana."""
        self.mostrar_pagina("inicio")
        self.notebook.select(self.marco_errores)
        if not self.analisis_hecho:
            self.estado_var.set("Todavía no se ha ejecutado ningún análisis. Pulsa Analizar primero.")
        elif not self.ultimo_errores:
            self.estado_var.set("No se detectaron errores en el último análisis.")
        else:
            self.estado_var.set(f"Errores del último análisis: {len(self.ultimo_errores)}")

    def analizar_lson(self):
        texto = self.editor.get("1.0", "end-1c")
        if not texto.strip():
            messagebox.showwarning("Analizar", "El editor está vacío. Abre o escribe un archivo LSON primero.")
            return

        try:
            tokens, err_lex = AnalizadorLexicoAFD(texto).analizar()
            operaciones, presentacion, err_est = ParserLSON(tokens).parsear()
            ops_eval, err_mat = EvaluadorLSON(operaciones).evaluar_todas()
            errores = sorted(err_lex + err_est + err_mat, key=lambda e: (e.fila, e.columna))

            gen = GeneradorReportes(self.carnet, self.reportes_dir)
            ruta_json = gen.guardar_errores_json(errores)
            rutas_arboles = gen.generar_arboles(ops_eval, presentacion)
            ruta_html = gen.guardar_tablas_html(tokens, errores, ops_eval, "Resultados LSON", rutas_arboles)
        except Exception as exc:
            messagebox.showerror("Analizar", f"Ocurrió un error inesperado durante el análisis:\n{exc!r}")
            return

        self.ultimo_tokens = tokens
        self.ultimo_errores = errores
        self.ultimas_operaciones = ops_eval
        self.analisis_hecho = True
        self.ruta_html = ruta_html

        self._limpiar_tabla(self.tabla_lexemas)
        for i, t in enumerate(tokens, start=1):
            self.tabla_lexemas.insert("", tk.END, values=(i, t.lexema, t.tipo, t.fila, t.columna))

        self._llenar_errores(self.tabla_errores, errores)

        self._limpiar_tabla(self.tabla_ops)
        for i, op in enumerate(ops_eval, start=1):
            resultado = formatear_numero(op.resultado) if op.resultado is not None else "N/A"
            self.tabla_ops.insert("", tk.END, values=(i, op.operacion, op.operandos_texto(), resultado, op.estado))

        self._cargar_arboles(rutas_arboles)

        self.txt_reportes.delete("1.0", tk.END)
        self.txt_reportes.insert(
            tk.END, f"JSON de errores:\n  {ruta_json}\n\nTablas HTML:\n  {ruta_html}\n\nÁrboles:\n"
        )
        for r in rutas_arboles:
            self.txt_reportes.insert(tk.END, f"  - {r}\n")
        if gen.advertencias:
            self.txt_reportes.insert(tk.END, "\nAdvertencias:\n")
            for a in gen.advertencias:
                self.txt_reportes.insert(tk.END, f"  - {a}\n")

        resumen = f"Lexemas: {len(tokens)} | Operaciones: {len(ops_eval)} | Errores: {len(errores)}"
        self.estado_var.set(resumen)
        if gen.advertencias:
            messagebox.showwarning("Análisis completo", resumen + "\n\n" + "\n".join(gen.advertencias))
        else:
            messagebox.showinfo("Análisis completo", resumen)

    # ------------------------------------------------------------------ árboles en pantalla
    def _cargar_arboles(self, rutas):
        self.imagenes_arboles = {}
        for ruta in rutas:
            if ruta.lower().endswith(".png"):
                nombre = os.path.basename(ruta)
                if nombre.startswith("ARBOL_"):
                    nombre = "Todas las operaciones (" + nombre + ")"
                self.imagenes_arboles[nombre] = ruta
        nombres = list(self.imagenes_arboles)
        self.combo_arboles["values"] = nombres
        self.canvas_arbol.delete("all")
        self._foto_actual = None
        if nombres:
            self.combo_arboles.current(0)
            self._mostrar_arbol_seleccionado()
        else:
            self.combo_arboles.set("")
            self.canvas_arbol.create_text(
                20, 20, anchor="nw", text="No hay árboles para mostrar (no hay operaciones válidas o falta Graphviz)."
            )

    def _mostrar_arbol_seleccionado(self):
        ruta = self.imagenes_arboles.get(self.combo_arboles.get())
        if not ruta:
            return
        self.canvas_arbol.delete("all")
        try:
            self._foto_actual = tk.PhotoImage(file=ruta)
        except tk.TclError as exc:
            self.canvas_arbol.create_text(20, 20, anchor="nw", text=f"No se pudo mostrar la imagen:\n{exc}")
            return
        self.canvas_arbol.create_image(0, 0, anchor="nw", image=self._foto_actual)
        self.canvas_arbol.configure(scrollregion=self.canvas_arbol.bbox("all"))

    # ------------------------------------------------------------------ utilidades de ayuda
    def _abrir_en_sistema(self, ruta: str):
        try:
            if sys.platform.startswith("win"):
                os.startfile(ruta)  # type: ignore[attr-defined]
            elif sys.platform == "darwin":
                subprocess.Popen(["open", ruta])
            else:
                subprocess.Popen(["xdg-open", ruta])
        except Exception as exc:
            messagebox.showerror("Abrir", f"No se pudo abrir:\n{ruta}\n\n{exc}")

    def _abrir_manual(self, nombre_archivo: str):
        ruta = os.path.join(self.docs_dir, nombre_archivo)
        if os.path.exists(ruta):
            self._abrir_en_sistema(ruta)
        else:
            messagebox.showwarning("Documentación", f"No se encontró {nombre_archivo} en la carpeta docs/.")

    def abrir_reporte_html(self):
        if not self.ruta_html or not os.path.exists(self.ruta_html):
            messagebox.showinfo("Reporte", "Todavía no hay un reporte. Pulsa Analizar primero.")
            return
        webbrowser.open("file://" + os.path.abspath(self.ruta_html).replace(os.sep, "/"))
