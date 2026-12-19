from __future__ import annotations

import math

from afd_lexer import ErrorReporte
from parser_lson import NodoOperacion


class ErrorMatematico(Exception):
    """Error de dominio (división entre cero, raíz par de negativo, etc.)."""


class EvaluadorLSON:
    # Evalúa el árbol de operaciones de abajo hacia arriba y acumula errores matemáticos
    MAX_ENTERO = 10 ** 15

    def __init__(self, operaciones: list[NodoOperacion]):
        self.operaciones = operaciones
        self.errores: list[ErrorReporte] = []

    def _error(self, nodo: NodoOperacion, descripcion: str):
        self.errores.append(
            ErrorReporte("MATEMATICO", nodo.operacion, descripcion, nodo.fila, nodo.columna)
        )
        nodo.estado = "ERROR"
        nodo.resultado = None
        return None

    @staticmethod
    def _es_tangente_indefinida(grados: float) -> bool:
        # Tangente indefinida en 90 + 180*k grados (con tolerancia para flotantes)
        residuo = (grados - 90.0) % 180.0
        return residuo < 1e-9 or abs(residuo - 180.0) < 1e-9

    # ------------------------------------------------------------------ cálculo
    def _potencia(self, base, exp):
        if base == 0 and exp < 0:
            raise ErrorMatematico("Cero elevado a un exponente negativo implica dividir entre cero")
        if base < 0 and exp != int(exp):
            raise ErrorMatematico("Base negativa con exponente no entero: el resultado no es un número real")
        try:
            if isinstance(base, int) and isinstance(exp, int) and 0 <= exp <= 1000:
                return base ** exp
            return math.pow(base, exp)
        except OverflowError:
            raise ErrorMatematico("El resultado es demasiado grande para representarse")

    def _raiz(self, radicando, indice_valor):
        if indice_valor <= 0 or indice_valor != int(indice_valor):
            raise ErrorMatematico("RAIZ requiere que Valor2 sea un entero positivo")
        indice = int(indice_valor)
        if radicando < 0 and indice % 2 == 0:
            raise ErrorMatematico("Raíz de índice par de un número negativo: el resultado no es real")
        if radicando < 0:
            return -((-radicando) ** (1.0 / indice))
        return radicando ** (1.0 / indice)

    def _calcular(self, op: str, v1, v2):
        if op == "SUMA":
            return v1 + v2
        if op == "RESTA":
            return v1 - v2
        if op == "MULTIPLICACION":
            return v1 * v2
        if op == "DIVISION":
            if v2 == 0:
                raise ErrorMatematico("División entre cero no permitida")
            return v1 / v2
        if op == "POTENCIA":
            return self._potencia(v1, v2)
        if op == "MOD":
            if v2 == 0:
                raise ErrorMatematico("Módulo entre cero no permitido")
            return v1 % v2
        if op == "RAIZ":
            return self._raiz(v1, v2)
        if op == "INVERSO":
            if v1 == 0:
                raise ErrorMatematico("INVERSO de cero no está definido")
            return 1.0 / v1
        if op == "SENO":
            return math.sin(math.radians(v1))
        if op == "COSENO":
            return math.cos(math.radians(v1))
        if op == "TANGENTE":
            if self._es_tangente_indefinida(v1):
                raise ErrorMatematico("TANGENTE indefinida en ángulos de 90 + 180k grados")
            return math.tan(math.radians(v1))
        raise ErrorMatematico(f"Operación no soportada: {op}")

    def _normalizar(self, res):
        # Quita ruido decimal (0.30000000000000004, 3.9999999999999996) y valores no reales
        if isinstance(res, complex):
            raise ErrorMatematico("El resultado no es un número real")
        if isinstance(res, float):
            if math.isnan(res) or math.isinf(res):
                raise ErrorMatematico("El resultado no es un número finito")
            res = round(res, 10) + 0.0
            if res == int(res) and abs(res) < 1e15:
                res = int(res)
        elif isinstance(res, int) and abs(res) > self.MAX_ENTERO:
            res = float(res)
        return res

    # ------------------------------------------------------------------ evaluación
    def evaluar_nodo(self, nodo: NodoOperacion):
        # 1. Primero se resuelven las operaciones internas
        operandos = []
        hijo_fallo = False
        for valor in (nodo.valor1, nodo.valor2):
            if isinstance(valor, NodoOperacion):
                resultado_hijo = self.evaluar_nodo(valor)
                if resultado_hijo is None:
                    hijo_fallo = True
                operandos.append(resultado_hijo)
            else:
                operandos.append(valor)

        # 2. Si la estructura era inválida o un hijo falló, ese error ya se reportó:
        #    no se agrega un error en cascada
        if not nodo.valido or hijo_fallo:
            nodo.estado = "ERROR"
            nodo.resultado = None
            return None

        v1, v2 = operandos

        # 3. Luego la operación que las contiene
        try:
            res = self._normalizar(self._calcular(nodo.operacion, v1, v2))
        except ErrorMatematico as exc:
            return self._error(nodo, str(exc))
        except OverflowError:
            return self._error(nodo, "El resultado es demasiado grande para representarse")
        except (ValueError, ZeroDivisionError) as exc:
            return self._error(nodo, f"Error al evaluar {nodo.operacion}: {exc}")

        nodo.resultado = res
        nodo.estado = "EXITOSO"
        return res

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