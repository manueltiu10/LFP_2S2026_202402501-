from html import escape
import json
from pathlib import Path
from typing import Dict, List
from src.modelos import ErrorReporte, ModeloAgentes


class GeneradorReportes:
    # Genera los reportes HTML/DOT del modelo válido o el JSON de errores

    def __init__(self, carpeta_salida: str = "output", carnet: str = "CARNET") -> None:
        # Guarda la carpeta destino y el carnet para nombrar el archivo de errores
        self.carpeta = Path(carpeta_salida)
        self.carnet = carnet

    def exportar_errores_json(self, errores: List[ErrorReporte]) -> Path:
        # Crea la carpeta de salida si todavía no existe
        self.carpeta.mkdir(parents=True, exist_ok=True)
        destino = self.carpeta / f"ERRORES_{self.carnet}.json"
        # Convierte cada ErrorReporte a dict para poder serializarlo a JSON
        payload = [err.to_dict() for err in errores]
        # Escribe el JSON con sangría para que sea legible
        destino.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
        return destino

    def calcular_resumen(self, modelo: ModeloAgentes) -> dict:
        # Cuenta cuántos agentes tiene cada organización (inicia en 0 para todas)
        agentes_por_org: Dict[str, int] = {o.id: 0 for o in modelo.organizaciones}
        # Suma 1 agente a su organización si esa organización existe en el modelo
        for ag in modelo.agentes:
            if ag.organizacion in agentes_por_org:
                agentes_por_org[ag.organizacion] += 1

        # Cuenta cuántas tareas tiene asignada cada agente (inicia en 0 para todos)
        tareas_por_agente: Dict[str, int] = {a.id: 0 for a in modelo.agentes}
        # Suma 1 tarea al agente responsable si está registrado
        for tar in modelo.tareas:
            if tar.asignada_a in tareas_por_agente:
                tareas_por_agente[tar.asignada_a] += 1

        # Lista de agentes que no tienen ninguna tarea asignada
        sin_tareas = [ag_id for ag_id, total in tareas_por_agente.items() if total == 0]

        return {
            "total_organizaciones": len(modelo.organizaciones),
            "agentes_por_org": agentes_por_org,
            "tareas_por_agente": tareas_por_agente,
            "agentes_sin_tareas": sin_tareas,
            "total_comunicaciones": len(modelo.comunicaciones),
        }

    def generar_dot(self, modelo: ModeloAgentes) -> str:
        # Construye el código Graphviz DOT agrupando agentes por organización
        lineas = [
            "digraph Agentes {",
            "  rankdir=TB;",
            '  node [shape=box, style="rounded,filled", fillcolor="#f4f6f9"];',
        ]

        # Agrupa los ids de agentes bajo cada organización para dibujar subgrafos
        for org in modelo.organizaciones:
            lineas.append(f'  subgraph cluster_{org.id} {{')
            lineas.append(f'    label="{escape(org.nombre)} ({org.id})";')
            # Agrega solo los agentes que pertenecen a esta organización
            for ag in modelo.agentes:
                if ag.organizacion == org.id:
                    etiqueta = f"{ag.id}\\n{escape(ag.nombre)}"
                    lineas.append(f'    {ag.id} [label="{etiqueta}"];')
            lineas.append("  }")

        # Flechas sólidas para SUPERVISA (supervisor -> agente)
        for sup in modelo.supervisiones:
            lineas.append(f'  {sup.supervisor} -> {sup.agente} [style=solid, color="#1f2937"];')

        # Flechas punteadas dirigidas para COMUNICA (sin etiqueta, según enunciado)
        for com in modelo.comunicaciones:
            lineas.append(
                f'  {com.emisor} -> {com.receptor} [style=dotted, arrowhead=vee, color="#2563eb"];'
            )

        lineas.append("}")
        return "\n".join(lineas)

    def generar_reportes_html(self, modelo: ModeloAgentes) -> Dict[str, Path]:
        # Asegura que exista output/ antes de escribir los archivos HTML y DOT
        self.carpeta.mkdir(parents=True, exist_ok=True)
        resumen = self.calcular_resumen(modelo)
        agentes_map = modelo.mapa_agentes()

        # 1. Reporte de Estructura y Relaciones (incluye leyenda y el DOT embebido)
        dot_texto = self.generar_dot(modelo)
        ruta_dot = self.carpeta / "diagrama_relaciones.dot"
        ruta_dot.write_text(dot_texto, encoding="utf-8")

        html_estructura = [
            "<!doctype html><html lang='es'><head><meta charset='utf-8'>",
            "<title>Estructura y Relaciones</title>",
            "<style>body{font-family:Arial,sans-serif;margin:24px;} pre{background:#f4f4f4;padding:12px;}</style>",
            "</head><body>",
            "<h1>Estructura y Relaciones</h1>",
            "<p><b>Leyenda:</b> Línea sólida = SUPERVISA | Línea punteada dirigida (sin etiqueta) = COMUNICA</p>",
            f"<h2>Código Graphviz (DOT)</h2><pre>{escape(dot_texto)}</pre>",
            "</body></html>",
        ]
        ruta_estructura = self.carpeta / "reporte_estructura.html"
        ruta_estructura.write_text("\n".join(html_estructura), encoding="utf-8")

        # 2. Reporte de Asignación de Tareas (tarea, descripción, agente y organización)
        filas_tareas = []
        for tar in modelo.tareas:
            # Busca el agente para obtener su organización; si no existe, marca N/A
            ag = agentes_map.get(tar.asignada_a)
            org_id = ag.organizacion if ag else "N/A"
            filas_tareas.append(
                f"<tr><td>{escape(tar.id)}</td><td>{escape(tar.descripcion)}</td>"
                f"<td>{escape(tar.asignada_a)}</td><td>{escape(org_id)}</td></tr>"
            )
        html_tareas = [
            "<!doctype html><html lang='es'><head><meta charset='utf-8'>",
            "<title>Asignación de Tareas</title>",
            "<style>body{font-family:Arial,sans-serif;margin:24px;} table{border-collapse:collapse;width:100%;} th,td{border:1px solid #ccc;padding:8px;}</style>",
            "</head><body><h1>Asignación de Tareas</h1>",
            "<table><thead><tr><th>Tarea</th><th>Descripción</th><th>Agente</th><th>Organización</th></tr></thead><tbody>",
            *filas_tareas,
            "</tbody></table></body></html>",
        ]
        ruta_tareas = self.carpeta / "reporte_tareas.html"
        ruta_tareas.write_text("\n".join(html_tareas), encoding="utf-8")

        # 3. Resumen General (conteos por organización, por agente, sin tareas y comunicaciones)
        filas_org = "".join(
            f"<li>{escape(o)}: {c}</li>" for o, c in resumen["agentes_por_org"].items()
        )
        filas_ag = "".join(
            f"<li>{escape(a)}: {c}</li>" for a, c in resumen["tareas_por_agente"].items()
        )
        sin_tar = ", ".join(resumen["agentes_sin_tareas"]) or "Ninguno"
        html_resumen = [
            "<!doctype html><html lang='es'><head><meta charset='utf-8'>",
            "<title>Resumen General</title>",
            "<style>body{font-family:Arial,sans-serif;margin:24px;}</style>",
            "</head><body><h1>Resumen General</h1>",
            f"<p>Total de organizaciones: <b>{resumen['total_organizaciones']}</b></p>",
            f"<h3>Agentes por organización</h3><ul>{filas_org}</ul>",
            f"<h3>Tareas por agente</h3><ul>{filas_ag}</ul>",
            f"<p>Agentes sin tareas: <b>{escape(sin_tar)}</b></p>",
            f"<p>Total de relaciones de comunicación: <b>{resumen['total_comunicaciones']}</b></p>",
            "</body></html>",
        ]
        ruta_resumen = self.carpeta / "resumen_general.html"
        ruta_resumen.write_text("\n".join(html_resumen), encoding="utf-8")

        return {
            "dot": ruta_dot,
            "estructura": ruta_estructura,
            "tareas": ruta_tareas,
            "resumen": ruta_resumen,
        }
