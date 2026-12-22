"""
Données de Santé publique France, mises à jour chaque semaine (portail Odissé, réseau Oscour).
Si le portail ne répond pas, on utilise la dernière copie gardée dans data/live, en le disant.

    python src/donnees.py      # met à jour la copie de secours
"""
from io import StringIO
from pathlib import Path

import pandas as pd
import requests

ICI = Path(__file__).resolve().parent.parent / "data" / "live"
API = "https://odisse.santepubliquefrance.fr/api/explore/v2.1/catalog/datasets"

# clé : (nom affiché, avec article, début du nom du jeu de données, sigle dans les colonnes, tranche d'âge)
MALADIES = {
    "grippe": ("Grippe", "la grippe", "grippe", "grippe", "Tous âges"),
    "covid": ("Covid", "le Covid", "covid-19", "covid", "Tous âges"),
    "bronchio": ("Bronchiolite", "la bronchiolite", "bronchiolite", "bronchio", "0 an"),
    "ira": ("Toutes", "l'ensemble des infections respiratoires", "infections-respiratoires-aigues-ira", "ira", "Tous âges"),
}


def _telecharger(cle, zone):
    _, _, jeu, sigle, age = MALADIES[cle]
    colonnes = f"date_complet,taux_passages_{sigle}_sau" + (",dep,libgeo" if zone == "departement" else f",taux_hospit_{sigle}_sau")
    r = requests.get(f"{API}/{jeu}-passages-aux-urgences-et-actes-sos-medecins-{zone}/exports/csv",
                     params={"select": colonnes, "where": f'sursaud_cl_age_gene="{age}"', "delimiter": ","}, timeout=25)
    r.raise_for_status()
    d = pd.read_csv(StringIO(r.content.decode("utf-8-sig")), dtype={"dep": str}, parse_dates=["date_complet"])
    d = d.rename(columns={"date_complet": "semaine", f"taux_passages_{sigle}_sau": "taux", f"taux_hospit_{sigle}_sau": "hospit", "libgeo": "nom"})
    # Le portail donne des taux pour 100 000 passages : on les ramène en pourcentage.
    for c in ("taux", "hospit"):
        if c in d:
            d[c] = pd.to_numeric(d[c], errors="coerce") / 1000
    if len(d) < 200 or d.taux.isna().mean() > 0.2 or not d.taux.dropna().between(0, 100).all():
        raise ValueError(f"données inattendues pour {cle} ({zone})")
    return d.sort_values("semaine").reset_index(drop=True)


def charger(cle, zone):
    """Renvoie (données, en_direct)."""
    try:
        return _telecharger(cle, zone), True
    except (requests.RequestException, ValueError, KeyError):
        return pd.read_csv(ICI / f"{cle}-{zone}.csv.gz", dtype={"dep": str}, parse_dates=["semaine"]), False


def serie(d):
    """Série hebdomadaire régulière (une valeur chaque lundi)."""
    return d.set_index("semaine").taux.sort_index().asfreq("W-MON").interpolate(limit=2)


if __name__ == "__main__":
    for cle in MALADIES:
        for zone in ("france", "departement"):
            d = _telecharger(cle, zone)
            d.round(4).to_csv(ICI / f"{cle}-{zone}.csv.gz", index=False, compression={"method": "gzip", "mtime": 0})
            print(cle, zone, len(d), d.semaine.max().date())
