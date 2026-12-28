from dataclasses import dataclass, field
from typing import Dict, List


@dataclass
class Token:
    # Representa un token reconocido por el AFD con su posición
    tipo: str
    lexema: str
    fila: int
    columna: int


@dataclass
class ErrorReporte:
    # Guarda errores léxicos, sintácticos o semánticos para mostrar y exportar
    categoria: str
    lexema: str
    descripcion: str
    fila: int
    columna: int

    def to_dict(self) -> dict:
        # Método para convertir el error a diccionario compatible con JSON
        return {
            "categoria": self.categoria,
            "lexema": self.lexema,
            "descripcion": self.descripcion,
            "fila": self.fila,
            "columna": self.columna,
        }


@dataclass
class Organizacion:
    # Entidad ORGANIZACION del lenguaje .agent
    id: str
    nombre: str
    fila: int
    columna: int


@dataclass
class Agente:
    # Entidad AGENTE con sus campos obligatorios
    id: str
    nombre: str
    rol: str
    objetivo: str
    organizacion: str
    fila: int
    columna: int


@dataclass
class RelacionSupervisa:
    # Relación dirigida de supervisión entre dos agentes
    supervisor: str
    agente: str
    fila: int
    columna: int


@dataclass
class RelacionComunica:
    # Relación dirigida de comunicación entre dos agentes
    emisor: str
    receptor: str
    fila: int
    columna: int


@dataclass
class Tarea:
    # Entidad TAREA asignada a un agente
    id: str
    descripcion: str
    asignada_a: str
    fila: int
    columna: int


@dataclass
class ModeloAgentes:
    # Agrupa todas las listas parseadas de un archivo .agent
    organizaciones: List[Organizacion] = field(default_factory=list)
    agentes: List[Agente] = field(default_factory=list)
    supervisiones: List[RelacionSupervisa] = field(default_factory=list)
    comunicaciones: List[RelacionComunica] = field(default_factory=list)
    tareas: List[Tarea] = field(default_factory=list)

    def mapa_organizaciones(self) -> Dict[str, Organizacion]:
        # Método para buscar organizaciones por id en O(1)
        return {o.id: o for o in self.organizaciones}

    def mapa_agentes(self) -> Dict[str, Agente]:
        # Método para buscar agentes por id en O(1)
        return {a.id: a for a in self.agentes}
