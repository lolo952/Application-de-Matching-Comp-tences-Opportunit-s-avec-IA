"""API FastAPI : POST /match renvoie les meilleures offres pour un CV.

Lancer (depuis la racine du projet) :
    uvicorn api:app --app-dir src --reload
Interface : http://127.0.0.1:8000/   |   Documentation : http://127.0.0.1:8000/docs
"""
from collections import Counter
from contextlib import asynccontextmanager
import io
from pathlib import Path
from typing import Dict, List, Optional

from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from cv_parser import analyze_cv, structure_cv
from engine import Engine
from graphs import skill_network

state = {}

# Résultats de l'évaluation (src/05_hybrid_eval.py) : 30 CV, 299 paires CV-offre notées de 0 à 2
EVALUATION = {
    "nb_cv": 30,
    "nb_paires": 299,
    "ndcg": {
        "Score hybride (alpha 0,1)": 0.728,
        "Similarité sémantique seule": 0.679,
        "Compétences seules": 0.656,
        "Classement aléatoire": 0.453,
    },
}


@asynccontextmanager
async def lifespan(app):
    state["engine"] = Engine()  # chargement unique (~30 s : modèle + embeddings des offres)
    yield
    state.clear()


app = FastAPI(title="Matching Compétences-Opportunités", lifespan=lifespan)


class CVIn(BaseModel):
    skills: str = Field(..., examples=["Python SQL React"])
    experience: str = Field("", examples=["Développeur web, 2 ans"])
    desired_fields: str = Field("", examples=["Informatique"])
    city: str = Field(..., examples=["Casablanca"])
    mobility: List[str] = Field(default_factory=list, examples=[["Rabat"]])
    contracts: List[str] = Field(..., examples=[["CDI", "Stage"]])
    k: int = Field(5, ge=1, le=20)


class JobOut(BaseModel):
    job_id: str
    title: str
    role: str
    city: str
    work_type: str
    score: float
    semantic_score: float
    common_skills: List[str]
    missing_skills: List[str] = Field(default_factory=list)


class DetailIn(CVIn):
    job_id: str


class OfferIn(BaseModel):
    title: str = Field(..., min_length=2, max_length=150, examples=["Développeur Python"])
    description: str = Field(..., min_length=20, max_length=20000)
    skills: str = Field("", max_length=2000)
    city: Optional[str] = None
    work_type: Optional[str] = Field(None, examples=["Full-Time"])
    k: int = Field(10, ge=1, le=20)


class CVTextIn(BaseModel):
    text: str = Field(..., min_length=20, max_length=20000, examples=["Développeur web à Rabat. Python, SQL, React."])


class CVAnalysis(BaseModel):
    skills: List[str]
    city: Optional[str]
    experience: str
    years_experience: Optional[int] = None
    education: List[str] = Field(default_factory=list)
    languages: List[str] = Field(default_factory=list)
    completeness: int = 0


class CategoryOut(BaseModel):
    category: str
    probability: float


class CVClassification(BaseModel):
    categories: List[CategoryOut]


class AskIn(BaseModel):
    question: str = Field(..., min_length=3, max_length=500, examples=["Quelles compétences me manquent ?"])
    cv_text: str = Field("", max_length=20000)
    city: Optional[str] = None
    contracts: List[str] = Field(default_factory=list)
    mobility: List[str] = Field(default_factory=list)
    k: int = Field(3, ge=1, le=5)


class SourceOut(BaseModel):
    job_id: str
    title: str
    city: str
    work_type: str
    score: float


class AskOut(BaseModel):
    answer: str
    mode: str
    intent: str
    sources: List[SourceOut]


@app.get("/", include_in_schema=False)
def home():
    return FileResponse(Path(__file__).parent / "static" / "index.html")


@app.get("/health")
def health():
    return {"status": "ok", "jobs": len(state["engine"].jobs)}


@app.post("/match", response_model=List[JobOut])
def match(cv: CVIn):
    return state["engine"].recommend(cv.model_dump(), k=cv.k)


