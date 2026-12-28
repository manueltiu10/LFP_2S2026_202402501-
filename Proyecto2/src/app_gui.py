import os
import shutil
import subprocess
import tkinter as tk
from tkinter import filedialog, messagebox, scrolledtext, ttk
from typing import Dict, List, Optional
from src.lexer import LexerAFD
from src.modelos import ErrorReporte, ModeloAgentes, Token
from src.parser import ParserGLC
from src.reportes import GeneradorReportes
from src.validator import ValidadorConsistencia


class AppAgentesGUI:
    # Interfaz con diseño de pestañas (Inicio / Ayuda) igual al proyecto anterior

    def __init__(self, root: tk.Tk) -> None:
        # Guarda la ventana e inicializa el estado del análisis actual
        self.root = root
        self.root.title("Proyecto 2 - Analizador de Equipos de Agentes (.agent)")
        self.root.geometry("1220x740")
        self.root.configure(bg="#f5f5f5")

        self.ruta_actual: Optional[str] = None
        self.tokens: List[Token] = []
        self.errores: List[ErrorReporte] = []
        self.modelo: Optional[ModeloAgentes] = None
        self.ultimo_resumen: Optional[dict] = None
        self.ultimo_dot: str = ""
        self.ultima_png_ok: bool = False

        self._construir_barra_superior()
        self._construir_paginas()
        self.mostrar_pagina("inicio")

    def _construir_barra_superior(self) -> None:
        # Crea la franja superior: pestañas Inicio/Ayuda a la izquierda y Salir a la derecha
        barra = tk.Frame(self.root, bg="#ececec", bd=1, relief=tk.SOLID)
        barra.pack(fill=tk.X)

        self.btn_tab_inicio = tk.Button(
            barra,
            text="Inicio",
            font=("Segoe UI", 10, "bold"),
            bd=0,
            padx=16,
            pady=8,
            bg="#ffffff",
            command=lambda: self.mostrar_pagina("inicio"),
        )
        self.btn_tab_inicio.pack(side=tk.LEFT)

        self.btn_tab_ayuda = tk.Button(
            barra,
            text="Ayuda",
            font=("Segoe UI", 10),
            bd=0,
            padx=16,
            pady=8,
            bg="#ececec",
            command=lambda: self.mostrar_pagina("ayuda"),
        )
        self.btn_tab_ayuda.pack(side=tk.LEFT)

        # Botón Salir pegado a la derecha como en tu diseño anterior
        tk.Button(
            barra,
            text="Salir",
            font=("Segoe UI", 10),
            bd=0,
            padx=16,
            pady=8,
            bg="#ececec",
            command=self.salir_aplicacion,
        ).pack(side=tk.RIGHT)

    def _construir_paginas(self) -> None:
        # Contenedor principal donde se alternan Inicio y Ayuda
        self.contenedor_paginas = tk.Frame(self.root, bg="#f5f5f5")
        self.contenedor_paginas.pack(fill=tk.BOTH, expand=True)

        self.pagina_inicio = tk.Frame(self.contenedor_paginas, bg="#f5f5f5")
        self.pagina_ayuda = tk.Frame(self.contenedor_paginas, bg="#ffffff")

        self._construir_pagina_inicio()
        self._construir_pagina_ayuda()

    def mostrar_pagina(self, nombre: str) -> None:
        # Cambia entre la vista Inicio y la vista Ayuda resaltando la pestaña activa
        if nombre == "inicio":
            self.pagina_ayuda.pack_forget()
            self.pagina_inicio.pack(fill=tk.BOTH, expand=True)
            self.btn_tab_inicio.configure(bg="#ffffff", font=("Segoe UI", 10, "bold"))
            self.btn_tab_ayuda.configure(bg="#ececec", font=("Segoe UI", 10))
        else:
            self.pagina_inicio.pack_forget()
            self.pagina_ayuda.pack(fill=tk.BOTH, expand=True)
            self.btn_tab_ayuda.configure(bg="#ffffff", font=("Segoe UI", 10, "bold"))
            self.btn_tab_inicio.configure(bg="#ececec", font=("Segoe UI", 10))

    def _construir_pagina_inicio(self) -> None:
        # Divide Inicio en Editor .agent (izquierda) y pestañas de resultados (derecha)
        panel = ttk.PanedWindow(self.pagina_inicio, orient=tk.HORIZONTAL)
        panel.pack(fill=tk.BOTH, expand=True, padx=6, pady=6)

        # Panel izquierdo: título, fila de acciones y editor
        marco_izq = tk.Frame(panel, bg="#ffffff", bd=1, relief=tk.SOLID)
        tk.Label(
            marco_izq,
            text="Editor .agent",
            font=("Segoe UI", 12),
            bg="#ffffff",
            pady=6,
        ).pack()

        fila_botones = tk.Frame(marco_izq, bg="#ffffff", padx=6, pady=4)
        fila_botones.pack(fill=tk.X)

        for texto, cmd in [
            ("Abrir", self.abrir_archivo),
            ("Analizar", self.analizar_codigo),
            ("Errores", self.ir_a_errores),
            ("Guardar", self.guardar_archivo),
            ("Guardar como", self.guardar_como),
            ("Exportar", self.exportar_resultados),
        ]:
            tk.Button(
                fila_botones,
                text=texto,
                font=("Segoe UI", 9),
                relief=tk.FLAT,
                bg="#ffffff",
                activebackground="#e5e7eb",
                command=cmd,
            ).pack(side=tk.LEFT, padx=4)

        # Campo compacto para el carnet usado en ERRORES_<CARNET>.json
        tk.Label(fila_botones, text="Carnet:", bg="#ffffff", font=("Segoe UI", 9)).pack(
            side=tk.LEFT, padx=(10, 2)
        )
        self.entrada_carnet = tk.Entry(fila_botones, width=11, font=("Segoe UI", 9))
        self.entrada_carnet.insert(0, "202402501")
        self.entrada_carnet.pack(side=tk.LEFT)

        self.editor = scrolledtext.ScrolledText(
            marco_izq, wrap=tk.NONE, font=("Consolas", 10), bd=0
        )
        self.editor.pack(fill=tk.BOTH, expand=True, padx=4, pady=4)
        panel.add(marco_izq, weight=1)

        # Panel derecho: pestañas de resultados estilo tabla clásica
        self.tabs_resultados = ttk.Notebook(panel)
        panel.add(self.tabs_resultados, weight=1)

        # Pestaña 1: Tokens
        tab_tokens = tk.Frame(self.tabs_resultados, bg="#ffffff")
        self.tabla_tokens = ttk.Treeview(
            tab_tokens,
            columns=("no", "lexema", "tipo", "fila", "col"),
            show="headings",
        )
        for col, titulo, ancho in [
            ("no", "No.", 55),
            ("lexema", "Lexema", 170),
            ("tipo", "Tipo de token", 150),
            ("fila", "Fila", 65),
            ("col", "Columna", 75),
        ]:
            self.tabla_tokens.heading(col, text=titulo)
            self.tabla_tokens.column(col, width=ancho, anchor=tk.W)
        self.tabla_tokens.pack(fill=tk.BOTH, expand=True)
        self.tabs_resultados.add(tab_tokens, text="Tokens")

        # Pestaña 2: Errores
        self.tab_errores = tk.Frame(self.tabs_resultados, bg="#ffffff")
        self.tabla_errores = ttk.Treeview(
            self.tab_errores,
            columns=("cat", "lex", "desc", "fila", "col"),
            show="headings",
        )
        for col, titulo, ancho in [
            ("cat", "Categoría", 95),
            ("lex", "Lexema", 110),
            ("desc", "Descripción", 250),
            ("fila", "Fila", 60),
            ("col", "Columna", 70),
        ]:
            self.tabla_errores.heading(col, text=titulo)
            self.tabla_errores.column(col, width=ancho, anchor=tk.W)
        self.tabla_errores.pack(fill=tk.BOTH, expand=True)
        self.tabs_resultados.add(self.tab_errores, text="Errores")

        # Pestaña 3: Resumen
        tab_resumen = tk.Frame(self.tabs_resultados, bg="#ffffff")
        self.texto_resumen = scrolledtext.ScrolledText(
            tab_resumen, wrap=tk.WORD, font=("Consolas", 10), state=tk.DISABLED
        )
        self.texto_resumen.pack(fill=tk.BOTH, expand=True, padx=6, pady=6)
        self.tabs_resultados.add(tab_resumen, text="Resumen")

        # Pestaña 4: Diagrama (DOT)
        tab_diagrama = tk.Frame(self.tabs_resultados, bg="#ffffff")
        self.texto_diagrama = scrolledtext.ScrolledText(
            tab_diagrama, wrap=tk.NONE, font=("Consolas", 10), state=tk.DISABLED
        )
        self.texto_diagrama.pack(fill=tk.BOTH, expand=True, padx=6, pady=6)
        self.tabs_resultados.add(tab_diagrama, text="Diagrama")

        # Pestaña 5: Reportes (rutas y tareas)
        tab_reportes = tk.Frame(self.tabs_resultados, bg="#ffffff")
        self.texto_reportes = scrolledtext.ScrolledText(
            tab_reportes, wrap=tk.WORD, font=("Consolas", 10), state=tk.DISABLED
        )
        self.texto_reportes.pack(fill=tk.BOTH, expand=True, padx=6, pady=6)
        self.tabs_resultados.add(tab_reportes, text="Reportes")

    def _construir_pagina_ayuda(self) -> None:
        # Reproduce la vista Ayuda con accesos a docs/ y cuadro Temas de Ayuda
        tk.Label(
            self.pagina_ayuda,
            text="Ayuda",
            font=("Segoe UI", 16, "bold"),
            bg="#ffffff",
        ).pack(pady=(36, 4))

        tk.Label(
            self.pagina_ayuda,
            text="Documentación e información del proyecto",
            font=("Segoe UI", 10),
            fg="#6b7280",
            bg="#ffffff",
        ).pack(pady=(0, 20))

        fila_docs = tk.Frame(self.pagina_ayuda, bg="#ffffff")
        fila_docs.pack(pady=8)

        tk.Button(
            fila_docs,
            text="Manual de Usuario",
            bg="#e5e7eb",
            relief=tk.FLAT,
            padx=14,
            pady=8,
            command=lambda: self._abrir_recurso("docs/Manual_Usuario.pdf"),
        ).pack(side=tk.LEFT, padx=8)

        tk.Button(
            fila_docs,
            text="Manual Técnico",
            bg="#ffffff",
            relief=tk.FLAT,
            padx=14,
            pady=8,
            command=lambda: self._abrir_recurso("docs/Manual_Tecnico.pdf"),
        ).pack(side=tk.LEFT, padx=8)

        tk.Button(
            fila_docs,
            text="Abrir carpeta docs/",
            bg="#ffffff",
            relief=tk.FLAT,
            padx=14,
            pady=8,
            command=lambda: self._abrir_recurso("docs"),
        ).pack(side=tk.LEFT, padx=8)

        caja_datos = tk.LabelFrame(
            self.pagina_ayuda,
            text="Temas de Ayuda",
            bg="#ffffff",
            padx=28,
            pady=18,
            font=("Segoe UI", 10),
        )
        caja_datos.pack(pady=24)

        datos = [
            ("Nombre:", "Manuel Angel Tíu Sanic"),
            ("Carnet:", "202402501"),
            ("Curso:", "Lenguajes Formales y de Programación"),
            ("Proyecto:", "Proyecto 2 - Analizador de Equipos de Agentes (.agent)"),
        ]
        for fila, (etiqueta, valor) in enumerate(datos):
            tk.Label(caja_datos, text=etiqueta, font=("Segoe UI", 10, "bold"), bg="#ffffff").grid(
                row=fila, column=0, sticky=tk.E, padx=(0, 10), pady=3
            )
            tk.Label(caja_datos, text=valor, font=("Segoe UI", 10), bg="#ffffff").grid(
                row=fila, column=1, sticky=tk.W, pady=3
            )

    def _abrir_recurso(self, ruta_relativa: str) -> None:
        # Abre un PDF o carpeta en Windows si existe; si no, avisa al usuario
        if not os.path.exists(ruta_relativa):
            messagebox.showwarning("No encontrado", f"No se encontró:\n{ruta_relativa}")
            return
        os.startfile(os.path.abspath(ruta_relativa))

    def ir_a_errores(self) -> None:
        # Cambia directamente a la pestaña Errores dentro de Inicio
        self.mostrar_pagina("inicio")
        self.tabs_resultados.select(self.tab_errores)

    def abrir_archivo(self) -> None:
        # Abre un archivo .agent cerrando el descriptor de forma segura
        ruta = filedialog.askopenfilename(
            title="Abrir archivo .agent",
            filetypes=[("Archivos Agent", "*.agent"), ("Todos los archivos", "*.*")],
        )
        if not ruta:
            return
        with open(ruta, encoding="utf-8") as f:
            contenido = f.read()
        self.editor.delete("1.0", tk.END)
        self.editor.insert("1.0", contenido)
        self.ruta_actual = ruta

    def guardar_archivo(self) -> None:
        # Guarda sobre el archivo actual o abre Guardar como si no existe ruta
        if not self.ruta_actual:
            self.guardar_como()
            return
        contenido = self.editor.get("1.0", tk.END)
        with open(self.ruta_actual, "w", encoding="utf-8") as f:
            f.write(contenido)
        messagebox.showinfo("Guardado", f"Archivo guardado en:\n{self.ruta_actual}")

    def guardar_como(self) -> None:
        # Solicita una ruta nueva para guardar el archivo .agent
        ruta = filedialog.asksaveasfilename(
            title="Guardar archivo .agent",
            defaultextension=".agent",
            filetypes=[("Archivos Agent", "*.agent"), ("Todos los archivos", "*.*")],
        )
        if not ruta:
            return
        self.ruta_actual = ruta
        self.guardar_archivo()

    def _set_texto(self, widget: scrolledtext.ScrolledText, texto: str) -> None:
        # Reemplaza el contenido de un área de solo lectura
        widget.configure(state=tk.NORMAL)
        widget.delete("1.0", tk.END)
        widget.insert("1.0", texto)
        widget.configure(state=tk.DISABLED)

    def _limpiar_tablas(self) -> None:
        # Limpia las tablas antes de cargar resultados nuevos
        for tabla in (self.tabla_tokens, self.tabla_errores):
            for item in tabla.get_children():
                tabla.delete(item)

    def analizar_codigo(self) -> None:
        # Ejecuta AFD -> GLC -> Validador y muestra popup con total de tokens
        fuente = self.editor.get("1.0", tk.END)
        self._limpiar_tablas()

        lexer = LexerAFD()
        tokens, errores_lex = lexer.analizar(fuente)

        parser = ParserGLC(tokens)
        modelo, errores_sin = parser.parsear()

        validador = ValidadorConsistencia()
        errores_sem = validador.validar(modelo)

        self.tokens = tokens
        self.errores = errores_lex + errores_sin + errores_sem
        self.modelo = modelo

        # Llena tabla de tokens numerados
        for idx, tok in enumerate(tokens, start=1):
            self.tabla_tokens.insert(
                "", tk.END, values=(idx, tok.lexema, tok.tipo, tok.fila, tok.columna)
            )

        # Llena tabla de errores
        for err in self.errores:
            self.tabla_errores.insert(
                "",
                tk.END,
                values=(err.categoria, err.lexema, err.descripcion, err.fila, err.columna),
            )

        total_tokens = max(0, len(tokens) - 1)
        messagebox.showinfo(
            "Análisis completado",
            f"Tokens analizados: {total_tokens}\nErrores detectados: {len(self.errores)}",
        )

        # Si hay errores, no se generan reportes finales del modelo
        if self.errores:
            self.ultimo_resumen = None
            self.ultimo_dot = ""
            msg = "No se generan reportes finales porque hay errores. Usa Exportar para JSON."
            self._set_texto(self.texto_resumen, msg)
            self._set_texto(self.texto_diagrama, msg)
            self._set_texto(self.texto_reportes, msg)
            self.tabs_resultados.select(self.tab_errores)
            return

        gen = GeneradorReportes()
        resumen = gen.calcular_resumen(modelo)
        dot = gen.generar_dot(modelo)
        self.ultimo_resumen = resumen
        self.ultimo_dot = dot

        texto_res = (
            f"Organizaciones: {resumen['total_organizaciones']}\n"
            f"Agentes por organización: {resumen['agentes_por_org']}\n"
            f"Tareas por agente: {resumen['tareas_por_agente']}\n"
            f"Agentes sin tareas: {resumen['agentes_sin_tareas'] or ['Ninguno']}\n"
            f"Total comunicaciones: {resumen['total_comunicaciones']}"
        )
        self._set_texto(self.texto_resumen, texto_res)
        self._set_texto(self.texto_diagrama, dot)

        agentes_map = modelo.mapa_agentes()
        lineas_tareas = ["Asignación de tareas:"]
        for tar in modelo.tareas:
            org = agentes_map[tar.asignada_a].organizacion if tar.asignada_a in agentes_map else "N/A"
            lineas_tareas.append(f"- {tar.id} ({org} / {tar.asignada_a}): {tar.descripcion}")
        self._set_texto(self.texto_reportes, "\n".join(lineas_tareas))

    def exportar_resultados(self) -> None:
        # Exporta ERRORES_<CARNET>.json o los reportes HTML/DOT (+ PNG si hay Graphviz)
        if self.modelo is None:
            messagebox.showwarning("Sin análisis", "Primero ejecuta 'Analizar'.")
            return

        carnet = self.entrada_carnet.get().strip() or "202402501"
        gen = GeneradorReportes(carpeta_salida="output", carnet=carnet)

        if self.errores:
            ruta_json = gen.exportar_errores_json(self.errores)
            messagebox.showinfo("Errores exportados", f"Se guardó:\n{ruta_json}")
            return

        ruta_dot = gen.carpeta / "diagrama_relaciones.dot"
        gen.carpeta.mkdir(parents=True, exist_ok=True)
        ruta_dot.write_text(gen.generar_dot(self.modelo), encoding="utf-8")

        png_ok = False
        if shutil.which("dot"):
            ruta_png = gen.carpeta / "diagrama_relaciones.png"
            res = subprocess.run(
                ["dot", "-Tpng", str(ruta_dot), "-o", str(ruta_png)],
                check=False,
            )
            png_ok = res.returncode == 0

        rutas: Dict[str, object] = gen.generar_reportes_html(self.modelo, incluir_png=png_ok)
        detalle = "\n".join(f"{k}: {v}" for k, v in rutas.items())
        if png_ok:
            detalle += f"\npng: {gen.carpeta / 'diagrama_relaciones.png'}"

        self._set_texto(self.texto_reportes, f"Archivos exportados en output/:\n{detalle}")
        messagebox.showinfo("Reportes exportados", f"Archivos generados:\n{detalle}")

    def salir_aplicacion(self) -> None:
        # Cierra la ventana y termina la aplicación
        self.root.destroy()
