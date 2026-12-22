"""
Prévision à quatre semaines.

Un modèle Extra Trees (scikit-learn) apprend, sur les quatre séries nationales réunies, comment un taux
évolue dans les 1 à 4 semaines selon sa pente récente, la saison et ce qui s'est passé l'an dernier.

    python src/prevision.py 2023-07-03 2025-03-10   # essai sur le passé (deux moitiés possibles en parallèle)
    python src/prevision.py bilan                   # réunit les essais dans data/live/essais.json
"""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.ensemble import ExtraTreesRegressor

sys.path.insert(0, str(Path(__file__).resolve().parent))
from donnees import ICI, MALADIES, charger, serie

HORIZON = 4
PLANCHER = {"grippe": 0.02, "covid": 0.02, "bronchio": 0.1, "ira": 0.05}  # évite que le logarithme s'emballe près de zéro


def indices(s, cle):
    """Ce que le modèle voit à la fin de chaque semaine. Rien ne vient du futur."""
    L = np.log(s + PLANCHER[cle])
    f = pd.DataFrame({"niveau": L - np.log(PLANCHER[cle] * 5)})
    for k in (1, 2, 3, 4, 6):
        f[f"pente{k}"] = L - L.shift(k)
    f["avant"] = L.shift(1) - L.shift(2)
    f["an"] = L.shift(52) - L
    for h in range(1, HORIZON + 1):
        f[f"an{h}"] = L.shift(52 - h) - L.shift(52)
    a = s.index.isocalendar().week.astype(float).values * 2 * np.pi / 52.18
    f["s1"], f["c1"], f["s2"], f["c2"] = np.sin(a), np.cos(a), np.sin(2 * a), np.cos(2 * a)
    for m in MALADIES:
        f[f"est_{m}"] = float(m == cle)
    return f, L


def entrainer(series, limite=None):
    """Un modèle par horizon. `limite` : dernière semaine connue, pour rejouer le passé honnêtement."""
    blocs = []
    for cle, s in series.items():
        s = s[:limite] if limite is not None else s
        f, L = indices(s, cle)
        for h in range(1, HORIZON + 1):
            f[f"cible{h}"] = L.shift(-h) - L
        blocs.append(f)
    d = pd.concat(blocs)
    d = d[d.pente6.notna()]
    x = [c for c in d if not c.startswith("cible")]
    modeles = {}
    for h in range(1, HORIZON + 1):
        q = d[d[f"cible{h}"].notna()]
        modeles[h] = ExtraTreesRegressor(150, min_samples_leaf=3, max_features=0.5, random_state=1, n_jobs=2).fit(q[x].fillna(0), q[f"cible{h}"])
    return modeles


def prevoir(modeles, s, cle, marges=None):
    """Tableau : semaine, taux prévu, bornes de l'intervalle à 80 % mesuré sur le passé."""
    f, L = indices(s, cle)
    der, base, out = f.iloc[[-1]].fillna(0), L.iloc[-1], []
    for h, m in modeles.items():
        p = base + float(m.predict(der)[0])
        bas, haut = marges[cle][str(h)] if marges else (0, 0)
        out.append((s.index[-1] + pd.Timedelta(weeks=h), *(max(0, float(np.exp(p + e) - PLANCHER[cle])) for e in (0, bas, haut))))
    return pd.DataFrame(out, columns=["semaine", "prevu", "bas", "haut"])


def essayer(debut, fin):
    series, res = {m: serie(charger(m, "france")[0]) for m in MALADIES}, []
    for i, t in enumerate(pd.date_range(debut, fin, freq="W-MON")):
        if i % 8 == 0:
            modeles = entrainer(series, t)
        for m, s in series.items():
            p = prevoir(modeles, s[:t], m)
            for h, prevu in enumerate(p.prevu, 1):
                vrai = s.get(t + pd.Timedelta(weeks=h), np.nan)
                if vrai == vrai:
                    res.append((m, t + pd.Timedelta(weeks=h), h, prevu, s[t], vrai))
    pd.DataFrame(res, columns=["m", "semaine", "h", "prevu", "avant", "vrai"]).assign(debut=debut, fin=fin).to_csv(ICI / f"essai-{debut}.csv", index=False)


def bilan():
    fichiers = sorted(ICI.glob("essai-*.csv"))
    r = pd.concat(map(pd.read_csv, fichiers))
    r["ecart"] = [np.log(v + PLANCHER[m]) - np.log(p + PLANCHER[m]) for m, v, p in zip(r.m, r.vrai, r.prevu)]
    r["e_modele"], r["e_rien"] = (r.vrai - r.prevu).abs(), (r.vrai - r.avant).abs()
    r["sens"] = np.sign(r.prevu - r.avant) == np.sign(r.vrai - r.avant)
    out = {"debut": r.debut.min(), "fin": r.fin.max(), "prevus": len(r), "marges": {}, "erreur": {}, "rien": {}, "sens": {}}
    for m, g in r.groupby("m"):
        out["marges"][m] = {str(h): [round(float(q.ecart.quantile(a)), 4) for a in (0.1, 0.9)] for h, q in g.groupby("h")}
        for nom, col in (("erreur", "e_modele"), ("rien", "e_rien"), ("sens", "sens")):
            out[nom][m] = {str(h): round(float(v), 4) for h, v in g.groupby("h")[col].mean().items()}
    (ICI / "essais.json").write_text(json.dumps(out, indent=1), encoding="utf8")
    # Ce que le modèle annonçait quatre semaines à l'avance, pour le montrer face à la réalité.
    r[r.h == HORIZON].sort_values(["m", "semaine"])[["m", "semaine", "prevu", "vrai"]].round(3).to_csv(ICI / "rejeu.csv.gz", index=False, compression={"method": "gzip", "mtime": 0})
    for f in fichiers:
        f.unlink()
    print(json.dumps({k: out[k] for k in ("erreur", "rien", "sens")}, indent=1))


if __name__ == "__main__":
    bilan() if sys.argv[1] == "bilan" else essayer(sys.argv[1], sys.argv[2])
