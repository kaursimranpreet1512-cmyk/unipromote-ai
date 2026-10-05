from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    APP_NAME: str = "UniPromote AI"
    DEBUG: bool = True

    DATABASE_URL: str = f"sqlite:///{BASE_DIR / 'unipromote.db'}"

    UPLOAD_DIR: Path = BASE_DIR / "storage" / "uploads"
    PROCESSED_DIR: Path = BASE_DIR / "storage" / "processed"
    OUTPUT_DIR: Path = BASE_DIR / "storage" / "outputs"

    ALLOWED_ORIGINS: list[str] = ["http://localhost:5173"]
    MAX_UPLOAD_MB: int = 200
    QUALITY_THRESHOLD: float = 0.5
    SCENE_CONFIDENCE_THRESHOLD: float = 0.5

    SECRET_KEY: str
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60 * 8   # 8 ghante
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")


settings = Settings()

for folder in (settings.UPLOAD_DIR, settings.PROCESSED_DIR, settings.OUTPUT_DIR):
    folder.mkdir(parents=True, exist_ok=True)