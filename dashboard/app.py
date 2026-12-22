"""EpiSight : les virus respiratoires en France, semaine après semaine. Abdérémane Attoumani."""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

BASE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE / "src"))
from donnees import MALADIES, charger, serie
from prevision import entrainer, prevoir
from vagues import sommets

ENCRE, DOUX, GRILLE, CORAIL, GRIS = "#fdf0ec", "#d3b6bd", "rgba(253,240,236,.09)", "#ff7d6e", "#a68794"
ECHELLE = [[0, "#40263a"], [0.25, "#7c3446"], [0.55, "#d9544f"], [0.8, "#ff9a76"], [1, "#ffe9c9"]]
MOIS = "janvier février mars avril mai juin juillet août septembre octobre novembre décembre".split()

st.set_page_config(page_title="EpiSight : les virus respiratoires en France", page_icon=str(BASE / "dashboard/static/icone.png"), layout="wide", initial_sidebar_state="collapsed")
st.html("""<style>
[data-testid="stHeader"]{background:transparent}[data-testid="stDecoration"]{display:none}
.block-container{max-width:84rem;padding:2.6rem clamp(1.1rem,4vw,4rem) 3rem}
h1,h2,h3{font-stretch:118%;letter-spacing:-.03em;text-wrap:balance}
h1{font-size:clamp(2rem,4.6vw,3.9rem)!important;font-weight:600!important;line-height:1.05!important;padding:.4rem 0 .6rem!important}
h2{font-size:clamp(1.45rem,2.6vw,2.1rem)!important;font-weight:600!important}h3{font-size:1.2rem!important;font-weight:600!important}
.marque{font-weight:650;font-stretch:112%;font-size:1.1rem}
.grand{font-size:clamp(3rem,6vw,5rem);font-weight:600;font-stretch:115%;letter-spacing:-.045em;line-height:1;color:#ff9a76;font-variant-numeric:tabular-nums}
.doux,.doux p{color:#d3b6bd}.lire{max-width:42rem}
.faits{display:grid;grid-template-columns:repeat(auto-fit,minmax(9.5rem,1fr));gap:1.6rem 2.5rem;margin:.6rem 0 1.2rem!important;padding:0!important}.faits div,.faits dt{margin:0;padding:0}
.faits dt{color:#d3b6bd}.faits dd{margin:0!important;font-size:1.7rem;font-weight:600;font-stretch:112%;letter-spacing:-.02em;white-space:nowrap}
.faits dd.chaud{color:#ff9a76;font-size:2.2rem}
.ia{border-left:3px solid #ff9a76;padding:.2rem 0 .2rem 1.2rem;margin:.6rem 0;display:grid;gap:.5rem;max-width:42rem}.ia h3,.ia p{margin:0;padding:0}.ia b{font-size:1.35rem;color:#ff9a76}
footer{border-top:1px solid #4a2f40;margin-top:3rem;padding-top:1.6rem;color:#d3b6bd;display:grid;gap:.5rem;max-width:60rem}footer p{margin:0}footer b{color:#fdf0ec}footer a{color:#ffab9e;margin-right:.9rem}
button:focus-visible,[role=tab]:focus-visible{outline:2px solid #ff9a76!important;outline-offset:2px}
[data-testid="stMain"] button{min-height:2.6rem}
@media(max-width:640px){[data-testid="stButtonGroup"] button{padding-inline:.72rem}.block-container{padding-top:2.2rem}}
</style>""")


# ---------- Données ----------
@st.cache_data(ttl=6 * 3600, show_spinner="Chargement des dernières données de Santé publique France.")
def donnees():
    """Les deux échelles, pour les quatre séries, téléchargées en parallèle."""
    from concurrent.futures import ThreadPoolExecutor
    cles = [(m, z) for m in MALADIES for z in ("france", "departement")]
    with ThreadPoolExecutor(8) as p:
        r = dict(zip(cles, p.map(lambda c: charger(*c), cles)))
    return {c: d for c, (d, _) in r.items()}, all(ok for _, ok in r.values())


