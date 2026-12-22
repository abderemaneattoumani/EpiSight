"""Vagues de Covid : sommets de la moyenne sur 7 jours (au moins 15 000 cas de relief, 60 jours d'écart)."""
from scipy.signal import find_peaks

NOMS = ["Automne 2020", "Printemps 2021", "Delta", "Omicron", "BA.2", "BA.5", "Automne 2022", "Décembre 2022"]


def sommets(tests):
    i, _ = find_peaks(tests.cas_mm7.fillna(0), prominence=15000, distance=60)
    v = tests.iloc[i][["jour", "cas_mm7"]].reset_index(drop=True)
    v["nom"] = NOMS if len(v) == len(NOMS) else [f"Vague {k + 1}" for k in range(len(v))]
    return v
