from __future__ import annotations

import html
import json
import os
import shutil
import subprocess

from afd_lexer import ErrorReporte, Token
from parser_lson import NodoOperacion, formatear_numero


def _normalizar(texto: str) -> str:
    # Minúsculas y sin tildes, para comparar "Círculo" con "circulo"
    t = texto.strip().lower()
    for con, sin in (("á", "a"), ("é", "e"), ("í", "i"), ("ó", "o"), ("ú", "u"), ("ü", "u"), ("ñ", "n")):
        t = t.replace(con, sin)
    return t


# Nombres en español -> nombres de color de Graphviz
COLORES = {
    "amarillo": "yellow", "rojo": "red", "azul": "blue", "verde": "green",
    "negro": "black", "blanco": "white", "naranja": "orange", "anaranjado": "orange",
    "morado": "purple", "violeta": "violet", "rosado": "pink", "rosa": "pink",
    "gris": "gray", "celeste": "lightblue", "cafe": "brown", "marron": "brown",
    "dorado": "gold", "turquesa": "turquoise", "cian": "cyan", "magenta": "magenta",
    "lila": "plum", "plateado": "silver",
}

# Nombres en español -> formas de Graphviz.
# OJO: el ejemplo del ingeniero usa "Circulo" y el grafo resultante se ve como óvalo,
# por eso "circulo" se mapea a "ellipse". Si prefieres un círculo perfecto, cambia a "circle".
FORMAS = {
    "circulo": "ellipse", "elipse": "ellipse", "oval": "ellipse", "ovalo": "ellipse",
    "rectangulo": "box", "caja": "box", "cuadrado": "square", "rombo": "diamond",
    "triangulo": "triangle", "hexagono": "hexagon", "octagono": "octagon",
    "paralelogramo": "parallelogram", "trapecio": "trapezium", "estrella": "star",
    "casa": "house",
}

COLOR_FONDO_DEFECTO = "yellow"
COLOR_FUENTE_DEFECTO = "red"
FORMA_DEFECTO = "ellipse"


