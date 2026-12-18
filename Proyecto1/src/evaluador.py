import math
from afd_lexer import ErrorReporte
from parser_lson import NodoOperacion


class EvaluadorLSON:
    # Evalúa el árbol de operaciones de abajo hacia arriba y acumula errores matemáticos
    def __init__(self, operaciones: list[NodoOperacion]):
        self.operaciones = operaciones
        self.errores: list[ErrorReporte] = []

    def _registrar_error(self, descripcion: str, nodo: NodoOperacion):
        self.errores.append(
            ErrorReporte("MATEMATICO", nodo.operacion, descripcion, nodo.fila, nodo.columna)
        )

    def _es_tangente_indefinida(self, grados: float) -> bool:
        # Tangente indefinida en 90 + 180*k grados (con tolerancia para flotantes)
        residuo = (grados - 90.0) % 180.0
        return abs(residuo) < 1e-9 or abs(residuo - 180.0) < 1e-9

    def _resolver_operando(self, valor, nodo_padre: NodoOperacion):
        if isinstance(valor, NodoOperacion):
            return self.evaluar_nodo(valor)
        return valor

    def evaluar_nodo(self, nodo: NodoOperacion):
        op = nodo.operacion
        v1 = self._resolver_operando(nodo.valor1, nodo)
        v2 = self._resolver_operando(nodo.valor2, nodo)

        if v1 is None:
            nodo.estado = "ERROR"
            return None

        try:
            if op == "SUMA":
                if v2 is None:
                    raise ValueError("Falta Valor2 para SUMA")
                res = v1 + v2
            elif op == "RESTA":
                if v2 is None:
                    raise ValueError("Falta Valor2 para RESTA")
                res = v1 - v2
            elif op == "MULTIPLICACION":
                if v2 is None:
                    raise ValueError("Falta Valor2 para MULTIPLICACION")
                res = v1 * v2
            elif op == "DIVISION":
                if v2 is None:
                    raise ValueError("Falta Valor2 para DIVISION")
                if v2 == 0:
                    self._registrar_error("División entre cero no permitida", nodo)
                    nodo.estado = "ERROR"
                    return None
                res = v1 / v2
            elif op == "POTENCIA":
                if v2 is None:
                    raise ValueError("Falta Valor2 para POTENCIA")
                res = v1 ** v2
            elif op == "MOD":
                if v2 is None:
                    raise ValueError("Falta Valor2 para MOD")
                if v2 == 0:
                    self._registrar_error("Módulo entre cero no permitido", nodo)
                    nodo.estado = "ERROR"
                    return None
                res = v1 % v2
            elif op == "RAIZ":
                if v2 is None or isinstance(v2, bool) or v2 <= 0 or int(v2) != v2:
                    self._registrar_error("RAIZ requiere que Valor2 sea un entero positivo", nodo)
                    nodo.estado = "ERROR"
                    return None
                indice = int(v2)
                if v1 < 0 and indice % 2 == 0:
                    self._registrar_error("Raíz de índice par sobre número negativo no es real", nodo)
                    nodo.estado = "ERROR"
                    return None
                if v1 < 0:
                    res = -((-v1) ** (1.0 / indice))
                else:
                    res = v1 ** (1.0 / indice)
            elif op == "INVERSO":
                if v1 == 0:
                    self._registrar_error("INVERSO de cero no está definido", nodo)
                    nodo.estado = "ERROR"
                    return None
                res = 1.0 / v1
            elif op == "SENO":
                res = math.sin(math.radians(v1))
            elif op == "COSENO":
                res = math.cos(math.radians(v1))
            elif op == "TANGENTE":
                if self._es_tangente_indefinida(v1):
                    self._registrar_error("TANGENTE indefinida en 90 + 180k grados", nodo)
                    nodo.estado = "ERROR"
                    return None
                res = math.tan(math.radians(v1))
            else:
                self._registrar_error(f"Operación no soportada: {op}", nodo)
                nodo.estado = "ERROR"
                return None

            # Limpieza mínima para evitar -0.0 o ruido decimal extremo
            if isinstance(res, float) and abs(res) < 1e-12:
                res = 0.0

            nodo.resultado = res
            nodo.estado = "EXITOSO"
            return res

        except Exception as exc:
            self._registrar_error(f"Error al evaluar {op}: {exc}", nodo)
            nodo.estado = "ERROR"
            return None

    def evaluar_todas(self):
        self.errores = []
        for nodo in self.operaciones:
            self.evaluar_nodo(nodo)
        return self.operaciones, self.errores


if __name__ == "__main__":
    # Prueba rápida con anidamiento (RESTA con POTENCIA anidada) y división entre cero
    pot = NodoOperacion("POTENCIA", 10, 3, 7, 15)
    resta = NodoOperacion("RESTA", 4.5, pot, 6, 9)
    div_cero = NodoOperacion("DIVISION", 5, 0, 12, 9)

    evaluador = EvaluadorLSON([resta, div_cero])
    ops, errs = evaluador.evaluar_todas()
    for op in ops:
        print(op.operacion, "->", op.resultado, f"[{op.estado}]")
    print("Errores matemáticos:", errs)