@st.cache_data(ttl=6 * 3600, show_spinner="Calcul des prévisions.")
def previsions(derniere):
    series = {m: serie(D[m, "france"]) for m in MALADIES}
    modeles = entrainer(series)
    return {m: prevoir(modeles, s, m, ESSAIS["marges"]) for m, s in series.items()}


@st.cache_data
def fixes():
    p = BASE / "data" / "processed"
    lire = lambda n: pd.read_csv(p / f"{n}.csv", parse_dates=["jour"])
    return (pd.read_csv(BASE / "data/live/carte.csv.gz", dtype={"dep": str}), json.loads((BASE / "data/live/essais.json").read_text(encoding="utf8")),
            lire("indicateurs_tests"), lire("indicateurs_hosp"), lire("indicateurs_vacc"),
            pd.read_csv(p / "tests_par_dep.csv", usecols=["dep", "jour", "taux_incidence", "taux_positivite"], dtype={"dep": str}, parse_dates=["jour"]),
            pd.read_csv(BASE / "data/live/rejeu.csv.gz", parse_dates=["semaine"]))


TELEPHONE = "Mobi" in (st.context.headers.get("User-Agent") or "")
VERSION = "2.0"
CARTE, ESSAIS, tests, hosp, vacc, tests_dep, REJEU = fixes()
D, direct = donnees()

nb = lambda n: f"{n:,.0f}".replace(",", "\u00a0")
pct = lambda v, n=1: f"{v:.{n}f}".replace(".", ",") + "\u00a0%"
jour = lambda t: f"{'1er' if t.day == 1 else t.day} {MOIS[t.month - 1]} {t.year}"


def habiller(f, hauteur, unite="", **k):
    f.update_layout(height=hauteur, template="none", margin=dict(l=4, r=10, t=8, b=4), paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)", separators=",\u00a0",
                    font=dict(family="Mona Sans, sans-serif", size=14, color=DOUX), hovermode="x unified", dragmode=False,
                    hoverlabel=dict(bgcolor="#2b1925", bordercolor="#5b3b4e", font=dict(color=ENCRE, size=14)),
                    legend=dict(orientation="h", y=1.02, yanchor="bottom", x=0, font=dict(color=ENCRE)), **k)
    f.update_xaxes(showgrid=False, zeroline=False, linecolor="#5b3b4e", hoverformat="%d/%m/%Y", tickformat="%m/%Y", nticks=7, fixedrange=True, automargin=True, tickfont_color=DOUX)
    f.update_yaxes(gridcolor=GRILLE, zeroline=False, ticksuffix=unite, rangemode="tozero", nticks=5, fixedrange=True, automargin=True, tickfont_color=DOUX)
    return f


def tracer(f, cle, **k):
    return st.plotly_chart(f, width="stretch", key=cle, theme=None, config={"displayModeBar": False}, **k)


def ligne(x, y, nom, couleur, modele, epais=2, **k):
    return go.Scatter(x=x, y=y, mode="lines", name=nom, line=dict(color=couleur, width=epais), hovertemplate=modele, **k)


def suivre(source, autre):
    """Le choix de la maladie est le même dans les deux onglets."""
    v = st.session_state[source] or "grippe"
    st.session_state[source] = st.session_state[autre] = v


def choisir(cle, autre):
    return st.segmented_control("Maladie", list(MALADIES), format_func=lambda c: MALADIES[c][0], label_visibility="collapsed", key=cle, on_change=suivre, args=(cle, autre)) or "grippe"


# ---------- Page ----------
st.session_state.setdefault("maladie", "grippe")
st.session_state.setdefault("maladie_ia", "grippe")
st.html('<div class="marque">EpiSight</div>')
actuel, futur_ia, archive, methode = st.tabs(["Maintenant", "Prédiction IA", "Le Covid de 2020 à 2023", "La méthode"])