class GeneradorReportes:
    # Genera ERRORES_<CARNET>.json, tablas HTML y árboles de operaciones
    def __init__(self, carnet: str, carpeta_salida: str):
        self.carnet = carnet
        self.carpeta_salida = carpeta_salida
        self.advertencias: list[str] = []
        self.dot_exe = shutil.which("dot")
        os.makedirs(self.carpeta_salida, exist_ok=True)

    # ------------------------------------------------------------------ ERRORES_<CARNET>.json
    def guardar_errores_json(self, errores: list[ErrorReporte]) -> str:
        ruta = os.path.join(self.carpeta_salida, f"ERRORES_{self.carnet}.json")
        datos = [
            {
                "numero": idx + 1,
                "categoria": err.categoria,
                "lexema": err.lexema,
                "descripcion": err.descripcion,
                "fila": err.fila,
                "columna": err.columna,
            }
            for idx, err in enumerate(errores)
        ]
        with open(ruta, "w", encoding="utf-8") as archivo:
            json.dump(datos, archivo, indent=2, ensure_ascii=False)
        return ruta

    # ------------------------------------------------------------------ RESULTADOS_<CARNET>.html
    def guardar_tablas_html(
        self,
        tokens: list[Token],
        errores: list[ErrorReporte],
        operaciones: list[NodoOperacion],
        titulo: str = "Resultados LSON",
        arboles: list[str] | None = None,
    ) -> str:
        ruta = os.path.join(self.carpeta_salida, f"RESULTADOS_{self.carnet}.html")
        e = html.escape

        filas_tokens = "\n".join(
            f"<tr><td>{i + 1}</td><td>{e(t.lexema)}</td><td>{e(t.tipo)}</td>"
            f"<td>{t.fila}</td><td>{t.columna}</td></tr>"
            for i, t in enumerate(tokens)
        )

        filas_errores = "\n".join(
            f"<tr><td>{i + 1}</td><td>{e(er.categoria)}</td><td>{e(er.lexema)}</td>"
            f"<td>{e(er.descripcion)}</td><td>{er.fila}</td><td>{er.columna}</td></tr>"
            for i, er in enumerate(errores)
        )

        filas_ops = "\n".join(
            f"<tr><td>{i + 1}</td><td>{e(op.operacion)}</td><td>{e(op.operandos_texto())}</td>"
            f"<td>{e(formatear_numero(op.resultado))}</td><td>{e(op.estado)}</td></tr>"
            for i, op in enumerate(operaciones)
        )

        imagenes = [os.path.basename(r) for r in (arboles or []) if r.lower().endswith(".png")]
        seccion_arboles = ""
        if imagenes:
            figuras = "\n".join(
                f'<figure><img src="{e(nombre)}" alt="{e(nombre)}"><figcaption>{e(nombre)}</figcaption></figure>'
                for nombre in imagenes
            )
            seccion_arboles = f"<h2>Árboles de operaciones</h2>\n{figuras}"

        contenido = f"""<!DOCTYPE html>
<html lang="es">
<head>
  <meta charset="UTF-8">
  <title>{e(titulo)}</title>
  <style>
    body {{ font-family: Arial, sans-serif; margin: 24px; background: #f6f7fb; color: #1f2937; }}
    h1, h2 {{ color: #111827; }}
    table {{ width: 100%; border-collapse: collapse; margin-bottom: 28px; background: #fff; }}
    th, td {{ border: 1px solid #d1d5db; padding: 8px 10px; text-align: left; }}
    th {{ background: #1e3a8a; color: #fff; }}
    tr:nth-child(even) {{ background: #f9fafb; }}
    figure {{ display: inline-block; margin: 8px; background: #fff; padding: 8px; border: 1px solid #d1d5db; }}
    img {{ max-width: 100%; }}
  </style>
</head>
<body>
  <h1>{e(titulo)} - {e(self.carnet)}</h1>

  <h2>Tabla de Lexemas</h2>
  <table>
    <thead><tr><th>No.</th><th>Lexema</th><th>Tipo de token</th><th>Fila</th><th>Columna</th></tr></thead>
    <tbody>{filas_tokens or '<tr><td colspan="5">Sin lexemas</td></tr>'}</tbody>
  </table>

  <h2>Tabla de Errores</h2>
  <table>
    <thead><tr><th>No.</th><th>Categoría</th><th>Lexema</th><th>Descripción</th><th>Fila</th><th>Columna</th></tr></thead>
    <tbody>{filas_errores or '<tr><td colspan="6">Sin errores</td></tr>'}</tbody>
  </table>

  <h2>Tabla de Operaciones</h2>
  <table>
    <thead><tr><th>No.</th><th>Operación</th><th>Operandos</th><th>Resultado</th><th>Estado</th></tr></thead>
    <tbody>{filas_ops or '<tr><td colspan="5">Sin operaciones</td></tr>'}</tbody>
  </table>

  {seccion_arboles}
</body>
</html>
"""
        with open(ruta, "w", encoding="utf-8") as archivo:
            archivo.write(contenido)
        return ruta

    # ------------------------------------------------------------------ estilo del árbol
    def _estilo(self, presentacion: dict) -> tuple[str, str, str]:
        fondo = self._color(presentacion.get("Color-Fondo-Nodo"), COLOR_FONDO_DEFECTO, "Color-Fondo-Nodo")
        fuente = self._color(presentacion.get("Color-Fuente-Nodo"), COLOR_FUENTE_DEFECTO, "Color-Fuente-Nodo")

        forma = FORMA_DEFECTO
        forma_txt = presentacion.get("Forma-Nodo")
        if forma_txt:
            forma = FORMAS.get(_normalizar(forma_txt))
            if forma is None:
                self.advertencias.append(f"Forma-Nodo '{forma_txt}' no reconocida; se usó la forma predeterminada.")
                forma = FORMA_DEFECTO
        return fondo, fuente, forma

    def _color(self, valor: str | None, defecto: str, clave: str) -> str:
        if not valor:
            return defecto
        nombre = _normalizar(valor)
        if nombre in COLORES:
            return COLORES[nombre]
        if len(valor) == 7 and valor.startswith("#") and all(c in "0123456789abcdefABCDEF" for c in valor[1:]):
            return valor  # color hexadecimal
        self.advertencias.append(f"{clave} '{valor}' no reconocido; se usó el color predeterminado.")
        return defecto

    # ------------------------------------------------------------------ árboles (Graphviz)
    @staticmethod
    def _esc(texto: str) -> str:
        return texto.replace("\\", "\\\\").replace('"', '\\"')

    def _agregar_nodo(self, nodo: NodoOperacion, lineas: list[str], contador: list[int]) -> str:
        nid = f"N{contador[0]}"
        contador[0] += 1
        lineas.append(f'  {nid} [label="{nodo.operacion}\\n{formatear_numero(nodo.resultado)}"];')

        for hijo in (nodo.valor1, nodo.valor2):
            if hijo is None:
                continue
            if isinstance(hijo, NodoOperacion):
                hijo_id = self._agregar_nodo(hijo, lineas, contador)
            else:
                hijo_id = f"N{contador[0]}"
                contador[0] += 1
                lineas.append(f'  {hijo_id} [label="{formatear_numero(hijo)}"];')
            lineas.append(f"  {nid} -> {hijo_id};")
        return nid

    def _construir_dot(self, operaciones: list[NodoOperacion], presentacion: dict) -> str:
        fondo, fuente, forma = self._estilo(presentacion)
        titulo = presentacion.get("Texto", "")

        atributos = ["rankdir=TB"]
        if titulo:
            atributos += [f'label="{self._esc(titulo)}"', "labelloc=t"]

        lineas = [
            "digraph Operaciones {",
            f"  graph [{' '.join(atributos)}];",
            f'  node [shape={forma} style=filled fillcolor="{fondo}" fontcolor="{fuente}"];',
        ]
        contador = [0]
        for op in operaciones:
            self._agregar_nodo(op, lineas, contador)
        lineas.append("}")
        return "\n".join(lineas)

    def _renderizar(self, contenido_dot: str, base: str) -> str:
        # Escribe el .dot y, si Graphviz está instalado, genera el .png
        ruta_dot = base + ".dot"
        with open(ruta_dot, "w", encoding="utf-8") as archivo:
            archivo.write(contenido_dot)
        if not self.dot_exe:
            return ruta_dot

        ruta_png = base + ".png"
        try:
            r = subprocess.run(
                [self.dot_exe, "-Tpng", ruta_dot, "-o", ruta_png],
                capture_output=True, text=True, check=False,
            )
        except OSError as exc:
            self.advertencias.append(f"No se pudo ejecutar Graphviz: {exc}")
            return ruta_dot
        if r.returncode != 0 or not os.path.exists(ruta_png):
            self.advertencias.append(f"Graphviz no pudo generar {os.path.basename(ruta_png)}: {r.stderr.strip()}")
            return ruta_dot
        return ruta_png

    def _limpiar_arboles_anteriores(self):
        for nombre in os.listdir(self.carpeta_salida):
            es_nuestro = nombre.startswith("arbol_") or nombre.startswith(f"ARBOL_{self.carnet}")
            if es_nuestro and nombre.lower().endswith((".png", ".dot")):
                try:
                    os.remove(os.path.join(self.carpeta_salida, nombre))
                except OSError:
                    pass

    def generar_arboles(self, operaciones: list[NodoOperacion], presentacion: dict | None = None) -> list[str]:
        """Devuelve las rutas generadas: primero el árbol combinado (como el del ejemplo del
        ingeniero, con el título 'Texto') y luego un árbol por cada operación válida."""
        presentacion = presentacion or {}
        self.advertencias = []
        self._limpiar_arboles_anteriores()

        validas = [(i, op) for i, op in enumerate(operaciones, start=1) if op.estado == "EXITOSO"]
        if not validas:
            return []
        if not self.dot_exe:
            self.advertencias.append(
                "Graphviz (comando 'dot') no está instalado o no está en el PATH: solo se generaron archivos .dot."
            )

        rutas = []
        combinado = self._construir_dot([op for _, op in validas], presentacion)
        rutas.append(self._renderizar(combinado, os.path.join(self.carpeta_salida, f"ARBOL_{self.carnet}")))

        for idx, op in validas:
            dot = self._construir_dot([op], presentacion)
            rutas.append(self._renderizar(dot, os.path.join(self.carpeta_salida, f"arbol_{idx}_{op.operacion}")))
        return rutas


if __name__ == "__main__":
    from evaluador import EvaluadorLSON

    # Prueba rápida guardando en ../reportes
    carpeta_rep = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "reportes"))
    pot = NodoOperacion("POTENCIA", 10, 3, 7, 15)
    resta = NodoOperacion("RESTA", 4.5, pot, 6, 9)
    ops, errs = EvaluadorLSON([resta]).evaluar_todas()

    gen = GeneradorReportes("202402501", carpeta_rep)
    json_path = gen.guardar_errores_json(errs)
    arboles = gen.generar_arboles(
        ops, {"Texto": "Prueba", "Color-Fondo-Nodo": "Amarillo", "Color-Fuente-Nodo": "Rojo", "Forma-Nodo": "Circulo"}
    )
    html_path = gen.guardar_tablas_html([], errs, ops, "Prueba LSON", arboles)
    print("JSON:", json_path)
    print("HTML:", html_path)
    print("Árboles:", arboles)
    print("Advertencias:", gen.advertencias)