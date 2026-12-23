"""Test du matching inversé (espace recruteur) avec un faux modèle."""
import numpy as np
import pandas as pd

from engine import Engine


class FauxModele:
    def encode(self, textes, **kwargs):
        return np.array([[1.0, 0.0]] * len(textes))


def moteur():
    e = Engine.__new__(Engine)  # on évite le chargement du vrai modèle et des fichiers
    e.cv = pd.DataFrame({
        "cv_id": ["c1", "c2", "c3", "c4"],
        "city": ["Rabat", "Rabat", "Fes", "Rabat"],
        "mobility": ["", "", "Rabat", ""],
        "contracts": ["CDI", "CDI", "CDI", "Stage"],
        "desired_fields": ["Informatique", "Informatique", "Informatique", "Informatique"],
        "text_match": ["a", "b", "c", "d"],
    })
    e.cv_skills = [{"python", "sql"}, {"python"}, {"python", "sql", "docker"}, {"python"}]
    e.idf = {"python": 1.0, "sql": 2.0, "docker": 1.0}
    e.model = FauxModele()
    # similarité avec l'offre [1, 0] : 1,0 ; 0,8 ; 0,9 ; 0,2 (sous le seuil)
    e._cv_emb = np.array([[1.0, 0.0], [0.8, 0.6], [0.9, 0.436], [0.2, 0.98]])
    return e


OFFRE = {"title": "Développeur Python", "description": "Python et SQL pour une équipe data", "skills": "", "city": "Rabat", "work_type": "Full-Time"}


def test_classement_filtre_ville_contrat_et_seuil():
    res = moteur().recruit(OFFRE, k=10)
    ids = [c["cv_id"] for c in res["candidates"]]
    assert ids == ["c1", "c3", "c2"]            # c4 : stage et sous le seuil ; c3 : mobilité vers Rabat
    assert res["total_cv"] == 4 and res["eligible"] == 3


def test_competences_et_ecarts():
    res = moteur().recruit(OFFRE, k=10)
    assert res["offer_skills"] == ["python", "sql"]
    assert res["candidates"][0]["matched_skills"] == ["python", "sql"]
    assert res["candidates"][2]["missing_skills"] == ["sql"]
    assert res["common_gaps"] == [{"skill": "sql", "count": 1}]


def test_ville_sans_candidat():
    res = moteur().recruit({**OFFRE, "city": "Oujda"}, k=10)
    assert res["candidates"] == [] and res["eligible"] == 0


def test_sans_filtre_ville_ni_contrat():
    res = moteur().recruit({**OFFRE, "city": "", "work_type": ""}, k=2)
    assert len(res["candidates"]) == 2
