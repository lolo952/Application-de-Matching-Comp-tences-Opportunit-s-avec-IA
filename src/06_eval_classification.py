"""Évaluation du classifieur de catégorie de métier (à lancer depuis la racine : python src/06_eval_classification.py).

Deux mesures :
1. Offres : exactitude en laissant chaque offre de côté, ainsi que toutes les offres de même titre
   (sinon une offre quasi identique dans une autre ville rendrait le test trop facile).
2. Les 23 CV d'exemple de data/exemples_cv : la catégorie attendue est celle du métier du CV
   (étiquetée à la main par l'équipe).
"""
from pathlib import Path

import numpy as np
import pandas as pd
from sentence_transformers import SentenceTransformer

from categories import category_of
from classifier import classify, leave_one_out_accuracy
from matching import MODEL_NAME, load_data

ATTENDU = {
    "cv_assistante_juridique_nador": "Juridique",
    "cv_chef_projet_it_casablanca": "Gestion de projet & Logistique",
    "cv_commercial_marrakech": "Ventes & Relation client",
    "cv_comptable_fes": "Finance & Comptabilité",
    "cv_data_analyst_casablanca": "Informatique & Données",
    "cv_developpeur_mobile_tetouan": "Informatique & Données",
    "cv_developpeuse_web_rabat": "Informatique & Données",
    "cv_graphiste_marrakech": "Design & Création",
    "cv_ingenieur_chimiste_tanger": "Ingénierie & Industrie",
    "cv_ingenieur_mecanique_kenitra": "Ingénierie & Industrie",
    "cv_ingenieur_reseaux_oujda": "Réseaux & Systèmes",
    "cv_marketing_stage_tanger": "Marketing & Communication",
    "cv_redactrice_web_rabat": "Marketing & Communication",
    "cv_ressources_humaines_agadir": "Ressources humaines & Administration",
    # 9 CV ajoutés pour couvrir les métiers hors informatique
    "cv_analyste_financier_casablanca": "Finance & Comptabilité",
    "cv_architecte_interieur_casablanca": "Design & Création",
    "cv_charge_clientele_casablanca": "Ventes & Relation client",
    "cv_enseignante_el_jadida": "Santé, social & éducation",
    "cv_infirmiere_meknes": "Santé, social & éducation",
    "cv_ingenieur_civil_marrakech": "Ingénierie & Industrie",
    "cv_juriste_rabat": "Juridique",
    "cv_logisticien_tanger": "Gestion de projet & Logistique",
    "cv_technicien_support_agadir": "Réseaux & Systèmes",
}

_, jobs = load_data()
cats = [category_of(t) for t in jobs["title"]]
model = SentenceTransformer(MODEL_NAME)
emb = np.asarray(model.encode(jobs["text"].tolist(), normalize_embeddings=True, show_progress_bar=False))

print("Offres :", len(jobs), "| catégories :", pd.Series(cats).value_counts().to_dict())
for k in (5, 15):
    acc = leave_one_out_accuracy(emb, cats, k=k, groups=jobs["title"].tolist())
    print(f"1. Exactitude par offre (k={k}, mêmes titres écartés) : {acc:.3f}")

bons, lignes = 0, []
for f in sorted(Path("data/exemples_cv").glob("*.txt")):
    texte = f.read_text(encoding="utf-8")
    e = np.asarray(model.encode([texte], normalize_embeddings=True, show_progress_bar=False))[0]
    top = classify(e, emb, cats, k=15, top=3)
    attendu = ATTENDU.get(f.stem)
    ok = bool(top) and top[0]["category"] == attendu
    bons += ok
    lignes.append((f.stem, attendu, top[0]["category"] if top else "-", ok))
for nom, att, pred, ok in lignes:
    print(f"  {'OK ' if ok else 'ERR'} {nom:34s} attendu={att:38s} prédit={pred}")
print(f"2. CV d'exemple : {bons}/{len(lignes)} bien classés")
