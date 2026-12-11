"""Catégories de métiers : chaque titre connu a une catégorie, les autres vont dans « Autre »."""
from categories import AUTRE, CATEGORIES, CATEGORY_BY_TITLE, category_of


def test_titres_connus():
    assert category_of("Data Scientist") == "Informatique & Données"
    assert category_of("Network Engineer") == "Réseaux & Systèmes"
    assert category_of("Paralegal") == "Juridique"
    assert category_of("Chemical Engineer") == "Ingénierie & Industrie"


def test_titre_inconnu_ou_vide():
    assert category_of("Astronaute") == AUTRE
    assert category_of(None) == AUTRE


def test_un_titre_n_a_qu_une_categorie():
    tous = [t for titres in CATEGORIES.values() for t in titres]
    assert len(tous) == len(set(tous)) == len(CATEGORY_BY_TITLE)
