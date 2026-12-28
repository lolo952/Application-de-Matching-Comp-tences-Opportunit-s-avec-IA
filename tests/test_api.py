import pytest

pytest.importorskip("fastapi")
pytest.importorskip("httpx")
from fastapi.testclient import TestClient  # noqa: E402

import api  # noqa: E402


class FauxMoteur:
    jobs = [1, 2, 3]
    job_skills = [{"python", "sql"}, {"python", "docker"}, {"python", "sql", "docker"}]
    job_cat = ["Informatique & Données"] * 3

    def recommend(self, cv, k=5):
        return [{"job_id": f"j{i}", "title": "T", "role": "R", "city": cv["city"],
                 "work_type": "Full-Time", "score": 0.5, "semantic_score": 0.5,
                 "common_skills": ["python"]} for i in range(min(k, 3))]


    def detail(self, cv, job_id):
        if job_id != "j1":
            raise KeyError(job_id)
        return {"job_id": "j1", "title": "T", "role": "R", "city": cv["city"], "work_type": "Full-Time",
                "score": 0.5, "semantic_score": 0.5, "skill_score": 0.4, "category": "Informatique & Données",
                "category_probability": 0.8, "same_city": True, "in_mobility": False, "contract_ok": True,
                "skills": [{"skill": "python", "weight": 0.6, "matched": True},
                           {"skill": "docker", "weight": 0.4, "matched": False}],
                "similar": []}

    def recruit(self, offer, k=10):
        return {"offer_skills": ["python"], "total_cv": 810, "eligible": 40, "above_threshold": 12,
                "candidates": [{"cv_id": "c1", "city": offer.get("city") or "Rabat", "desired_fields": "Informatique",
                                "contracts": "CDI", "mobility": "", "score": 0.6, "semantic_score": 0.55,
                                "matched_skills": ["python"], "missing_skills": ["docker"]}][:k],
                "common_gaps": [{"skill": "docker", "count": 1}]}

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
    assert d["categories"] == {"Informatique & Données": 3}
    assert d["top_skills"][0] == {"skill": "python", "count": 3}
    assert {x["skill"] for x in d["top_skills"]} == {"python", "sql", "docker"}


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


def test_extract_pdf(client):
    pytest.importorskip("pypdf")
    pytest.importorskip("reportlab")
    import io
    from reportlab.pdfgen import canvas
    buf = io.BytesIO()
    c = canvas.Canvas(buf)
    c.drawString(72, 750, "Developpeuse web a Rabat. Python, Django et SQL.")
    c.save()
    r = client.post("/extract-pdf", content=buf.getvalue(), headers={"Content-Type": "application/pdf"})
    assert r.status_code == 200
    assert "Python" in r.json()["text"]


def test_extract_pdf_refuse_un_non_pdf(client):
    r = client.post("/extract-pdf", content=b"bonjour", headers={"Content-Type": "application/pdf"})
    assert r.status_code == 400


def test_graph_skills(client):
    r = client.get("/graph/skills?top=10")
    assert r.status_code == 200
    g = r.json()
    assert {n["id"] for n in g["nodes"]} == {"python", "sql", "docker"}
    assert all(e["source"] != e["target"] for e in g["edges"])
    assert g["groups"] == ["Informatique & Données"]
    assert g["categories"] == ["Informatique & Données"] and g["total_jobs"] == 3


def test_graph_skills_filtre_par_metier(client):
    r = client.get("/graph/skills", params={"top": 10, "category": "Informatique & Données"})
    assert r.status_code == 200 and r.json()["total_jobs"] == 3
    assert client.get("/graph/skills", params={"category": "Cuisine"}).status_code == 422


def test_match_detail(client):
    body = {"skills": "python", "city": "Rabat", "contracts": ["CDI"], "job_id": "j1"}
    r = client.post("/match-detail", json=body)
    assert r.status_code == 200
    d = r.json()
    assert d["skills"][0]["skill"] == "python" and d["skills"][1]["matched"] is False
    assert abs(sum(s["weight"] for s in d["skills"]) - 1.0) < 1e-6


def test_match_detail_offre_inconnue(client):
    body = {"skills": "python", "city": "Rabat", "contracts": ["CDI"], "job_id": "zzz"}
    assert client.post("/match-detail", json=body).status_code == 404


def test_recruiter_match(client):
    body = {"title": "Dev Python", "description": "Nous cherchons un développeur Python à Rabat.", "city": "Rabat", "k": 3}
    r = client.post("/recruiter/match", json=body)
    assert r.status_code == 200
    d = r.json()
    assert d["candidates"][0]["cv_id"] == "c1" and d["common_gaps"][0]["skill"] == "docker"


def test_recruiter_description_trop_courte(client):
    assert client.post("/recruiter/match", json={"title": "Dev", "description": "court"}).status_code == 422


def test_analyze_cv_donnees_structurees(client):
    r = client.post("/analyze-cv", json={"text": "Développeuse à Rabat, 4 ans d'expérience. Licence. Langues : français, anglais. Python, SQL."})
    assert r.status_code == 200
    d = r.json()
    assert d["years_experience"] == 4 and "Anglais" in d["languages"] and d["completeness"] >= 80
