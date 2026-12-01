from contextlib import asynccontextmanager
from fastapi import FastAPI, Depends
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text
from sqlalchemy.orm import Session
from pathlib import Path
from fastapi.staticfiles import StaticFiles

from app.config import settings
from app.database import Base, engine, get_db
import app.models  # noqa: F401  (B5: tables register karne ke liye)
from app.routers import auth, projects, assets   # (C7: auth router)


@asynccontextmanager
async def lifespan(app: FastAPI):
    Base.metadata.create_all(bind=engine)  # tables auto-create honge
    yield


app = FastAPI(
    title=settings.APP_NAME,
    description="AI-Powered Automated Promotional Video Generation Platform",
    version="0.1.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.ALLOWED_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router)  # (C7: auth endpoints jodo)
app.include_router(projects.router)
app.include_router(assets.router)


@app.get("/")
def root():
    return {"app": settings.APP_NAME, "docs": "/docs"}


@app.get("/health")
def health(db: Session = Depends(get_db)):
    db.execute(text("SELECT 1"))  # database connection check
    return {"status": "ok", "database": "connected"}

FRONTEND_DIR = Path(__file__).resolve().parent.parent.parent / "frontend"
if FRONTEND_DIR.exists():
    app.mount("/app", StaticFiles(directory=FRONTEND_DIR, html=True), name="frontend")