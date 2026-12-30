"""Conciencia Fractal: Estimador del exponente de Hurst.
Fórmula: E[R(n)/S(n)] ~ C * n^H
Determina si el mercado está en Caos (H~0.5), Tendencia (H>0.5) o Reversión (H<0.5).
"""
from typing import Union
import numpy as np

SerieNumerica = Union[list[float], np.ndarray]

def calcular_hurst(serie: SerieNumerica) -> float:
    """Calcula H sobre los retornos logarítmicos usando R/S multiescala."""
    try:
        precios = np.asarray(serie, dtype=np.float64)
    except (TypeError, ValueError):
        return 0.5

    if precios.ndim != 1 or precios.size < 20 or not np.all(np.isfinite(precios)):
        return 0.5
    if np.any(precios <= 0.0):
        return 0.5

    retornos = np.diff(np.log(precios))
    if retornos.size < 10:
        return 0.5

    # Fórmula de la imagen: E[R(n)/S(n)] ~ C * n^H
    # Iteramos sobre diferentes tamaños de ventana (n)
    ns = []
    rs_values = []
    
    # Tamaños de ventana (desde 8 hasta la mitad de los datos)
    max_window = retornos.size // 2
    window_sizes = [int(2**i) for i in range(3, int(np.log2(max_window)) + 1)]
    if len(window_sizes) < 2 and max_window >= 8:
        # Serie corta válida (20-32 precios): dos escalas mínimas para
        # estimar H sin colapsar a 0.5. Con 33+ se conservan 8, 16, ...
        window_sizes = [4, 8]
    
    for n in window_sizes:
        num_chunks = retornos.size // n
        if num_chunks < 1:
            continue
            
        chunk_rs = []
        for i in range(num_chunks):
            chunk = retornos[i*n : (i+1)*n]
            mean_chunk = np.mean(chunk)
            std_chunk = np.std(chunk)
            
            if std_chunk < 1e-10:
                continue
                
            # Rango acumulado
            deviations = chunk - mean_chunk
            cum_dev = np.cumsum(deviations)
            R = np.max(cum_dev) - np.min(cum_dev)
            
            # R/S
            if R > 0:
                chunk_rs.append(R / std_chunk)
                
        if chunk_rs:
            ns.append(n)
            rs_values.append(np.mean(chunk_rs))

    if len(ns) < 2:
        return 0.5

    # Regresión lineal en escala logarítmica para obtener H
    log_ns = np.log(ns)
    log_rs = np.log(rs_values)
    
    # Pendiente de la recta = H
    hurst = np.polyfit(log_ns, log_rs, 1)[0]
    return float(np.clip(hurst, 0.0, 1.0))


def hurst_exponent(precios: SerieNumerica, max_lag: int = 10) -> float:
    del max_lag
    return calcular_hurst(precios)


class HurstAnalyzer:
    def __init__(self, ventana: int = 168) -> None:
        self.ventana = max(20, int(ventana))

    def calcular(self, serie: SerieNumerica) -> float:
        try:
            precios = np.asarray(serie, dtype=np.float64)
        except (TypeError, ValueError):
            return 0.5
        if precios.ndim != 1 or precios.size == 0:
            return 0.5
        return calcular_hurst(precios[-self.ventana :])

    def compute(self, serie: SerieNumerica) -> float:
        return self.calcular(serie)

    def tendencia_hurst(self, serie: SerieNumerica, window_meta: int = 5) -> str:
        if window_meta < 2:
            return "indeterminado"
        try:
            precios = np.asarray(serie, dtype=np.float64)
        except (TypeError, ValueError):
            return "indeterminado"
        required = self.ventana * window_meta
        if precios.ndim != 1 or precios.size < required:
            return "indeterminado"
        valores = [
            calcular_hurst(precios[index - self.ventana : index])
            for index in range(self.ventana, precios.size + 1, self.ventana)
        ]
        if len(valores) < 2:
            return "indeterminado"
        diferencia = valores[-1] - valores[0]
        if diferencia > 0.08:
            return "fortaleciendo_tendencia"
        if diferencia < -0.08:
            return "debilitando_tendencia"
        return "estable"

    def __repr__(self) -> str:
        return f"HurstAnalyzer(ventana={self.ventana})"

if __name__ == "__main__":
    import sys
    precios = [float(value) for value in sys.argv[1:]]
    if not precios:
        np.random.seed(42)
        precios = (65000.0 + np.cumsum(np.random.randn(200) * 50)).tolist()
    print(f"Hurst: {HurstAnalyzer(ventana=120).calcular(precios):.4f}")
