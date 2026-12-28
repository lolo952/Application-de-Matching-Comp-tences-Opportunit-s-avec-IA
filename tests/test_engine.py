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


def moteur_rag():
    e = moteur()
    e.jobs["description"] = ["Analyse de données", "Développement Java", "Cuisine", "Analyse"]
    e.jobs["responsibilities"] = ["Tableaux de bord", "Code", "Plats", "Rapports"]
    e.jobs["experience_req"] = ["2 to 5 Years"] * 4
    e.jobs["qualification"] = ["BA"] * 4
    e.jobs["salary"] = [50000.0] * 4
    e.job_cat = ["Informatique & Données", "Informatique & Données", "Autre", "Informatique & Données"]
    return e


def test_classify_renvoie_la_categorie_des_offres_proches():
    res = moteur_rag().classify("Python SQL", k=2)
    assert res[0]["category"] == "Informatique & Données"


def test_ask_retrouve_des_offres_et_repond(monkeypatch):
    monkeypatch.delenv("LLM_URL", raising=False)
    res = moteur_rag().ask("Quelles missions ?", cv_text="Python SQL", k=2)
    assert res["mode"] == "extractif" and res["intent"] == "missions"
    assert len(res["sources"]) == 2
    assert res["answer"]


def test_ask_avec_filtre_ville_et_contrat(monkeypatch):
    monkeypatch.delenv("LLM_URL", raising=False)
    res = moteur_rag().ask("Quelles missions ?", city="Fes", contracts=["CDI"], k=3)
    assert [s["job_id"] for s in res["sources"]] == ["j4"]


def test_ask_sans_offre_proche(monkeypatch):
    monkeypatch.delenv("LLM_URL", raising=False)
    res = moteur_rag().ask("Quelles missions ?", city="Oujda", contracts=["CDI"])
    assert res["sources"] == [] and "aucune offre" in res["answer"]


def test_ask_avec_cv_la_recherche_utilise_le_texte_du_cv(monkeypatch):
    monkeypatch.delenv("LLM_URL", raising=False)
    e = moteur_rag()
    vus = []

    class Espion(FauxModele):
        def encode(self, textes, **kwargs):
            vus.extend(textes)
            return super().encode(textes, **kwargs)

    e.model = Espion()
    e.ask("Quelle expérience est demandée ?", cv_text="Ingénieure chimiste, contrôle qualité")
    assert vus == ["Ingénieure chimiste, contrôle qualité"]
    vus.clear()
    e.ask("Quelle expérience est demandée ?")
    assert vus == ["Quelle expérience est demandée ?"]


def test_question_libre_renvoie_des_passages(monkeypatch):
    monkeypatch.delenv("LLM_URL", raising=False)
    e = moteur_rag()
    e.jobs["description"] = ["Fluent English is required for meetings with clients.", "Java code", "Cuisine", "Reports"]
    res = e.ask("Faut-il parler anglais ?", k=1)
    assert res["intent"] == "libre"
    assert "Fluent English is required" in res["answer"]


def test_question_libre_sans_passage_proche(monkeypatch):
    monkeypatch.delenv("LLM_URL", raising=False)
    e = moteur_rag()

    class Orthogonal(FauxModele):  # la question est éloignée de toutes les phrases
        def encode(self, textes, **kwargs):
            if textes == ["Quelle est la capitale de la France ?"]:
                return np.array([[0.0, 1.0]])
            return super().encode(textes, **kwargs)

    e.model = Orthogonal()
    e.job_emb = np.array([[0.6, 0.8]] * 4)  # offres retrouvées, mais aucune phrase ne répond
    res = e.ask("Quelle est la capitale de la France ?", k=2)
    assert res["sources"] and "ne contiennent pas de réponse" in res["answer"]