with actuel:
    entete = st.container()
    m = choisir("maladie", "maladie_ia")
    s, dep = serie(D[m, "france"]), D[m, "departement"]
    fin, der, avant = s.index[-1], s.iloc[-1], s.iloc[-2]
    prev = previsions(str(fin.date()))[m]
    evol, futur = der / max(avant, 0.01) - 1, prev.prevu.iloc[-1] / max(der, 0.01) - 1
    verbe = lambda e: "monte vite" if e > 0.25 else "monte" if e > 0.06 else "recule vite" if e < -0.25 else "recule" if e < -0.06 else "reste stable"
    nom = MALADIES[m][1]
    with entete:
        st.title(f"{nom[0].upper()}{nom[1:]} {verbe(evol)} en France.", anchor=False)
        st.html(f'<p class="doux lire">Semaine du {jour(fin)}. ' + ("Données de Santé publique France, mises à jour chaque semaine.</p>" if direct
                else "Le site de Santé publique France ne répond pas : voici la dernière copie enregistrée.</p>"))

    qui = "chez les bébés de moins d'un an" if m == "bronchio" else "à l'hôpital, tous âges"
    gauche, droite = st.columns([1.15, 1], gap="large", vertical_alignment="center")
    sem = dep[dep.semaine == dep.semaine.max()].set_index("dep")
    with gauche:
        t = CARTE.dep.map(sem.taux)
        haut = float(np.nanpercentile(sem.taux, 97)) or 1.0
        f = go.Figure(go.Scattergl(x=CARTE.x, y=CARTE.y, mode="markers", customdata=np.stack([CARTE.dep, CARTE.dep.map(sem.nom).fillna(""), t.map(lambda v: "pas de donnée" if v != v else pct(v))], -1),
                                   hovertemplate="%{customdata[1]} (%{customdata[0]})<br>%{customdata[2]} des passages<extra></extra>",
                                   marker=dict(size=np.clip(1.9 + np.log10(CARTE["pop"] + 1) * 0.75, 2, 7) * (0.62 if TELEPHONE else 1), color=t.fillna(0), colorscale=ECHELLE, cmin=0, cmax=haut, opacity=0.95, line_width=0)))
        habiller(f, 285 if TELEPHONE else 500, showlegend=False)
        f.update_layout(hovermode="closest", clickmode="event+select", margin=dict(l=0, r=0, t=0, b=0))
        f.update_traces(selected=dict(marker=dict(opacity=0.95)), unselected=dict(marker=dict(opacity=0.95)))
        f.update_xaxes(visible=False, range=[CARTE.x.min() - 0.15, CARTE.x.max() + 0.15]); f.update_yaxes(visible=False, scaleanchor="x", scaleratio=1, rangemode="normal", range=[CARTE.y.min() - 0.15, CARTE.y.max() + 0.15])
        clic = tracer(f, "carte", on_select="rerun", selection_mode="points")
        st.html(f'<div style="display:flex;align-items:center;gap:.8rem" class="doux"><span>0 %</span><span style="flex:1;max-width:14rem;height:6px;border-radius:6px;background:linear-gradient(90deg,{",".join(f"{c} {int(p * 100)}%" for p, c in ECHELLE)})"></span><span>{pct(haut)} et plus</span></div>')
    haut_prevu = prev.loc[prev.prevu.idxmax()]
    sommet = f" Le sommet serait autour de {pct(haut_prevu.prevu)}, la semaine du {jour(haut_prevu.semaine)}." if haut_prevu.prevu > max(der, prev.prevu.iloc[-1]) * 1.05 else ""
    with droite:
        st.html(f'<div class="grand">{pct(der)}</div><p class="doux lire" style="margin-top:.6rem">des passages aux urgences {qui}. C\'était {pct(avant)} la semaine d\'avant, et {pct(s.iloc[-53])} il y a un an.</p>')
        st.html(f'<div class="ia"><h3>Prédiction IA</h3><p>Dans quatre semaines : <b>{pct(prev.prevu.iloc[-1])}</b>, entre {pct(prev.bas.iloc[-1])} et {pct(prev.haut.iloc[-1])} dans 8 cas sur 10.{sommet}</p>'
                f'<p class="doux">Les courbes et la fiabilité sont dans l\'onglet « Prédiction IA ».</p></div>')
        st.html('<p class="doux lire">Chaque point est une commune. Sa couleur est celle de son département. Touchez la carte pour voir un département en détail.</p>')

    st.header("Cette saison et la précédente", anchor=False)
    vue, passe = s.iloc[-40:], s.shift(52).iloc[-40:]
    suite = pd.Series([s.get(x - pd.Timedelta(weeks=52), np.nan) for x in prev.semaine], prev.semaine)
    passe = pd.concat([passe, suite])
    f = go.Figure()
    f.add_scatter(x=[fin, *prev.semaine], y=[der, *prev.haut], mode="lines", line_width=0, hoverinfo="skip", showlegend=False)
    f.add_scatter(x=[fin, *prev.semaine], y=[der, *prev.bas], mode="lines", line_width=0, fill="tonexty", fillcolor="rgba(255,125,110,.2)", name="8 cas sur 10", hoverinfo="skip")
    f.add_scatter(x=passe.index, y=passe, mode="lines", line=dict(color=GRIS, width=2), name="Un an plus tôt", hovertemplate="%{y:.1f} %")
    f.add_scatter(x=vue.index, y=vue, mode="lines", line=dict(color=CORAIL, width=3), name="Cette saison", hovertemplate="%{y:.1f} %")
    f.add_scatter(x=[fin, *prev.semaine], y=[der, *prev.prevu], mode="lines+markers", line=dict(color=CORAIL, width=2, dash="dot"), marker=dict(size=[0, 8, 8, 8, 8]), name="Prévision", hovertemplate="%{y:.1f} %")
    tracer(habiller(f, 400, " %"), "saison")
    with st.expander("Voir les chiffres"):
        st.dataframe(pd.DataFrame({"Semaine du": [*vue.index[::-1][:12].strftime("%d/%m/%Y")], "Taux": [pct(v) for v in vue[::-1][:12]], "Un an plus tôt": [pct(v) if v == v else "" for v in passe.reindex(vue.index[::-1][:12])]}), hide_index=True, width="stretch")

    g, d = st.columns(2, gap="large")
    with g:
        st.subheader("Hiver après hiver", anchor=False)
        f = go.Figure()
        debut = fin.year if fin.month >= 8 else fin.year - 1
        for an in range(max(s.index[0].year, debut - 5), debut + 1):
            h = s[(s.index >= f"{an}-08-01") & (s.index < f"{an + 1}-08-01")]
            ici = an == debut
            f.add_trace(ligne(pd.Timestamp("2000-08-01") + (h.index - pd.Timestamp(f"{an}-08-01")), h, f"{an}-{an + 1}", CORAIL if ici else ["#5d4356", "#745468", "#8d687b", "#a87f8f", "#c49ba6"][min(4, max(0, an - debut + 5))], "%{y:.1f} %", 3 if ici else 1.6))
        habiller(f, 330, " %").update_xaxes(tickvals=[pd.Timestamp(x) for x in ("2000-09-01", "2000-11-01", "2001-01-01", "2001-03-01", "2001-05-01", "2001-07-01")], ticktext=["sept.", "nov.", "janv.", "mars", "mai", "juil."], hoverformat="%d/%m")
        tracer(f, "hivers")
    with d:
        st.subheader("Hospitalisations après les urgences", anchor=False)
        hop = D[m, "france"].set_index("semaine").hospit.sort_index().asfreq("W-MON").interpolate(limit=2)
        f = go.Figure([ligne(hop.index[-92:-52] + pd.Timedelta(weeks=52), hop.iloc[-92:-52], "Un an plus tôt", GRIS, "%{y:.1f} %"), ligne(hop.index[-40:], hop.iloc[-40:], "Cette saison", CORAIL, "%{y:.1f} %", 3)])
        tracer(habiller(f, 330, " %"), "hospit")
        st.html(f'<p class="doux">Part de {nom} parmi les personnes gardées à l\'hôpital après être passées aux urgences{", enfants de moins d’un an" if m == "bronchio" else ""}.</p>')
    g, d = st.columns(2, gap="large")
    with g:
        st.subheader("Grippe et Covid, côte à côte", anchor=False)
        f = go.Figure([ligne(x.index[-104:], x.iloc[-104:], MALADIES[c][0], t, "%{y:.1f} %", 2.5) for c, t in (("grippe", CORAIL), ("covid", "#ffe9c9")) for x in [serie(D[c, "france"])]])
        tracer(habiller(f, 340, " %"), "duo")
    with d:
        st.subheader("Les dix départements les plus touchés", anchor=False)
        top = sem.dropna(subset=["taux"]).nlargest(10, "taux")[::-1]
        f = go.Figure(go.Bar(x=top.taux, y=top.nom, orientation="h", marker=dict(color=CORAIL, cornerradius=4), text=[pct(v) for v in top.taux], textposition="outside", cliponaxis=False, textfont_color=ENCRE, hovertemplate="%{y} : %{x:.1f} %<extra></extra>"))
        habiller(f, 340, showlegend=False).update_layout(hovermode="closest", bargap=0.35)
        f.update_xaxes(visible=False, range=[0, top.taux.max() * 1.22]); f.update_yaxes(nticks=10, tickfont_color=ENCRE, showgrid=False, rangemode="normal")
        tracer(f, "top")

    st.header("Dans votre département", anchor=False)
    noms = sem.nom.dropna().sort_index()
    touche = clic.selection.points[0]["customdata"][0] if clic and clic.selection.points else None
    if touche in noms.index and st.session_state.get("vu") != touche:
        st.session_state.vu = st.session_state.dep = touche
    if st.session_state.get("dep") not in noms.index:
        st.session_state.dep = "75"
    choix = st.selectbox("Département", list(noms.index), format_func=lambda c: f"{noms[c]} ({c})", key="dep")
    local = serie(dep[dep.dep == choix])
    ld, ref = local.iloc[-1], sem.taux.dropna()
    if ld == ld:
        rang = int((ref > ld).sum()) + 1
        st.html(f'<p class="lire">{noms[choix]} : <b>{pct(ld)}</b> des passages aux urgences, contre {pct(der)} en France. {"C’est le taux le plus élevé" if rang == 1 else f"{rang}e taux le plus élevé"} sur {len(ref)} départements.</p>')
    else:
        st.html(f'<p class="lire">{noms[choix]} n\'a pas transmis de donnée cette semaine.</p>')
    f = go.Figure()
    f.add_scatter(x=vue.index, y=vue, mode="lines", line=dict(color=GRIS, width=2), name="France", hovertemplate="%{y:.1f} %")
    f.add_scatter(x=local.index[-40:], y=local.iloc[-40:], mode="lines", line=dict(color=CORAIL, width=3), name=noms[choix], hovertemplate="%{y:.1f} %")
    tracer(habiller(f, 320, " %"), "local")
    st.download_button("Télécharger les données de cette page", dep.assign(taux=dep.taux.round(3)).to_csv(index=False).encode("utf-8-sig"), f"episight-{m}-departements.csv", "text/csv", on_click="ignore")

