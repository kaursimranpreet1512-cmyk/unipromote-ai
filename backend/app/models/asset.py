import enum
from datetime import datetime
from sqlalchemy import String, DateTime, Enum, ForeignKey, Float, Text, Integer
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


class AssetType(str, enum.Enum):
    IMAGE = "image"
    VIDEO = "video"
    TEXT = "text"


class Section(str, enum.Enum):
    OPENING = "opening"
    DEPARTMENT_INTRO = "department_introduction"
    FACILITIES = "facilities"
    LABS = "labs"
    FACULTY = "faculty"
    ACHIEVEMENTS = "achievements"
    STUDENT_ACTIVITIES = "student_activities"


class Asset(Base):
    __tablename__ = "assets"

    id: Mapped[int] = mapped_column(primary_key=True)
    project_id: Mapped[int] = mapped_column(ForeignKey("projects.id"))
    asset_type: Mapped[AssetType] = mapped_column(Enum(AssetType))
    original_name: Mapped[str] = mapped_column(String(255))
    stored_path: Mapped[str] = mapped_column(String(500))
    size_bytes: Mapped[int] = mapped_column(Integer, default=0)
    text_content: Mapped[str | None] = mapped_column(Text, nullable=True)

    # Aage ke steps mein AI modules yeh fields bharenge
    quality_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    section: Mapped[Section | None] = mapped_column(Enum(Section), nullable=True)
    section_confidence: Mapped[float | None] = mapped_column(Float, nullable=True)

    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    project = relationship("Project", back_populates="assets")