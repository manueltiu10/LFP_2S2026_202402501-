from typing import List, Optional, Tuple
from src.modelos import (
    Agente,
    ErrorReporte,
    ModeloAgentes,
    Organizacion,
    RelacionComunica,
    RelacionSupervisa,
    Tarea,
    Token,
)


class ParserGLC:
    # Analizador sintáctico manual basado en GLC con recuperación por pánico

    def __init__(self, tokens: List[Token]) -> None:
        # Inicializa la lista de tokens y el puntero actual
        self.tokens = tokens
        self.pos = 0
        self.errores: List[ErrorReporte] = []

    def actual(self) -> Token:
        # Devuelve el token actual sin consumirlo
        if self.pos < len(self.tokens):
            return self.tokens[self.pos]
        return self.tokens[-1]

    def avanzar(self) -> Token:
        # Consume y devuelve el token actual
        tok = self.actual()
        if self.pos < len(self.tokens) - 1:
            self.pos += 1
        return tok

    def esperar(self, tipo: str, msg: str) -> Optional[Token]:
        # Si coincide el tipo esperado avanza; si no, registra error sintáctico
        tok = self.actual()
        if tok.tipo == tipo:
            return self.avanzar()
        self.errores.append(
            ErrorReporte("SINTACTICO", tok.lexema, msg, tok.fila, tok.columna)
        )
        return None

    def sincronizar_declaracion(self) -> None:
        # Avanza hasta el inicio de la siguiente declaración o EOF para recuperarse
        palabras_inicio = {
            "KW_ORGANIZACION",
            "KW_AGENTE",
            "KW_SUPERVISA",
            "KW_COMUNICA",
            "KW_TAREA",
            "EOF",
        }
        while self.actual().tipo not in palabras_inicio:
            self.avanzar()

    def parsear(self) -> Tuple[ModeloAgentes, List[ErrorReporte]]:
        # Regla inicial: valida el orden obligatorio de secciones del .agent
        modelo = ModeloAgentes()
        fase = 0  # 0: ORG, 1: AGENTE, 2: RELACION, 3: TAREA

        while self.actual().tipo != "EOF":
            tok = self.actual()
            tipo = tok.tipo

            # Si llega un token que no inicia declaración, reporta y sincroniza
            if tipo not in {
                "KW_ORGANIZACION",
                "KW_AGENTE",
                "KW_SUPERVISA",
                "KW_COMUNICA",
                "KW_TAREA",
            }:
                self.errores.append(
                    ErrorReporte(
                        "SINTACTICO",
                        tok.lexema,
                        f"Se esperaba inicio de declaración, se encontró '{tok.lexema}'.",
                        tok.fila,
                        tok.columna,
                    )
                )
                self.avanzar()
                self.sincronizar_declaracion()
                continue

            # Determina la fase mínima requerida según la palabra clave
            if tipo == "KW_ORGANIZACION":
                fase_req = 0
            elif tipo == "KW_AGENTE":
                fase_req = 1
            elif tipo in ("KW_SUPERVISA", "KW_COMUNICA"):
                fase_req = 2
            else:
                fase_req = 3

            # Si viene fuera de orden (ej. TAREA antes de AGENTE), registra error
            if fase_req < fase:
                self.errores.append(
                    ErrorReporte(
                        "SINTACTICO",
                        tok.lexema,
                        "Declaración fuera del orden obligatorio (ORGANIZACION -> AGENTE -> RELACIONES -> TAREA).",
                        tok.fila,
                        tok.columna,
                    )
                )
            else:
                fase = fase_req

            # Despacha a la regla correspondiente de la GLC
            if tipo == "KW_ORGANIZACION":
                org = self._parse_organizacion()
                if org:
                    modelo.organizaciones.append(org)
            elif tipo == "KW_AGENTE":
                ag = self._parse_agente()
                if ag:
                    modelo.agentes.append(ag)
            elif tipo == "KW_SUPERVISA":
                sup = self._parse_supervisa()
                if sup:
                    modelo.supervisiones.append(sup)
            elif tipo == "KW_COMUNICA":
                com = self._parse_comunica()
                if com:
                    modelo.comunicaciones.append(com)
            elif tipo == "KW_TAREA":
                tar = self._parse_tarea()
                if tar:
                    modelo.tareas.append(tar)

        return modelo, self.errores

    def _parse_bloque_vacio_opcional(self) -> None:
        # Soporta llaves vacías '{}' o '{} \n {}' como aparece en el ejemplo del enunciado
        while self.actual().tipo == "LLAVE_IZQ":
            self.avanzar()
            self.esperar("LLAVE_DER", "Se esperaba '}' para cerrar el bloque.")

    def _parse_campo_cadena(self, kw_tipo: str, nombre_campo: str) -> Optional[str]:
        # Regla: campo : "cadena" ;
        if not self.esperar(kw_tipo, f"Se esperaba el campo '{nombre_campo}'."):
            self.sincronizar_declaracion()
            return None
        if not self.esperar("DOS_PUNTOS", f"Se esperaba ':' después de '{nombre_campo}'."):
            self.sincronizar_declaracion()
            return None
        tok_cad = self.esperar("CADENA", f"Se esperaba una cadena para '{nombre_campo}'.")
        self.esperar("PUNTO_COMA", f"Se esperaba ';' al final de '{nombre_campo}'.")
        return tok_cad.lexema if tok_cad else None

    def _parse_campo_id(self, kw_tipo: str, nombre_campo: str) -> Optional[str]:
        # Regla: campo : identificador ;
        if not self.esperar(kw_tipo, f"Se esperaba el campo '{nombre_campo}'."):
            self.sincronizar_declaracion()
            return None
        if not self.esperar("DOS_PUNTOS", f"Se esperaba ':' después de '{nombre_campo}'."):
            self.sincronizar_declaracion()
            return None
        tok_id = self.esperar("ID", f"Se esperaba un identificador para '{nombre_campo}'.")
        self.esperar("PUNTO_COMA", f"Se esperaba ';' al final de '{nombre_campo}'.")
        return tok_id.lexema if tok_id else None

    def _parse_organizacion(self) -> Optional[Organizacion]:
        # Regla: ORGANIZACION id { ... } nombre: "texto";
        kw = self.avanzar()
        tok_id = self.esperar("ID", "Se esperaba identificador de ORGANIZACION.")
        self._parse_bloque_vacio_opcional()
        nombre = self._parse_campo_cadena("KW_NOMBRE", "nombre")
        if not tok_id or nombre is None:
            self.sincronizar_declaracion()
            return None
        return Organizacion(tok_id.lexema, nombre, kw.fila, kw.columna)

    def _parse_agente(self) -> Optional[Agente]:
        # Regla: AGENTE id { ... } nombre; rol; objetivo; organizacion;
        kw = self.avanzar()
        tok_id = self.esperar("ID", "Se esperaba identificador de AGENTE.")
        self._parse_bloque_vacio_opcional()
        nombre = self._parse_campo_cadena("KW_NOMBRE", "nombre")
        rol = self._parse_campo_cadena("KW_ROL", "rol")
        objetivo = self._parse_campo_cadena("KW_OBJETIVO", "objetivo")
        org = self._parse_campo_id("KW_ORGANIZACION_REF", "organizacion")
        if not tok_id or None in (nombre, rol, objetivo, org):
            self.sincronizar_declaracion()
            return None
        return Agente(tok_id.lexema, nombre, rol, objetivo, org, kw.fila, kw.columna)

    def _parse_supervisa(self) -> Optional[RelacionSupervisa]:
        # Regla: SUPERVISA id -> id ;
        kw = self.avanzar()
        sup = self.esperar("ID", "Se esperaba identificador de supervisor.")
        self.esperar("FLECHA", "Se esperaba '->' en SUPERVISA.")
        ag = self.esperar("ID", "Se esperaba identificador de agente supervisado.")
        self.esperar("PUNTO_COMA", "Se esperaba ';' al final de SUPERVISA.")
        if not sup or not ag:
            self.sincronizar_declaracion()
            return None
        return RelacionSupervisa(sup.lexema, ag.lexema, kw.fila, kw.columna)

    def _parse_comunica(self) -> Optional[RelacionComunica]:
        # Regla: COMUNICA id -> id ;
        kw = self.avanzar()
        emisor = self.esperar("ID", "Se esperaba identificador de emisor.")
        self.esperar("FLECHA", "Se esperaba '->' en COMUNICA.")
        receptor = self.esperar("ID", "Se esperaba identificador de receptor.")
        self.esperar("PUNTO_COMA", "Se esperaba ';' al final de COMUNICA.")
        if not emisor or not receptor:
            self.sincronizar_declaracion()
            return None
        return RelacionComunica(emisor.lexema, receptor.lexema, kw.fila, kw.columna)

    def _parse_tarea(self) -> Optional[Tarea]:
        # Regla: TAREA id { ... } descripcion; asignada_a;
        kw = self.avanzar()
        tok_id = self.esperar("ID", "Se esperaba identificador de TAREA.")
        self._parse_bloque_vacio_opcional()
        desc = self._parse_campo_cadena("KW_DESCRIPCION", "descripcion")
        agente = self._parse_campo_id("KW_ASIGNADA_A", "asignada_a")
        if not tok_id or desc is None or agente is None:
            self.sincronizar_declaracion()
            return None
        return Tarea(tok_id.lexema, desc, agente, kw.fila, kw.columna)