@app.post("/match-detail")
def match_detail(d: DetailIn):
    """Détail du matching entre le profil et une offre : score, décomposition, compétences, offres proches."""
    cv = d.model_dump(exclude={"job_id", "k"})
    try:
        return state["engine"].detail(cv, d.job_id)
    except KeyError:
        raise HTTPException(status_code=404, detail="Offre inconnue.")


@app.post("/recruiter/match")
def recruiter_match(o: OfferIn):
    """Espace recruteur : les CV les plus proches d'une offre (matching inversé)."""
    return state["engine"].recruit(o.model_dump(exclude={"k"}), k=o.k)


@app.post("/extract-pdf")
async def extract_pdf(request: Request):
    """Extrait le texte d'un CV au format PDF (le PDF est envoyé tel quel dans le corps de la requête)."""
    data = await request.body()
    if not data:
        raise HTTPException(status_code=400, detail="Fichier vide.")
    if len(data) > 5_000_000:
        raise HTTPException(status_code=413, detail="PDF trop volumineux (5 Mo maximum).")
    if not data.startswith(b"%PDF"):
        raise HTTPException(status_code=400, detail="Ce fichier n'est pas un PDF.")
    try:
        from pypdf import PdfReader
        reader = PdfReader(io.BytesIO(data))
        text = "\n".join((page.extract_text() or "") for page in reader.pages[:10]).strip()
    except ImportError:
        raise HTTPException(status_code=501, detail="Lecture PDF indisponible : installez pypdf.")
    except Exception:
        raise HTTPException(status_code=400, detail="PDF illisible.")
    if len(text) < 20:
        raise HTTPException(status_code=422, detail="Aucun texte trouvé dans ce PDF (PDF scanné ?). Collez le texte de votre CV.")
    return {"text": text}


@app.post("/analyze-cv", response_model=CVAnalysis)
def analyze(cv: CVTextIn):
    """Détecte compétences, ville et expérience dans le texte d'un CV."""
    res = analyze_cv(cv.text)
    res.update(structure_cv(cv.text))
    return res


@app.post("/classify-cv", response_model=CVClassification)
def classify_cv(cv: CVTextIn):
    """Catégories de métier les plus probables pour un CV (classifieur k plus proches voisins)."""
    return {"categories": state["engine"].classify(cv.text)}


@app.post("/ask", response_model=AskOut)
def ask(q: AskIn):
    """Assistant (RAG) : répond à une question en s'appuyant sur les offres les plus proches."""
    return state["engine"].ask(q.question, q.cv_text, q.city, q.contracts, q.mobility, q.k)


class SkillCount(BaseModel):
    skill: str
    count: int


class StatsOut(BaseModel):
    jobs: int
    cities: Dict[str, int]
    work_types: Dict[str, int]
    categories: Dict[str, int]
    top_skills: List[SkillCount]
    evaluation: dict


@app.get("/stats", response_model=StatsOut)
def stats():
    """Chiffres du tableau de bord : offres par ville, par contrat et par métier,
    compétences les plus demandées, qualité mesurée du classement."""
    e = state["engine"]
    jobs = e.jobs
    skills = Counter(s for sk in e.job_skills for s in sk)
    return {
        "jobs": len(jobs),
        "cities": {str(k): int(v) for k, v in jobs["city"].value_counts().items()},
        "work_types": {str(k): int(v) for k, v in jobs["work_type"].value_counts().items()},
        "categories": dict(Counter(e.job_cat).most_common()),
        "top_skills": [{"skill": s, "count": n} for s, n in skills.most_common(12)],
        "evaluation": EVALUATION,
    }


@app.get("/graph/skills")
def graph_skills(top: int = Query(45, ge=10, le=100), category: Optional[str] = Query(None, max_length=80)):
    """Réseau des compétences du marché : nœuds = compétences, liens = compétences demandées ensemble.

    category : limite le réseau aux offres d'une catégorie de métier (ex. « Juridique »)."""
    e = state["engine"]
    if category and category not in set(e.job_cat):
        raise HTTPException(status_code=422, detail="Catégorie de métier inconnue.")
    titles = list(e.jobs["title"]) if hasattr(e.jobs, "columns") else None
    return skill_network(e.job_skills, e.job_cat, top=top, category=category or None, titles=titles)
