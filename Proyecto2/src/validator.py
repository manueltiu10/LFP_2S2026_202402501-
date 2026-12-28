from typing import Dict, List, Set
from src.modelos import ErrorReporte, ModeloAgentes


class ValidadorConsistencia:
    # Comprueba unicidad, referencias, supervisión, ciclos, comunicación y tareas

    def validar(self, modelo: ModeloAgentes) -> List[ErrorReporte]:
        # Ejecuta todas las reglas semánticas y devuelve la lista de errores
        errores: List[ErrorReporte] = []

        # 1. Unicidad de ORGANIZACION
        orgs_vistas: Set[str] = set()
        for org in modelo.organizaciones:
            if org.id in orgs_vistas:
                errores.append(
                    ErrorReporte(
                        "SEMANTICO",
                        org.id,
                        f"Organización duplicada '{org.id}'.",
                        org.fila,
                        org.columna,
                    )
                )
            else:
                orgs_vistas.add(org.id)

        # 2. Unicidad de AGENTE y referencia a organización existente
        agentes_vistos: Set[str] = set()
        for ag in modelo.agentes:
            if ag.id in agentes_vistos:
                errores.append(
                    ErrorReporte(
                        "SEMANTICO",
                        ag.id,
                        f"Agente duplicado '{ag.id}'.",
                        ag.fila,
                        ag.columna,
                    )
                )
            else:
                agentes_vistos.add(ag.id)

            if ag.organizacion not in orgs_vistas:
                errores.append(
                    ErrorReporte(
                        "SEMANTICO",
                        ag.organizacion,
                        f"La organización '{ag.organizacion}' referenciada por '{ag.id}' no existe.",
                        ag.fila,
                        ag.columna,
                    )
                )

        # 3. Validaciones de SUPERVISA
        supervisores_por_agente: Dict[str, int] = {}
        grafo_sup: Dict[str, List[str]] = {a: [] for a in agentes_vistos}

        for sup in modelo.supervisiones:
            # Si un agente se supervisa a sí mismo, reporta error
            if sup.supervisor == sup.agente:
                errores.append(
                    ErrorReporte(
                        "SEMANTICO",
                        sup.supervisor,
                        f"El agente '{sup.supervisor}' no puede supervisarse a sí mismo.",
                        sup.fila,
                        sup.columna,
                    )
                )

            # Verifica que ambos agentes existan
            if sup.supervisor not in agentes_vistos:
                errores.append(
                    ErrorReporte(
                        "SEMANTICO",
                        sup.supervisor,
                        f"Supervisor inexistente '{sup.supervisor}'.",
                        sup.fila,
                        sup.columna,
                    )
                )
            if sup.agente not in agentes_vistos:
                errores.append(
                    ErrorReporte(
                        "SEMANTICO",
                        sup.agente,
                        f"Agente supervisado inexistente '{sup.agente}'.",
                        sup.fila,
                        sup.columna,
                    )
                )

            # Cuenta supervisores directos por agente (máximo 1 permitido)
            conteo = supervisores_por_agente.get(sup.agente, 0) + 1
            supervisores_por_agente[sup.agente] = conteo
            if conteo > 1:
                errores.append(
                    ErrorReporte(
                        "SEMANTICO",
                        sup.agente,
                        f"El agente '{sup.agente}' tiene más de un supervisor directo.",
                        sup.fila,
                        sup.columna,
                    )
                )

            if sup.supervisor in grafo_sup:
                grafo_sup[sup.supervisor].append(sup.agente)

        # Detecta ciclos en la jerarquía de supervisión usando DFS con 3 estados
        estado: Dict[str, int] = {}  # 0/no visto: no visitado, 1: en pila, 2: listo

        def dfs_ciclo(nodo: str, ruta: List[str]) -> None:
            # Busca ciclos dirigidos en SUPERVISA
            estado[nodo] = 1
            ruta.append(nodo)
            for vecino in grafo_sup.get(nodo, []):
                est = estado.get(vecino, 0)
                if est == 1:
                    ciclo_str = " -> ".join(ruta[ruta.index(vecino) :] + [vecino])
                    errores.append(
                        ErrorReporte(
                            "SEMANTICO",
                            vecino,
                            f"Ciclo detectado en SUPERVISA: {ciclo_str}.",
                            1,
                            1,
                        )
                    )
                elif est == 0:
                    dfs_ciclo(vecino, ruta)
            ruta.pop()
            estado[nodo] = 2

        for nodo in list(grafo_sup.keys()):
            if estado.get(nodo, 0) == 0:
                dfs_ciclo(nodo, [])

        # 4. Validaciones de COMUNICA
        for com in modelo.comunicaciones:
            if com.emisor == com.receptor:
                errores.append(
                    ErrorReporte(
                        "SEMANTICO",
                        com.emisor,
                        f"El agente '{com.emisor}' no puede comunicarse consigo mismo.",
                        com.fila,
                        com.columna,
                    )
                )
            if com.emisor not in agentes_vistos:
                errores.append(
                    ErrorReporte(
                        "SEMANTICO",
                        com.emisor,
                        f"Emisor inexistente '{com.emisor}'.",
                        com.fila,
                        com.columna,
                    )
                )
            if com.receptor not in agentes_vistos:
                errores.append(
                    ErrorReporte(
                        "SEMANTICO",
                        com.receptor,
                        f"Receptor inexistente '{com.receptor}'.",
                        com.fila,
                        com.columna,
                    )
                )

        # 5. Validaciones de TAREA (unicidad y agente existente)
        tareas_vistas: Set[str] = set()
        for tar in modelo.tareas:
            if tar.id in tareas_vistas:
                errores.append(
                    ErrorReporte(
                        "SEMANTICO",
                        tar.id,
                        f"Tarea duplicada '{tar.id}'.",
                        tar.fila,
                        tar.columna,
                    )
                )
            else:
                tareas_vistas.add(tar.id)

            if tar.asignada_a not in agentes_vistos:
                errores.append(
                    ErrorReporte(
                        "SEMANTICO",
                        tar.asignada_a,
                        f"El agente '{tar.asignada_a}' asignado a la tarea '{tar.id}' no existe.",
                        tar.fila,
                        tar.columna,
                    )
                )

        return errores
