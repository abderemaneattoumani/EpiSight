import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
import requests
from streamlit.testing.v1 import AppTest

BASE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE / "src"))
import donnees
from prevision import entrainer, indices, prevoir
from vagues import sommets


@pytest.fixture
def hors_ligne(monkeypatch):
    def refuse(*a, **k):
        raise requests.ConnectionError
    monkeypatch.setattr(donnees.requests, "get", refuse)


def test_secours(hors_ligne):
    for m in donnees.MALADIES:
        for z in ("france", "departement"):
            d, direct = donnees.charger(m, z)
            assert not direct and len(d) > 200 and d.taux.dropna().between(0, 100).all()


def test_aucune_fuite_du_futur(hors_ligne):
    s = donnees.serie(donnees.charger("grippe", "france")[0])
    t = s.index[200]
    a, _ = indices(s, "grippe")
    b, _ = indices(s[:t], "grippe")
    pd.testing.assert_series_equal(a.loc[t], b.loc[t])


def test_prevision_raisonnable(hors_ligne):
    series = {m: donnees.serie(donnees.charger(m, "france")[0]) for m in donnees.MALADIES}
    mod = entrainer(series)
    for m, s in series.items():
        p = prevoir(mod, s, m)
        assert len(p) == 4 and p.semaine.iloc[0] == s.index[-1] + pd.Timedelta(weeks=1)
        assert p.prevu.between(0, s.max() * 1.5).all()


def test_huit_vagues():
    t = pd.read_csv(BASE / "data/processed/indicateurs_tests.csv", parse_dates=["jour"])
    assert len(sommets(t)) == 8 and int(t.cas_positifs.sum()) == 38673066


def poser(a, i, valeur):
    """AppTest attend une liste pour chaque sélecteur : on les remet toutes avant de relancer."""
    g = a.get("button_group")
    for k, b in enumerate(g):
        v = valeur if k == i else b.value
        b.set_value([v] if isinstance(v, str) else v)
    a.run()
    assert not a.exception


def test_page_hors_ligne(hors_ligne):
    a = AppTest.from_file(str(BASE / "dashboard/app.py"), default_timeout=60).run()
    assert not a.exception
    for m in ("covid", "bronchio", "ira"):
        poser(a, 0, m)
    assert "infections respiratoires" in a.title[0].value
    assert a.session_state["maladie_ia"] == "ira" and "infections respiratoires" in " ".join(h.value for h in a.header)
    for an in ("2020", "2023"):
        poser(a, 2, an)
    a.selectbox(key="dep").select("976")
    poser(a, 1, "grippe")
    assert a.session_state["maladie"] == "grippe"
