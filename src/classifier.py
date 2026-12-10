"""Classifieur de CV par catégorie de métier : k plus proches voisins sur les embeddings des offres.

Pas d'entraînement lourd : chaque offre (déjà encodée par le modèle d'IA) a une catégorie
(voir categories.py). Un CV prend les catégories de ses offres les plus proches, pondérées
par la similarité.
"""
import numpy as np


def classify(emb, job_emb, job_cats, k=15, top=3):
    """Renvoie les `top` catégories les plus probables : [{"category", "probability"}, ...]."""
    sims = np.asarray(job_emb) @ np.asarray(emb)
    k = max(1, min(k, len(sims)))
    idx = np.argsort(-sims)[:k]
    poids = {}
    for j in idx:
        w = max(float(sims[j]), 0.0)
        poids[job_cats[j]] = poids.get(job_cats[j], 0.0) + w
    total = sum(poids.values())
    if total <= 0:  # aucune offre proche : on ne peut pas classer
        return []
    ordre = sorted(poids.items(), key=lambda kv: -kv[1])[:top]
    return [{"category": c, "probability": round(p / total, 3)} for c, p in ordre]


def leave_one_out_accuracy(job_emb, job_cats, k=15, groups=None):
    """Exactitude (accuracy) en laissant chaque offre de côté tour à tour (pour 06_eval_classification).

    `groups` (un identifiant par offre, par exemple le titre) : les offres du même groupe que
    l'offre testée sont aussi écartées, pour ne pas tricher avec des offres quasi identiques.
    """
    emb = np.asarray(job_emb)
    sims = emb @ emb.T
    np.fill_diagonal(sims, -np.inf)
    if groups is not None:
        g = np.asarray(groups)
        sims[g[:, None] == g[None, :]] = -np.inf
    bon = 0
    for i in range(len(emb)):
        idx = np.argsort(-sims[i])[:k]
        poids = {}
        for j in idx:
            poids[job_cats[j]] = poids.get(job_cats[j], 0.0) + max(float(sims[i, j]), 0.0)
        if poids and max(poids, key=poids.get) == job_cats[i]:
            bon += 1
    return bon / len(emb)
