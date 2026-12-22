# EpiSight v2.0

Les virus respiratoires en France, semaine après semaine : grippe, Covid, bronchiolite. Les données se mettent à jour toutes seules, et un modèle prévoit les quatre semaines suivantes.

Page : https://episight.streamlit.app/

## Ce que ça fait

- **Maintenant** : la part des passages aux urgences dus à chaque virus, sur une carte de 13 755 communes colorées selon leur département, comparée à la semaine d'avant et à l'an dernier.
- **Prédiction IA** : les quatre semaines à venir avec leur intervalle, ce que l'IA annonçait face à ce qui est arrivé, et son vrai taux d'erreur.
- **Votre département** : sa courbe face à celle de la France, et les données à télécharger.
- **Le Covid de 2020 à 2023** : 38 673 066 cas positifs, huit vagues repérées par un algorithme, les tests positifs, l'hôpital, les décès, la vaccination et chaque département.

## La prévision

Un ensemble d'arbres (Extra Trees) apprend sur la pente récente, la saison et l'année d'avant. Chaque semaine du 3 juillet 2023 au 30 novembre 2026 a été rejouée en lui cachant la suite, soit 2 840 prévisions. Erreur moyenne à quatre semaines, en points de pourcentage :

| Maladie | Modèle | « Rien ne change » |
|---|---|---|
| Grippe | 0,31 | 0,55 |
| Covid | 0,13 | 0,15 |
| Bronchiolite | 1,25 | 3,41 |
| Toutes infections respiratoires | 0,62 | 0,98 |

Sur le Covid, le gain est faible : ses vagues ne suivent pas les saisons. Le modèle ne peut prévoir ni un nouveau variant, ni un changement de comportement. Ce n'est pas un avis médical.

## Lancer

```bash
pip install -r requirements.txt
streamlit run dashboard/app.py

python src/donnees.py                          # mettre à jour la copie de secours
python src/prevision.py 2023-07-03 2026-11-30  # rejouer le passé (environ deux minutes)
python src/prevision.py bilan
pip install pytest && pytest tests
```

## Fichiers

- `dashboard/app.py` : la page
- `src/donnees.py` : téléchargement, contrôle et copie de secours
- `src/prevision.py` : modèle et essais sur le passé
- `src/vagues.py` : détection des vagues
- `data/live/` : copie de secours, carte et résultats des essais
- `data/processed/`, `notebooks/` : archive du Covid et son étude

Sources : Santé publique France (portail Odissé, réseau Oscour, et data.gouv.fr), geo.api.gouv.fr. Licence CC BY-NC 4.0. Abdérémane Attoumani.
