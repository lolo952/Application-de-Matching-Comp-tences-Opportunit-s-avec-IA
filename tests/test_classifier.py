"""Classifieur k plus proches voisins sur des embeddings fabriqués à la main."""
import numpy as np

from classifier import classify, leave_one_out_accuracy

JOB_EMB = np.array([[1.0, 0.0], [0.9, 0.436], [0.0, 1.0], [0.1, 0.995]])
CATS = ["A", "A", "B", "B"]


def test_cv_proche_de_la_categorie_a():
    res = classify(np.array([1.0, 0.0]), JOB_EMB, CATS, k=2)
    assert res[0]["category"] == "A"
    assert res[0]["probability"] == 1.0


def test_probabilites_somment_a_un_et_sont_triees():
    res = classify(np.array([0.7, 0.7]), JOB_EMB, CATS, k=4, top=2)
    assert abs(sum(r["probability"] for r in res) - 1.0) < 0.01
    assert res[0]["probability"] >= res[1]["probability"]


def test_aucune_offre_proche_renvoie_liste_vide():
    assert classify(np.array([-1.0, -1.0]), JOB_EMB, CATS, k=2) == []


def test_k_plus_grand_que_le_nombre_d_offres():
    assert classify(np.array([1.0, 0.0]), JOB_EMB, CATS, k=50)


def test_leave_one_out():
    assert leave_one_out_accuracy(JOB_EMB, CATS, k=1) == 1.0


def test_leave_one_out_ecarte_le_meme_groupe():
    # chaque offre a un jumeau de même groupe et de même catégorie : écarté, il ne reste que l'autre catégorie
    emb = np.array([[1.0, 0.0], [1.0, 0.0], [0.0, 1.0], [0.0, 1.0]])
    cats = ["A", "A", "B", "B"]
    assert leave_one_out_accuracy(emb, cats, k=1) == 1.0
    assert leave_one_out_accuracy(emb, cats, k=1, groups=["g1", "g1", "g2", "g2"]) == 0.0
