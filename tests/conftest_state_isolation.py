import os
import sys
import pytest

@pytest.fixture(autouse=True, scope="function")
def _force_isolated_state_and_reset_singletons(tmp_path, monkeypatch):
    """
    1. Fuerza una ruta de estado aislada para evitar lecturas de hormonas.json globales.
    2. Limpia el estado de cualquier instancia de VirtualVanadiumBattery en memoria para 
       evitar colisiones de 'transaction_id duplicado' entre tests.
    """
    # 1. Aislamiento de ruta de estado
    fake_state = tmp_path / "test_hormonas.json"
    monkeypatch.setenv("CATEDRALX_STATE_PATH", str(fake_state))
    
    # 2. Reinicio de singletons de batería virtual en todos los módulos cargados
    for module in list(sys.modules.values()):
        if module and hasattr(module, '__name__') and 'virtual_vanadium_battery' in module.__name__:
            for attr_name in dir(module):
                attr = getattr(module, attr_name)
                if hasattr(attr, '_transaction_ids') and isinstance(attr._transaction_ids, set):
                    attr._transaction_ids.clear()
                if hasattr(attr, '_ledger') and isinstance(attr._ledger, list):
                    attr._ledger.clear()
    yield
