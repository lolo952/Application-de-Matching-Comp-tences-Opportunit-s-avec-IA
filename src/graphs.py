"""Réseau des compétences du marché (graphe de co-occurrence), pour la page « Graphes ».

Un nœud = une compétence. Deux compétences sont reliées si elles apparaissent ensemble dans des offres.
Chaque nœud reçoit un groupe : la catégorie de métier où la compétence est la plus présente.
"""
from collections import Counter
from math import sqrt


def skill_network(job_skills, job_cats, top=45, max_links_per_node=3, min_together=2, category=None, titles=None):
    """job_skills : liste d'ensembles de compétences (un par offre) ; job_cats : catégorie de chaque offre.

    category : si donné, le réseau est calculé seulement sur les offres de cette catégorie de métier
    (le groupe de chaque compétence reste calculé sur toutes les offres).
    titles : titres des offres (facultatif) ; chaque nœud reçoit alors les titres qui la demandent le plus.

    Renvoie {"nodes": [...], "edges": [...], "groups": [...], "categories": [...], "total_jobs": n}."""
    job_skills, job_cats = list(job_skills), list(job_cats)
    categories = sorted(set(job_cats))
    idx = [i for i, c in enumerate(job_cats) if category is None or c == category]
    freq = Counter(s for i in idx for s in job_skills[i])
    keep = [s for s, _ in freq.most_common(top)]
    keep_set = set(keep)

    # groupe : sur toutes les offres ; liens : sur les offres retenues
    cat_size = Counter(job_cats)
    in_cat = {s: Counter() for s in keep}
    for sk, cat in zip(job_skills, job_cats):
        for s in sk & keep_set:
            in_cat[s][cat] += 1
    together = Counter()
    by_title = {s: Counter() for s in keep}
    for i in idx:
        items = sorted(job_skills[i] & keep_set)
        if titles is not None:
            for s in items:
                by_title[s][titles[i]] += 1
        for a in range(len(items)):
            for b in range(a + 1, len(items)):
                together[(items[a], items[b])] += 1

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
    nodes = []
    for s in keep:
        n = {"id": s, "count": freq[s], "group": group_of(s), "degree": degree[s]}
        if titles is not None:
            n["titles"] = [t for t, _ in by_title[s].most_common(3)]
        nodes.append(n)
    edges = [{"source": a, "target": b, "weight": round(links[(a, b)], 3), "together": together[(a, b)]}
             for a, b in sorted(kept)]
    return {"nodes": nodes, "edges": edges, "groups": groups, "categories": categories, "total_jobs": len(idx)}