with futur_ia:
    m = choisir("maladie_ia", "maladie")
    fort, faible = ESSAIS["sens"][m]["4"], 1 - ESSAIS["erreur"][m]["4"] / ESSAIS["rien"][m]["4"]
    st.header(f"Prédiction IA : {MALADIES[m][1]} sur quatre semaines", anchor=False)
    st.html(f'<p class="doux lire">Calculée à partir de la semaine du {jour(fin)}, la dernière publiée. Sous chaque valeur, la fourchette où le vrai taux tombe 8 fois sur 10.</p><dl class="faits">'
            + "".join(f'<div><dt>Semaine du {jour(p.semaine)[:-5]}</dt><dd class="chaud">{pct(p.prevu)}</dd><dt>{pct(p.bas)} à {pct(p.haut)}</dt></div>' for p in prev.itertuples()) + "</dl>")
    f, r = go.Figure(), s.iloc[-16:]
    f.add_scatter(x=[fin, *prev.semaine], y=[der, *prev.haut], mode="lines", line_width=0, hoverinfo="skip", showlegend=False)
    f.add_scatter(x=[fin, *prev.semaine], y=[der, *prev.bas], mode="lines", line_width=0, fill="tonexty", fillcolor="rgba(255,154,118,.24)", name="8 cas sur 10", hoverinfo="skip")
    f.add_trace(ligne(r.index, r, "Taux mesuré", ENCRE, "%{y:.1f} %", 3))
    f.add_scatter(x=[fin, *prev.semaine], y=[der, *prev.prevu], mode="lines+markers", line=dict(color="#ff9a76", width=3, dash="dot"), marker=dict(size=[0, 10, 10, 10, 10]), name="Prédiction de l'IA", hovertemplate="%{y:.1f} %")
    f.add_vline(x=fin, line=dict(color=GRIS, width=1, dash="dash"))
    tracer(habiller(f, 420, " %"), "ia")

    g, d = st.columns(2, gap="large")
    with g:
        st.subheader("Ce qu'elle annonçait, ce qui est arrivé", anchor=False)
        q = REJEU[REJEU.m == m]
        tracer(habiller(go.Figure([ligne(q.semaine, q.vrai, "Taux réel", ENCRE, "%{y:.1f} %"), ligne(q.semaine, q.prevu, "Annoncé 4 semaines avant", "#ff9a76", "%{y:.1f} %")]), 340, " %"), "rejeu")
        st.html(f'<p class="doux">Le passé rejoué semaine par semaine, en cachant la suite à l\'IA. Elle devine le bon sens, hausse ou baisse, {round(fort * 100)} fois sur 100.</p>')
    with d:
        st.subheader("Son erreur, selon l'avance", anchor=False)
        x = ["1 semaine", "2 semaines", "3 semaines", "4 semaines"]
        f = go.Figure([go.Bar(x=x, y=[ESSAIS[k][m][str(h)] for h in range(1, 5)], name=n, marker=dict(color=c, cornerradius=4), hovertemplate="%{y:.2f} point") for k, n, c in (("erreur", "Prédiction de l'IA", "#ff9a76"), ("rien", "Dire « rien ne change »", GRIS))])
        habiller(f, 340).update_layout(bargap=0.35, bargroupgap=0.08); f.update_xaxes(tickformat=None, hoverformat=None, type="category")
        tracer(f, "erreurs")
        st.html(f'<p class="doux">Écart moyen avec la réalité, en points. À quatre semaines, l\'IA se trompe {round(faible * 100)} % de moins que si on disait que rien ne change.{" Pour le Covid, le gain est mince : ses vagues ne suivent pas les saisons." if m == "covid" else ""}</p>')
    st.html('<p class="doux lire">Cette IA ne peut prévoir ni un nouveau variant, ni un changement de comportement. Ce n\'est pas un avis médical.</p>')

