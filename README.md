# JobMatch : classement d'offres d'emploi selon un CV

Projet PFA n°29, « Application de Matching Compétences-Opportunités avec IA » : Marwa Ouabaid et Leila Souiri.

À partir du texte d'un CV (en français), l'application détecte les compétences et la ville, puis classe les offres d'emploi (en anglais) les plus proches du profil. Le classement combine le **sens du texte** (modèle d'IA multilingue) et les **compétences en commun**, et chaque offre est accompagnée d'une explication.

Documents du projet : cahier des charges (`Cahier_des_charges_Matching_Competences_Opportunites.md` et `.pdf`), compte rendu d'avancement (`docs/`).

```
CSV bruts -> nettoyage (01) -> fichiers parquet -> extraction de compétences (04)

CV (texte) -> /analyze-cv -> compétences + ville + expérience
Profil -> /match -> filtre dur (ville ou mobilité, contrat) -> similarité sémantique (seuil 0,35)
       -> score hybride : 90 % sens + 10 % compétences -> offres classées + explication
```

## Structure

| Fichier | Rôle |
| --- | --- |
| `src/01_prepare_morocco.py` | Nettoyage des CV et des offres, suppression des contacts et des doublons, écriture en parquet |
| `src/matching.py` | Chargement des données, similarité cosinus, filtre ville et contrat, table des contrats, seuil minimum |
| `src/skills_lexicon.py` | Dictionnaire bilingue d'environ 150 compétences et fonction `extract` |
| `src/04_extract_skills.py` | Compétences de chaque CV et de chaque offre (fichiers `*_skills.parquet`) |
| `src/cv_parser.py` | Analyse d'un CV collé en texte : compétences, ville, expérience |
| `src/engine.py` | Moteur : charge le modèle et les offres une seule fois, score hybride, compétences communes et manquantes |
| `src/categories.py` | Les 146 titres de poste rangés en 11 catégories de métier (étiquettes de l'équipe) |
| `src/classifier.py` | Classifieur de CV par catégorie de métier (k plus proches voisins sur les embeddings des offres) |
| `src/rag.py` | Assistant (RAG) : réponse à une question à partir des offres retrouvées, avec modèle de langage facultatif |
| `src/06_eval_classification.py` | Évaluation du classifieur (offres et 23 CV d'exemple) |
| `src/api.py` | API FastAPI : `/analyze-cv`, `/classify-cv`, `/match`, `/ask`, `/stats`, `/health` et page web |
| `src/static/index.html` | Interface web : tableau de bord, import du CV, résultats filtrables, favoris |
| `src/02_baseline_match.py`, `src/03_make_annotation_sheet.py`, `src/05_hybrid_eval.py` | Matching de référence, feuille d'annotation, mesure du NDCG@5 |
| `tests/` | Tests pytest (modèle d'IA remplacé par un faux : aucun téléchargement) |
| `data/exemples_cv/` | 23 CV fictifs au format texte, à charger dans l'interface |
| `Dockerfile`, `docker-compose.yml` | Lancement en conteneur |

## Installation

```
python -m venv venv
venv\Scripts\activate          # Linux et macOS : source venv/bin/activate
pip install -r requirements.txt
```

## Données

Les données ne sont **pas dans GitHub** (elles contiennent des CV) : `data/raw/` et `data/processed/` sont exclus par `.gitignore`.

1. Placer les deux fichiers bruts dans `data/raw/` : `morocco_CV_sampled_4.csv` (CV, en français) et `morocco_jobs_sampled_5.csv` (offres, en anglais). Ils proviennent d'un jeu de données publié sur Figshare (I. Khlif, 2025).
2. Préparer les données, puis extraire les compétences :

```
python src/01_prepare_morocco.py
python src/04_extract_skills.py
```

## Utilisation

**Avec Docker** (les fichiers de `data/processed/` doivent exister) :

```
docker compose up --build
```

**Sans Docker** :

```
uvicorn api:app --app-dir src
```

Ouvrir ensuite http://localhost:8000 (ou http://127.0.0.1:8000). Le premier démarrage prend environ 30 secondes : le modèle est téléchargé puis chargé une seule fois. La documentation de l'API est à l'adresse `/docs`.

Dans l'interface : *Mon CV*, charger un fichier `.txt` de `data/exemples_cv/` (ou coller un texte), cliquer sur *Analyser le CV*, vérifier le profil et les contrats cochés, puis *Trouver des offres*. Le lien *Pourquoi ?* d'une offre indique la proximité de sens, les compétences en commun et celles que le CV n'affiche pas.

| Route | Méthode | Rôle |
| --- | --- | --- |
| `/` | GET | Page web |
| `/health` | GET | État de l'API et nombre d'offres chargées |
| `/analyze-cv` | POST | Détecte compétences, ville et expérience dans le texte d'un CV |
| `/classify-cv` | POST | Catégories de métier les plus probables pour un CV (les 3 meilleures, avec leur probabilité) |
| `/ask` | POST | Assistant (RAG) : répond à une question à partir des offres les plus proches. Corps : `question` (3 à 500 caractères) ; `cv_text`, `city`, `contracts`, `mobility` et `k` (1 à 5) facultatifs. Renvoie la réponse, le mode (`extractif` ou `llm`) et les offres utilisées |
| `/match` | POST | Classe les offres pour un profil (compétences, ville et contrats obligatoires ; mobilité, expérience et `k` de 1 à 20 facultatifs) |
| `/stats` | GET | Offres par ville et par contrat, résultats de l'évaluation |

## Classification du métier et assistant (RAG)

**Classification.** Chaque offre reçoit une catégorie de métier (11 au total, voir `src/categories.py`) d'après son titre. Un CV prend les catégories de ses 15 offres les plus proches, pondérées par la similarité : c'est un classifieur k plus proches voisins, sans entraînement lourd. Il s'affiche dans la page « Mon CV » et ne change pas le classement des offres. Les étiquettes ont été faites à la main à partir des titres : elles sont à relire par l'équipe. Pour mesurer la qualité : `python src/06_eval_classification.py`.

**Assistant (RAG).** L'utilisateur pose une question (compétences manquantes, missions, expérience, diplôme, salaire, pourquoi une offre). L'API retrouve les offres les plus proches de la question (et du CV si fourni), puis répond à partir de leurs champs. Par défaut, la réponse est construite sans modèle de langage (mode `extractif`). Pour qu'un modèle de langage rédige la réponse, définir `LLM_URL` (serveur compatible OpenAI, par exemple Ollama : `http://host.docker.internal:11434/v1/chat/completions`) et, si besoin, `LLM_MODEL`. Si le serveur ne répond pas, l'API retombe sur le mode `extractif`. Les offres utilisées sont toujours renvoyées avec la réponse.

## Évaluation

La qualité du classement est mesurée avec le NDCG@5 sur 30 CV et 299 paires CV-offre notées de 0 (autre métier) à 2 (métier et compétences correspondent). Scripts : `03_make_annotation_sheet.py` (feuille d'annotation), `05_hybrid_eval.py` (mesure).

| Méthode | NDCG@5 |
| --- | --- |
| Score hybride (poids des compétences 0,1) | 0,728 |
| Similarité sémantique seule | 0,679 |
| Compétences seules | 0,656 |
| Classement aléatoire | 0,453 |

Relever le seuil minimum de similarité au-dessus de 0,35 retire de bonnes offres (à 0,45, 16 CV sur 30 n'ont plus aucun résultat) : le seuil reste à 0,35.

## Tests

```
pip install -r requirements-dev.txt
pytest -q
```

Les tests couvrent l'extraction de compétences, l'analyse d'un CV, le filtre ville et contrat, le classement du moteur (avec un faux modèle) et les routes de l'API. Ils tournent aussi sur GitHub Actions à chaque push et à chaque Pull Request vers `main` (fichier `.github/workflows/tests.yml`).

## Réglages

| Paramètre | Où | Valeur par défaut |
| --- | --- | --- |
| Poids des compétences (`ALPHA`) | `src/engine.py` | 0,1 |
| Seuil minimum de similarité (`MIN_SCORE`) | `src/matching.py` | 0,35 |
| Modèle d'IA (`MODEL_NAME`) | `src/matching.py` | `paraphrase-multilingual-MiniLM-L12-v2` |
| Correspondance des contrats (`CONTRACT_MAP`) | `src/matching.py` | CDI = Full-Time, CDD = Contract ou Temporary, Freelance = Contract, Stage = Intern |
| Nombre d'offres (`k`) | requête `/match` | 5 (de 1 à 20) |

## Limites connues

- **Évaluation fragile** : les notes des 30 CV ont été attribuées par une IA, avec un seul annotateur, et non par des personnes. Elles doivent être validées par un humain avant de tirer des conclusions fermes. L'évaluation ne reclasse que les 10 offres candidates de chaque CV.
- **Gain du score hybride modeste** : 0,728 contre 0,679 pour la similarité seule, mesuré sur les mêmes 299 paires notées par une IA.
- **Dictionnaire de compétences incomplet** : environ 160 compétences, élargi aux métiers hors informatique (santé, droit, génie civil, logistique, finance, design…), mais pas à tous les métiers. Certains mots courants (par exemple « formation ») peuvent être détectés à tort.
- **CV PDF scannés non lus** : un PDF est lu seulement s'il contient du texte (un PDF scanné, qui n'est qu'une image, est refusé). La ville est détectée parmi 10 villes du jeu de données, et les contrats sont à cocher à la main.
- **Offres fixes** : environ 957 offres issues d'un jeu de données, sans mise à jour ni dates de clôture.
- **Latence non mesurée** : la durée d'une requête n'a pas été chronométrée.
- **Classification testée sur peu de CV** : exactitude de 0,811 par offre (k = 15) et 21 CV d'exemple sur 23 bien classés (`src/06_eval_classification.py`). Un CV hors des 11 métiers sera quand même rangé dans la catégorie la plus proche.
- **Assistant limité aux offres** : sans modèle de langage, il répond avec des phrases types en français et, pour une question libre, avec les phrases des offres les plus proches de la question ; si aucune n'est assez proche, il le dit. Il ne répond pas aux questions sans rapport avec les offres. Les extraits restent en anglais, et les offres viennent d'un jeu de données fixe (salaires et descriptions non vérifiés). La qualité de ses réponses n'a pas été mesurée.
- Aide à la décision uniquement : le score indique une proximité de profil, pas une chance d'embauche.
