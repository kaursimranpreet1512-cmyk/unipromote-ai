from datetime import datetime
from pydantic import BaseModel, EmailStr, Field

from app.models.user import Role
from app.models.project import ProjectStatus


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