with archive:
    v = sommets(tests)
    st.header(f"{len(v)} vagues en trois ans", anchor=False)
    st.html(f'<p class="doux lire">Du {jour(tests.jour.min())} au {jour(tests.jour.max())}, chaque test positif a été compté. L\'algorithme repère les sommets tout seul.</p>'
            f'<dl class="faits"><div><dt>Cas positifs</dt><dd>{nb(tests.cas_positifs.sum() / 1e5).replace(chr(0xa0), "")[:-1]},{nb(tests.cas_positifs.sum() / 1e5)[-1]} millions</dd></div><div><dt>Pire journée (moyenne sur 7 jours)</dt><dd>{nb(tests.cas_mm7.max())}</dd></div>'
            f'<div><dt>Pic en réanimation</dt><dd>{nb(hosp.reanimation.max())} patients</dd></div><div><dt>Vaccinés (schéma complet)</dt><dd>{pct(vacc.couv_complet_pct.max())}</dd></div></dl>')
    annees = ["Tout", *map(str, range(2020, 2024))]
    an = st.segmented_control("Période", annees, default="Tout", label_visibility="collapsed", key="periode") or "Tout"
    couper = lambda t: t if an == "Tout" else t[t.jour.dt.year == int(an)]
    T, H, V, W = map(couper, (tests, hosp, vacc, v))

    def aire(titre, t, col, modele, cle, unite="", couleur=CORAIL, repere=None):
        st.subheader(titre, anchor=False)
        if t.empty or t[col].dropna().empty:
            st.html('<p class="doux">Pas de donnée pour cette année.</p>')
            return
        f = go.Figure(ligne(t.jour, t[col], titre, couleur, modele + "<extra></extra>", fill="tozeroy", fillcolor="rgba(255,125,110,.12)"))
        if repere:
            f.add_hline(y=repere[0], line=dict(color=GRIS, width=1, dash="dash"), annotation=dict(text=repere[1], bgcolor="rgba(21,10,17,.75)", font=dict(color=DOUX, size=13)), annotation_position="top right")
        tracer(habiller(f, 300, unite, showlegend=False), cle)

    st.subheader("Cas positifs par jour, et les sommets repérés", anchor=False)
    f = go.Figure()
    f.add_scatter(x=T.jour, y=T.cas_mm7, mode="lines", line=dict(color=CORAIL, width=2), fill="tozeroy", fillcolor="rgba(255,125,110,.16)", name="Cas par jour", hovertemplate="%{y:,.0f} cas par jour")
    f.add_scatter(x=W.jour, y=W.cas_mm7, mode="markers", marker=dict(size=9, color="#ffe9c9"), name="Sommet", customdata=W.nom, hovertemplate="%{customdata}")
    tracer(habiller(f, 420, showlegend=False), "vagues")
    with st.expander("Voir les huit vagues en chiffres"):
        st.dataframe(pd.DataFrame({"Vague": v.nom, "Sommet": v.jour.map(jour), "Cas par jour": v.cas_mm7.map(nb)}), hide_index=True, width="stretch")
    a, b = st.columns(2, gap="large")
    with a:
        aire("Part des tests positifs", T, "tp_mm7", "%{y:.1f} %", "positifs", " %", repere=(5, "5 %, repère de l'OMS"))
        aire("Patients en réanimation", H, "rea_mm7", "%{y:,.0f} patients", "rea", repere=(5000, "environ 5 000 lits avant la crise"))
        st.subheader("Part de la population vaccinée", anchor=False)
        if V.empty:
            st.html('<p class="doux">La vaccination commence le 27 décembre 2020.</p>')
        else:
            tracer(habiller(go.Figure([ligne(V.jour, V[c], n, t, "%{y:.1f} %") for c, n, t in (("couv_dose1_pct", "1re dose", "#ffe9c9"), ("couv_complet_pct", "Schéma complet", CORAIL), ("couv_rappel_pct", "Rappel", GRIS))]), 300, " %"), "vaccins")
    with b:
        aire("Patients hospitalisés", H, "hosp_mm7", "%{y:,.0f} patients", "hospitalises")
        aire("Décès à l'hôpital par jour", H, "deces_mm7", "%{y:,.0f} décès", "deces")
        aire("Injections par jour", V.assign(doses=vacc.doses_jour.rolling(7, min_periods=1).mean().reindex(V.index)), "doses", "%{y:,.0f} injections", "doses")

    st.header("Le Covid, département par département", anchor=False)
    codes = [c for c in noms.index if c in set(tests_dep.dep)]
    c2 = st.selectbox("Département pour la période 2020 à 2023", codes, index=codes.index("75"), format_func=lambda c: f"{noms[c]} ({c})", key="dep_covid")
    L = couper(tests_dep[tests_dep.dep == c2])
    a, b = st.columns(2, gap="large")
    with a:
        aire("Cas sur 7 jours pour 100 000 habitants", L, "taux_incidence", "%{y:,.0f} cas", "incidence", repere=(50, "50, seuil d'alerte de 2020"))
    with b:
        aire("Part des tests positifs dans ce département", L.assign(lisse=L.taux_positivite.rolling(7, min_periods=1).mean()), "lisse", "%{y:.1f} %", "positifs_dep", " %")

