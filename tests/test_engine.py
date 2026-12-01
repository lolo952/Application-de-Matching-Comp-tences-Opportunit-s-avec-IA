"""Test du moteur avec un faux modèle : vérifie le classement, le seuil et le score hybride."""
import numpy as np
import pandas as pd

from engine import Engine


class FauxModele:
    def encode(self, textes, **kwargs):
        return np.array([[1.0, 0.0]] * len(textes))


def moteur():
    e = Engine.__new__(Engine)  # on évite le chargement du vrai modèle et des fichiers
    e.jobs = pd.DataFrame({
        "job_id": ["j1", "j2", "j3", "j4"],
        "title": ["Dev Python", "Dev Java", "Cuisinier", "Dev Python Rabat"],
        "role": ["Backend", "Backend", "Chef", "Backend"],
        "city": ["Rabat", "Rabat", "Rabat", "Fes"],
        "work_type": ["Full-Time"] * 4,
    })
    e.job_skills = [{"python", "sql"}, {"java"}, set(), {"python"}]
    e.idf = {"python": 1.0, "sql": 2.0, "java": 1.0}
    e.model = FauxModele()
    # similarité cosinus avec le profil [1, 0] : 1,0 ; 0,8 ; 0,3 (sous le seuil) ; 1,0 (autre ville)
    e.job_emb = np.array([[1.0, 0.0], [0.8, 0.6], [0.3, 0.954], [1.0, 0.0]])
    return e


CV = {"skills": "Python SQL", "experience": "", "desired_fields": "",
      "city": "Rabat", "mobility": [], "contracts": ["CDI"]}


def test_classement_et_filtres():
    res = moteur().recommend(CV, k=5)
    assert [r["job_id"] for r in res] == ["j1", "j2"]  # j3 sous le seuil, j4 dans une autre ville


def test_competences_communes_et_score():
    res = moteur().recommend(CV, k=5)
    assert res[0]["common_skills"] == ["python", "sql"]
    assert res[0]["score"] > res[1]["score"]
    assert res[1]["common_skills"] == []
    assert res[0]["missing_skills"] == []
    assert res[1]["missing_skills"] == ["java"]


def test_k_limite_le_nombre_de_resultats():
    assert len(moteur().recommend(CV, k=1)) == 1


def test_ville_sans_offre_renvoie_liste_vide():
    assert moteur().recommend({**CV, "city": "Oujda"}, k=5) == []
