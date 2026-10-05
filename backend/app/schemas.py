from datetime import datetime
from pydantic import BaseModel, EmailStr, Field

from app.models.user import Role
from app.models.project import ProjectStatus
from app.models.asset import AssetType, Section


class UserCreate(BaseModel):
    full_name: str = Field(min_length=2, max_length=100)
    email: EmailStr
    password: str = Field(min_length=8, max_length=72)
    role: Role = Role.COORDINATOR


class UserOut(BaseModel):
    id: int
    full_name: str
    email: EmailStr
    role: Role
    created_at: datetime

    model_config = {"from_attributes": True}


class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut


class ProjectCreate(BaseModel):
    title: str = Field(min_length=3, max_length=200)
    department_type: str = Field(min_length=2, max_length=50)
    description: str | None = Field(default=None, max_length=2000)


class ProjectOut(BaseModel):
    id: int
    title: str
    department_type: str
    description: str | None
    status: ProjectStatus
    created_at: datetime
    owner_id: int

    model_config = {"from_attributes": True}


class AssetOut(BaseModel):
    id: int
    project_id: int
    asset_type: AssetType
    original_name: str
    size_bytes: int
    text_content: str | None
    quality_score: float | None
    section: Section | None
    section_confidence: float | None
    created_at: datetime

    model_config = {"from_attributes": True}


class TextAssetCreate(BaseModel):
    kind: Section
    content: str = Field(min_length=5, max_length=10000)

class QualityResult(BaseModel):
    asset_id: int
    sharpness: float
    clip_quality: float
    final: float
    passed: bool

class SceneResult(BaseModel):
    asset_id: int
    section: Section | None
    confidence: float
    all_scores: dict[str, float]
    low_confidence: bool