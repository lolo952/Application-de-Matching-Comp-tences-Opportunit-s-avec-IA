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


def test_dictionnaire_elargi_aux_metiers_hors_informatique():
    assert {"soins infirmiers", "premiers secours"} <= set(extract("Infirmière : soins aux patients, premiers secours"))
    assert {"droit", "redaction juridique", "conformite"} <= set(extract("Juriste en droit des affaires, rédaction de contrats, conformité"))
    assert {"genie civil", "qualite"} <= set(extract("Ingénieur génie civil, calcul de structures, ISO 9001"))
    assert {"gestion de stock", "planification", "transport"} <= set(extract("Gestion des stocks, planification, transport logistique"))
    assert "design d'interieur" in extract("Architecte d'intérieur, space planning, SketchUp")
    assert "pedagogie" in extract("Enseignante : gestion de classe et pédagogie")


def test_dictionnaire_elargi_sans_faux_positif():
    assert extract("boulangerie et patisserie") == []
    assert "droit" not in extract("travailler dans le bon droit chemin")  # « droit » seul n'est pas une compétence


def test_secteur_r_et_d_n_est_pas_une_competence():
    # « R&D » et « Recherche et développement » sont des secteurs cochés dans les CV, pas des compétences
    assert "recherche scientifique" not in extract("Informatique, nouvelles technologies R&D, gestion de projets")
    assert "recherche scientifique" not in extract("secteurs d'activité : Recherche et développement")


def test_counseling_n_est_pas_de_la_psychologie():
    # dans les offres juridiques, « counseling » veut dire conseil au client
    assert "psychologie" not in extract("Provide legal counseling to clients in family law")
    assert "psychologie" in extract("Psychologist with a degree in clinical psychology")
