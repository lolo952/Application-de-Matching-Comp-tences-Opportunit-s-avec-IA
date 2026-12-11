import pytest

pytest.importorskip("fastapi")
pytest.importorskip("httpx")
from fastapi.testclient import TestClient  # noqa: E402

import api  # noqa: E402


class FauxMoteur:
    jobs = [1, 2, 3]

    def recommend(self, cv, k=5):
        return [{"job_id": f"j{i}", "title": "T", "role": "R", "city": cv["city"],
                 "work_type": "Full-Time", "score": 0.5, "semantic_score": 0.5,
                 "common_skills": ["python"]} for i in range(min(k, 3))]


    def classify(self, text, k=15):
        return [{"category": "Informatique & Données", "probability": 0.8},
                {"category": "Réseaux & Systèmes", "probability": 0.2}]

    def ask(self, question, cv_text="", city=None, contracts=None, mobility=(), k=3):
        return {"answer": "Réponse test", "mode": "extractif", "intent": "resume",
                "sources": [{"job_id": "j1", "title": "T", "city": "Rabat", "work_type": "Full-Time", "score": 0.5}]}


@pytest.fixture
def client():
    api.state["engine"] = FauxMoteur()
    yield TestClient(api.app)  # sans "with" : le vrai moteur n'est pas chargé
    api.state.clear()


PROFIL = {"skills": "Python SQL", "city": "Rabat", "contracts": ["CDI"]}


def test_health(client):
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json() == {"status": "ok", "jobs": 3}


def test_match_valide(client):
    r = client.post("/match", json={**PROFIL, "k": 2})
    assert r.status_code == 200
    assert len(r.json()) == 2
    assert r.json()[0]["common_skills"] == ["python"]


def test_match_sans_competences_renvoie_422(client):
    assert client.post("/match", json={"city": "Rabat", "contracts": ["CDI"]}).status_code == 422


def test_match_sans_contrats_renvoie_422(client):
    assert client.post("/match", json={"skills": "Python", "city": "Rabat"}).status_code == 422


@pytest.mark.parametrize("k", [0, 21])
def test_match_k_hors_limites(client, k):
    assert client.post("/match", json={**PROFIL, "k": k}).status_code == 422


def test_page_d_accueil(client):
    r = client.get("/")
    assert r.status_code == 200
    assert "html" in r.headers["content-type"]


def test_analyze_cv(client):
    texte = "Développeuse web à Tanger. Compétences : Python, SQL et React pour des projets web."
    r = client.post("/analyze-cv", json={"text": texte})
    assert r.status_code == 200
    data = r.json()
    assert {"python", "sql", "react"} <= set(data["skills"])
    assert data["city"] == "Tangier"


def test_analyze_cv_texte_trop_court(client):
    assert client.post("/analyze-cv", json={"text": "court"}).status_code == 422


def test_stats(client):
    import pandas as pd

    api.state["engine"].jobs = pd.DataFrame(
        {"city": ["Rabat", "Rabat", "Fes"], "work_type": ["Full-Time", "Intern", "Full-Time"]})
    d = client.get("/stats").json()
    assert d["jobs"] == 3
    assert d["cities"] == {"Rabat": 2, "Fes": 1}
    assert d["work_types"] == {"Full-Time": 2, "Intern": 1}
    assert d["evaluation"]["nb_cv"] == 30


def test_classify_cv(client):
    r = client.post("/classify-cv", json={"text": "Développeuse web à Rabat. Python, SQL et React."})
    assert r.status_code == 200
    cats = r.json()["categories"]
    assert cats[0] == {"category": "Informatique & Données", "probability": 0.8}


def test_classify_cv_texte_trop_court(client):
    assert client.post("/classify-cv", json={"text": "court"}).status_code == 422


def test_ask(client):
    r = client.post("/ask", json={"question": "Quelles missions ?", "cv_text": "Python", "k": 2})
    assert r.status_code == 200
    d = r.json()
    assert d["answer"] == "Réponse test" and d["mode"] == "extractif"
    assert d["sources"][0]["job_id"] == "j1"


def test_ask_question_trop_courte(client):
    assert client.post("/ask", json={"question": "a"}).status_code == 422


@pytest.mark.parametrize("k", [0, 6])
def test_ask_k_hors_limites(client, k):
    assert client.post("/ask", json={"question": "Quelles missions ?", "k": k}).status_code == 422
