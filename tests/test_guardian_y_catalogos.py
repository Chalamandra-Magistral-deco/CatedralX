import inspect
import math

import pytest

from AEX.DECISION.operador import catalogo_decision_cuantitativa
from DSX.DEFENSE.guardian_ram import NodoInfraestructura, calcular_reequilibrio
from OPTIMIZE.ganancias import catalogo_homeostatico_mcx

@pytest.mark.parametrize("ram,cpu", [
    (90, 90),
    (0.9, 90),
    (math.nan, 0.1),
    (0.1, math.inf),
    (True, 0.1),
    (-0.1, 0.1),
    (0.1, 1.1),
])
def test_nodo_rechaza_porcentajes_y_valores_invalidos(ram, cpu):
    with pytest.raises(ValueError):
        NodoInfraestructura("a", ram, cpu)

def test_reequilibrio_un_solo_nodo_saturado_recomienda_throttling():
    resultado = calcular_reequilibrio([NodoInfraestructura("local", 0.9, 0.9)])
    assert resultado["accion"] == "THROTTLING"

def test_reequilibrio_dos_nodos_solo_recomienda_migrar():
    resultado = calcular_reequilibrio([
        NodoInfraestructura("a", 0.9, 0.9),
        NodoInfraestructura("b", 0.1, 0.1),
    ])
    assert resultado["accion"] == "MIGRAR"
    assert resultado["nodo_destino"] == "b"

def test_catalogos_no_evaluan_solo_exponen_funciones():
    catalogo_mcx = catalogo_homeostatico_mcx()
    assert callable(catalogo_mcx["entropia"])
    assert callable(catalogo_mcx["tasa_entropia"])

    catalogo_aex = catalogo_decision_cuantitativa()
    assert callable(catalogo_aex["implied_volatility"])
    assert list(inspect.signature(catalogo_decision_cuantitativa).parameters) == []
