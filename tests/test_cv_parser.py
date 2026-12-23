from cv_parser import analyze_cv, detect_city, detect_education, detect_languages, detect_years, structure_cv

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


def test_annees_d_experience():
    assert detect_years("Développeur avec 5 ans d'expérience en Python") == 5
    assert detect_years("Experience : 3 years in data analysis") == 3


def test_un_age_n_est_pas_de_l_experience():
    assert detect_years("Née en 2000, 25 ans, mobile") is None
    assert detect_years("") is None


def test_niveau_d_etudes():
    assert detect_education("Master en informatique, Licence en maths") == ["Master / Bac+5", "Licence / Bac+3"]
    assert detect_education("Certifié Scrum Master") == []


def test_langues():
    assert detect_languages("Langues : Français, anglais (courant), Arabe") == ["Français", "Anglais", "Arabe"]


def test_structure_et_completude():
    res = structure_cv(CV + " Licence en informatique. 3 ans d'expérience. Langues : français, anglais.")
    assert res["years_experience"] == 3 and res["education"] == ["Licence / Bac+3"]
    assert res["completeness"] == 100
    assert structure_cv("")["completeness"] == 0
