import html
import json
import os
import shutil
import subprocess
from afd_lexer import ErrorReporte, Token
from parser_lson import NodoOperacion


class GeneradorReportes:
    # Genera ERRORES_<CARNET>.json, tablas HTML y árboles de operaciones
    def __init__(self, carnet: str, carpeta_salida: str):
        self.carnet = carnet
        self.carpeta_salida = carpeta_salida
        os.makedirs(self.carpeta_salida, exist_ok=True)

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

    def _formatear_operando(self, valor) -> str:
        if isinstance(valor, NodoOperacion):
            if valor.resultado is not None:
                return f"{valor.operacion}({valor.resultado})"
            return valor.operacion
        return str(valor)

    def guardar_tablas_html(
        self,
        tokens: list[Token],
        errores: list[ErrorReporte],
        operaciones: list[NodoOperacion],
        titulo: str = "Resultados LSON",
    ) -> str:
        ruta = os.path.join(self.carpeta_salida, f"RESULTADOS_{self.carnet}.html")

        filas_tokens = "\n".join(
            f"<tr><td>{i + 1}</td><td>{html.escape(t.lexema)}</td><td>{html.escape(t.tipo)}</td>"
            f"<td>{t.fila}</td><td>{t.columna}</td></tr>"
            for i, t in enumerate(tokens)
        )

        filas_errores = "\n".join(
            f"<tr><td>{i + 1}</td><td>{html.escape(e.categoria)}</td><td>{html.escape(e.lexema)}</td>"
            f"<td>{html.escape(e.descripcion)}</td><td>{e.fila}</td><td>{e.columna}</td></tr>"
            for i, e in enumerate(errores)
        )

        filas_ops = "\n".join(
            f"<tr><td>{i + 1}</td><td>{html.escape(op.operacion)}</td>"
            f"<td>{html.escape(self._formatear_operando(op.valor1) + (', ' + self._formatear_operando(op.valor2) if op.valor2 is not None else ''))}</td>"
            f"<td>{html.escape(str(op.resultado))}</td><td>{html.escape(op.estado)}</td></tr>"
            for i, op in enumerate(operaciones)
        )

        contenido = f"""<!DOCTYPE html>
<html lang="es">
<head>
  <meta charset="UTF-8">
  <title>{html.escape(titulo)}</title>
  <style>
    body {{ font-family: Arial, sans-serif; margin: 24px; background: #f6f7fb; color: #1f2937; }}
    h1, h2 {{ color: #111827; }}
    table {{ width: 100%; border-collapse: collapse; margin-bottom: 28px; background: #fff; }}
    th, td {{ border: 1px solid #d1d5db; padding: 8px 10px; text-align: left; }}
    th {{ background: #1e3a8a; color: #fff; }}
    tr:nth-child(even) {{ background: #f9fafb; }}
  </style>
</head>
<body>
  <h1>{html.escape(titulo)} - {html.escape(self.carnet)}</h1>

  <h2>Tabla de Lexemas</h2>
  <table>
    <thead><tr><th>#</th><th>Lexema</th><th>Tipo</th><th>Fila</th><th>Columna</th></tr></thead>
    <tbody>{filas_tokens or '<tr><td colspan="5">Sin tokens</td></tr>'}</tbody>
  </table>

  <h2>Tabla de Errores</h2>
  <table>
    <thead><tr><th>#</th><th>Categoría</th><th>Lexema</th><th>Descripción</th><th>Fila</th><th>Columna</th></tr></thead>
    <tbody>{filas_errores or '<tr><td colspan="6">Sin errores</td></tr>'}</tbody>
  </table>

  <h2>Tabla de Operaciones</h2>
  <table>
    <thead><tr><th>#</th><th>Operación</th><th>Operandos</th><th>Resultado</th><th>Estado</th></tr></thead>
    <tbody>{filas_ops or '<tr><td colspan="5">Sin operaciones</td></tr>'}</tbody>
  </table>
</body>
</html>
"""
        with open(ruta, "w", encoding="utf-8") as archivo:
            archivo.write(contenido)
        return ruta

    def _mapear_forma(self, forma: str | None) -> str:
        formas = {
            "circulo": "circle",
            "rectangulo": "box",
            "oval": "ellipse",
            "ovalo": "ellipse",
            "rombo": "diamond",
        }
        if not forma:
            return "ellipse"
        return formas.get(forma.strip().lower(), "ellipse")

    def _agregar_nodos_dot(self, nodo: NodoOperacion, lineas: list[str], contador: list[int], estilo: dict):
        node_id = f"n{contador[0]}"
        contador[0] += 1

        fondo = estilo.get("Color-Fondo-Nodo", "Amarillo")
        fuente = estilo.get("Color-Fuente-Nodo", "Rojo")
        forma = self._mapear_forma(estilo.get("Forma-Nodo"))

        # Traducción simple de colores comunes para Graphviz
        colores = {
            "amarillo": "yellow",
            "rojo": "red",
            "azul": "lightblue",
            "verde": "lightgreen",
            "blanco": "white",
            "negro": "black",
        }
        fillcolor = colores.get(fondo.strip().lower(), fondo)
        fontcolor = colores.get(fuente.strip().lower(), fuente)

        resultado_txt = "ERR" if nodo.resultado is None else str(nodo.resultado)
        label = f"{nodo.operacion}\\n{resultado_txt}"
        lineas.append(
            f'  {node_id} [label="{label}", shape={forma}, style=filled, '
            f'fillcolor="{fillcolor}", fontcolor="{fontcolor}"];'
        )

        for hijo in (nodo.valor1, nodo.valor2):
            if hijo is None:
                continue
            if isinstance(hijo, NodoOperacion):
                hijo_id = f"n{contador[0]}"
                self._agregar_nodos_dot(hijo, lineas, contador, estilo)
                lineas.append(f"  {node_id} -> {hijo_id};")
            else:
                hoja_id = f"n{contador[0]}"
                contador[0] += 1
                lineas.append(
                    f'  {hoja_id} [label="{hijo}", shape={forma}, style=filled, '
                    f'fillcolor="{fillcolor}", fontcolor="{fontcolor}"];'
                )
                lineas.append(f"  {node_id} -> {hoja_id};")

    def generar_arboles(self, operaciones: list[NodoOperacion], presentacion: dict | None = None) -> list[str]:
        estilo = presentacion or {}
        rutas_generadas = []
        dot_exe = shutil.which("dot")

        for idx, op in enumerate(operaciones, start=1):
            if op.estado != "EXITOSO":
                continue

            lineas = ["digraph ArbolOperacion {", "  rankdir=TB;"]
            contador = [0]
            self._agregar_nodos_dot(op, lineas, contador, estilo)
            lineas.append("}")

            dot_path = os.path.join(self.carpeta_salida, f"arbol_{idx}_{op.operacion}.dot")
            with open(dot_path, "w", encoding="utf-8") as archivo:
                archivo.write("\n".join(lineas))

            if dot_exe:
                png_path = os.path.join(self.carpeta_salida, f"arbol_{idx}_{op.operacion}.png")
                subprocess.run([dot_exe, "-Tpng", dot_path, "-o", png_path], check=False)
                rutas_generadas.append(png_path)
            else:
                rutas_generadas.append(dot_path)

        return rutas_generadas


if __name__ == "__main__":
    from evaluador import EvaluadorLSON
    from parser_lson import NodoOperacion

    # Prueba rápida guardando en ../reportes
    carpeta_rep = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "reportes"))
    pot = NodoOperacion("POTENCIA", 10, 3, 7, 15)
    resta = NodoOperacion("RESTA", 4.5, pot, 6, 9)
    ops, errs = EvaluadorLSON([resta]).evaluar_todas()

    gen = GeneradorReportes("202402501", carpeta_rep)
    json_path = gen.guardar_errores_json(errs)
    html_path = gen.guardar_tablas_html([], errs, ops, "Prueba LSON")
    arboles = gen.generar_arboles(ops, {"Color-Fondo-Nodo": "Amarillo", "Color-Fuente-Nodo": "Rojo", "Forma-Nodo": "Circulo"})
    print("JSON:", json_path)
    print("HTML:", html_path)
    print("Árboles:", arboles)
