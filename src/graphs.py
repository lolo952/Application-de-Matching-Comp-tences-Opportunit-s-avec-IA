"""Réseau des compétences du marché (graphe de co-occurrence), pour la page « Graphes ».

Un nœud = une compétence. Deux compétences sont reliées si elles apparaissent ensemble dans des offres.
Chaque nœud reçoit un groupe : la catégorie de métier où la compétence est la plus présente.
"""
from collections import Counter
from math import sqrt


def skill_network(job_skills, job_cats, top=45, max_links_per_node=3, min_together=2):
    """job_skills : liste d'ensembles de compétences (un par offre) ; job_cats : catégorie de chaque offre.

    Renvoie {"nodes": [...], "edges": [...], "groups": [...]} (format simple pour le navigateur)."""
    freq = Counter(s for sk in job_skills for s in sk)
    keep = [s for s, _ in freq.most_common(top)]
    keep_set = set(keep)

    # nombre d'offres de chaque catégorie, et de chaque compétence dans chaque catégorie
    cat_size = Counter(job_cats)
    in_cat = {s: Counter() for s in keep}
    together = Counter()
    for sk, cat in zip(job_skills, job_cats):
        items = sorted(sk & keep_set)
        for s in items:
            in_cat[s][cat] += 1
        for i in range(len(items)):
            for j in range(i + 1, len(items)):
                together[(items[i], items[j])] += 1

    def group_of(s):
        # catégorie où la compétence est proportionnellement la plus fréquente
        return max(in_cat[s], key=lambda c: (in_cat[s][c] / cat_size[c], c)) if in_cat[s] else "Autre"

    # force du lien : cosinus (évite que les compétences très fréquentes relient tout)
    links = {}
    for (a, b), n in together.items():
        if n >= min_together:
            links[(a, b)] = n / sqrt(freq[a] * freq[b])

    # on garde, pour chaque compétence, ses liens les plus forts (graphe lisible)
    kept = set()
    for s in keep:
        mine = sorted(((w, k) for k, w in links.items() if s in k), reverse=True)[:max_links_per_node]
        kept.update(k for _, k in mine)

    degree = Counter()
    for a, b in kept:
        degree[a] += 1
        degree[b] += 1

    groups = sorted({group_of(s) for s in keep})
    nodes = [{"id": s, "count": freq[s], "group": group_of(s), "degree": degree[s]} for s in keep]
    edges = [{"source": a, "target": b, "weight": round(links[(a, b)], 3), "together": together[(a, b)]}
             for a, b in sorted(kept)]
    return {"nodes": nodes, "edges": edges, "groups": groups}