with methode:
    st.header("D'où viennent les chiffres", anchor=False)
    st.markdown("""Chaque semaine, les services d'urgences du réseau Oscour envoient leurs diagnostics à Santé publique France. EpiSight télécharge ces données à l'ouverture de la page et les garde six heures. Les dernières semaines peuvent encore être corrigées par la source.

Le taux affiché est la part des passages aux urgences dus à la maladie. Ce n'est pas le nombre de malades : beaucoup restent chez eux. Pour la bronchiolite, seuls les enfants de moins d'un an sont comptés.""")
    st.header("La prévision, testée sur le passé", anchor=False)
    d0, d1 = (jour(pd.Timestamp(ESSAIS[k])) for k in ("debut", "fin"))
    st.markdown(f"""Le modèle est un ensemble de 150 arbres (Extra Trees, scikit-learn). Il regarde la pente récente, la saison et l'année précédente. Pour le juger, j'ai rejoué chaque semaine du {d0} au {d1} en lui cachant la suite : {nb(ESSAIS["prevus"])} prévisions. Je les compare à la méthode la plus simple, dire que rien ne change.""")
    st.dataframe(pd.DataFrame([{"Maladie": MALADIES[c][0], "Dans": f"{h} semaine{'s' if h > 1 else ''}", "Erreur du modèle": pct(ESSAIS["erreur"][c][str(h)], 2), "Erreur si rien ne change": pct(ESSAIS["rien"][c][str(h)], 2), "Bonne direction": f"{round(ESSAIS['sens'][c][str(h)] * 100)} %"} for c in MALADIES for h in (1, 4)]), hide_index=True, width="stretch")
    st.markdown("""Les erreurs sont en points : 0,5 % d'erreur, c'est annoncer 3 % quand le vrai taux est 3,5 %. Les bornes « 8 cas sur 10 » viennent de ces erreurs passées.

**Ce que le modèle ne sait pas faire :** prévoir un nouveau variant, un confinement ou une campagne de vaccination. EpiSight n'est pas un avis médical.""")

st.html(f"""<footer><p><b>EpiSight v{VERSION}</b></p>
<p>Données actuelles : Santé publique France, portail Odissé (réseau Oscour), {"mises à jour en direct" if direct else "copie enregistrée"}, semaine du {jour(fin)}. Archives du Covid : data.gouv.fr, de mai 2020 à juin 2023. Contours : geo.api.gouv.fr.</p>
<p>Projet de démonstration, sans valeur médicale. Abdérémane Attoumani, analyse de données et IA. <a href="https://github.com/abderemaneattoumani/EpiSight" target="_blank" rel="noopener noreferrer">GitHub</a> <a href="https://abderemaneattoumani.vercel.app/" target="_blank" rel="noopener noreferrer">Portfolio</a></p></footer>""")
