import numpy as np
import pandas as pd

from matching import allowed_mask, rank

JOBS = pd.DataFrame({
    "job_id": ["a", "b", "c", "d", "e"],
    "title": ["T1", "T2", "T3", "T4", "T5"],
    "role": ["R1", "R2", "R3", "R4", "R5"],
    "city": ["Rabat", "Rabat", "Tanger", "Casablanca", "Rabat"],
    "work_type": ["Full-Time", "Intern", "Contract", "Full-Time", "Temporary"],
    "skills": [""] * 5,
})


def profil(city, contracts, mobility=()):
    return {"city": city, "contracts": list(contracts), "mobility": list(mobility)}


def test_filtre_stage_garde_seulement_intern():
    assert list(np.where(allowed_mask(profil("Rabat", ["Stage"]), JOBS))[0]) == [1]


def test_filtre_cdi_garde_seulement_full_time():
    assert list(np.where(allowed_mask(profil("Rabat", ["CDI"]), JOBS))[0]) == [0]


def test_mobilite_ajoute_les_villes():
    m = allowed_mask(profil("Rabat", ["CDI", "CDD", "Freelance"], ["Tanger", "Casablanca"]), JOBS)
    assert list(np.where(m)[0]) == [0, 2, 3, 4]


def test_ville_sans_offre():
    assert not allowed_mask(profil("Oujda", ["CDI", "CDD", "Stage"]), JOBS).any()


def test_aucun_contrat_aucune_offre():
    assert not allowed_mask(profil("Rabat", []), JOBS).any()


def test_rank_ordre_seuil_et_k():
    cv = pd.DataFrame([profil("Rabat", ["CDI", "CDD", "Stage"])])
    sim = np.array([[0.9, 0.2, 0.0, 0.0, 0.5]])  # offres a, b, e dans Rabat ; b sous le seuil 0,35
    res = rank(0, cv, JOBS, sim, k=5)
    assert list(res["job_id"]) == ["a", "e"]
    assert list(res["score"]) == [0.9, 0.5]
    assert len(rank(0, cv, JOBS, sim, k=1)) == 1
