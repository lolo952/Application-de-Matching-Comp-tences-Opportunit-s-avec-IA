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
