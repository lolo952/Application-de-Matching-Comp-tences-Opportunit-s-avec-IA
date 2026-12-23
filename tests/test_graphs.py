from graphs import skill_network


def test_reseau_vide():
    assert skill_network([], []) == {"nodes": [], "edges": [], "groups": []}


def test_groupe_et_liens():
    skills = [{"python", "sql"}, {"python", "sql"}, {"seo", "canva"}, {"seo", "canva"}]
    cats = ["IT", "IT", "Marketing", "Marketing"]
    g = skill_network(skills, cats, top=10)
    groupes = {n["id"]: n["group"] for n in g["nodes"]}
    assert groupes["python"] == "IT" and groupes["seo"] == "Marketing"
    liens = {frozenset((e["source"], e["target"])) for e in g["edges"]}
    assert frozenset(("python", "sql")) in liens
    assert frozenset(("python", "seo")) not in liens
