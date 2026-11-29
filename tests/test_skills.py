from skills_lexicon import extract


def test_detecte_java_et_react():
    assert {"java", "react"} <= set(extract("Java et React"))


def test_ignore_accents_et_majuscules():
    assert "react" in extract("Développeur RÉACT")


def test_pas_de_faux_positif_java_dans_javascript():
    res = extract("JavaScript")
    assert "javascript" in res
    assert "java" not in res


def test_texte_sans_competence():
    assert extract("boulangerie et patisserie") == []


def test_resultat_trie_sans_doublon():
    res = extract("python PYTHON sql python")
    assert res == sorted(set(res))
    assert {"python", "sql"} <= set(res)
