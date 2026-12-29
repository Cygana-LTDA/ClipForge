"""O nível de um trecho de gravação, em dB abaixo do máximo."""
import numpy as np

SILENT_PEAK_DB = -70.0          # a take whose loudest sample stays under this has no sound: a muted microphone or
                               # a picture-only file (16-bit silence with dither peaks near -90 dB)


def peak_db(x: np.ndarray) -> float:
    return float(20 * np.log10(np.abs(x).max() + 1e-9)) if len(x) else -180.0


def db(x: np.ndarray) -> float:
    return float(20 * np.log10(np.sqrt(np.mean(x ** 2)) + 1e-9)) if len(x) else -99.0


def envelope(a: np.ndarray, sr: int, step: float = 0.01) -> np.ndarray:
    n = int(sr * step)
    return np.array([db(a[i:i + n]) for i in range(0, len(a) - n, n)])
