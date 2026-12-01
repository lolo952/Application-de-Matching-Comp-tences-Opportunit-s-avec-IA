"""API FastAPI : POST /match renvoie les meilleures offres pour un CV.

Lancer (depuis la racine du projet) :
    uvicorn api:app --app-dir src --reload
Interface : http://127.0.0.1:8000/   |   Documentation : http://127.0.0.1:8000/docs
"""
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Dict, List, Optional

from fastapi import FastAPI
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from cv_parser import analyze_cv
from engine import Engine

state = {}

# Résultats de l'évaluation (src/05_hybrid_eval.py) : 30 CV, 299 paires CV-offre notées de 0 à 2
EVALUATION = {
    "nb_cv": 30,
    "nb_paires": 299,
    "ndcg": {
        "Score hybride (alpha 0,1)": 0.693,
        "Similarité sémantique seule": 0.679,
        "Compétences seules": 0.614,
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


class CVTextIn(BaseModel):
    text: str = Field(..., min_length=20, max_length=20000, examples=["Développeur web à Rabat. Python, SQL, React."])


class CVAnalysis(BaseModel):
    skills: List[str]
    city: Optional[str]
    experience: str


@app.get("/", include_in_schema=False)
def home():
    return FileResponse(Path(__file__).parent / "static" / "index.html")


@app.get("/health")
def health():
    return {"status": "ok", "jobs": len(state["engine"].jobs)}


@app.post("/match", response_model=List[JobOut])
def match(cv: CVIn):
    return state["engine"].recommend(cv.model_dump(), k=cv.k)


@app.post("/analyze-cv", response_model=CVAnalysis)
def analyze(cv: CVTextIn):
    """Détecte compétences, ville et expérience dans le texte d'un CV."""
    return analyze_cv(cv.text)


class StatsOut(BaseModel):
    jobs: int
    cities: Dict[str, int]
    work_types: Dict[str, int]
    evaluation: dict


@app.get("/stats", response_model=StatsOut)
def stats():
    """Chiffres du tableau de bord : offres par ville et par contrat, qualité mesurée du classement."""
    jobs = state["engine"].jobs
    return {
        "jobs": len(jobs),
        "cities": {str(k): int(v) for k, v in jobs["city"].value_counts().items()},
        "work_types": {str(k): int(v) for k, v in jobs["work_type"].value_counts().items()},
        "evaluation": EVALUATION,
    }
