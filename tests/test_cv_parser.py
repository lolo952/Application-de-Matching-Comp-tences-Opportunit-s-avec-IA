from cv_parser import analyze_cv, detect_city

CV = """Marwa, développeuse web basée à Tanger.
Compétences : Python, SQL, React, Bootstrap.
Expérience : stage de 3 mois en développement web à Rabat."""


def test_detecte_la_premiere_ville_citee():
    assert detect_city(CV) == "Tangier"


def test_ville_inconnue():
    assert detect_city("Je vis à Paris") is None


def test_ville_avec_accent():
    assert detect_city("Étudiante à Fès") == "Fes"


def test_analyse_complete():
    res = analyze_cv(CV)
    assert {"python", "sql", "react", "bootstrap"} <= set(res["skills"])
    assert res["city"] == "Tangier"
    assert res["experience"].startswith("Marwa")


def test_texte_vide():
    assert analyze_cv("") == {"skills": [], "city": None, "experience": ""}
