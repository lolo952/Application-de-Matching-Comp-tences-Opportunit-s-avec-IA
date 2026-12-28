from graphs import skill_network


def test_reseau_vide():
    assert skill_network([], []) == {"nodes": [], "edges": [], "groups": [], "categories": [], "total_jobs": 0}


def test_groupe_et_liens():
    skills = [{"python", "sql"}, {"python", "sql"}, {"seo", "canva"}, {"seo", "canva"}]
    cats = ["IT", "IT", "Marketing", "Marketing"]
    g = skill_network(skills, cats, top=10)
    groupes = {n["id"]: n["group"] for n in g["nodes"]}
    assert groupes["python"] == "IT" and groupes["seo"] == "Marketing"
    liens = {frozenset((e["source"], e["target"])) for e in g["edges"]}
    assert frozenset(("python", "sql")) in liens
    assert frozenset(("python", "seo")) not in liens


def test_filtre_par_metier_et_titres():
    skills = [{"python", "sql"}, {"python", "sql"}, {"seo", "canva"}, {"seo", "canva", "python"}]
    cats = ["IT", "IT", "Marketing", "Marketing"]
    titres = ["Data Analyst", "Data Analyst", "SEO Specialist", "Content Writer"]
    g = skill_network(skills, cats, top=10, category="Marketing", titles=titres)
    assert g["total_jobs"] == 2 and g["categories"] == ["IT", "Marketing"]
    noeuds = {n["id"]: n for n in g["nodes"]}
    assert set(noeuds) == {"seo", "canva", "python"} and noeuds["python"]["count"] == 1
    assert noeuds["python"]["group"] == "IT"  # le groupe reste calculé sur toutes les offres
    assert set(noeuds["seo"]["titles"]) == {"SEO Specialist", "Content Writer"}


def test_categorie_inconnue_donne_un_reseau_vide():
    g = skill_network([{"python"}], ["IT"], category="Cuisine")
    assert g["nodes"] == [] and g["total_jobs"] == 0
