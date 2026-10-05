import uuid
from pathlib import Path

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import settings
from app.database import get_db
from app.dependencies import get_current_user
from app.models import Asset, AssetType, Project, ProjectStatus, Role, User
from app.schemas import AssetOut, TextAssetCreate, QualityResult, SceneResult
from app.services.quality import assess_image
from app.services.scene import classify_image
from app.utils.file_validation import (
    detect_asset_type,
    save_upload,
    verify_image,
    verify_video_header,
)

router = APIRouter(prefix="/projects/{project_id}/assets", tags=["Assets"])


def get_owned_project(project_id: int, db: Session, user: User) -> Project:
    project = db.get(Project, project_id)
    if project is None:
        raise HTTPException(status_code=404, detail="Project not found")
    if user.role == Role.COORDINATOR and project.owner_id != user.id:
        raise HTTPException(status_code=403, detail="Not your project")
    return project


@router.post("", response_model=AssetOut, status_code=status.HTTP_201_CREATED)
async def upload_file(
    project_id: int,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    project = get_owned_project(project_id, db, user)
    if project.status not in (ProjectStatus.DRAFT, ProjectStatus.REJECTED, ProjectStatus.FAILED):
        raise HTTPException(status_code=400, detail="Cannot upload files while project is processing or approved.")

    asset_type = detect_asset_type(file.filename or "")
    ext = Path(file.filename).suffix.lower()

    dest = settings.UPLOAD_DIR / str(project_id) / f"{uuid.uuid4().hex}{ext}"
    size = await save_upload(file, dest)

    if asset_type == AssetType.IMAGE:
        verify_image(dest)
    else:
        verify_video_header(dest)

    asset = Asset(
        project_id=project_id,
        asset_type=asset_type,
        original_name=file.filename,
        stored_path=str(dest),
        size_bytes=size,
    )
    db.add(asset)
    db.commit()
    db.refresh(asset)
    return asset


@router.post("/text", response_model=AssetOut, status_code=status.HTTP_201_CREATED)
def add_text(
    project_id: int,
    data: TextAssetCreate,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    get_owned_project(project_id, db, user)
    asset = Asset(
        project_id=project_id,
        asset_type=AssetType.TEXT,
        original_name=f"{data.kind.value}.txt",
        stored_path="",
        size_bytes=len(data.content.encode("utf-8")),
        text_content=data.content,
        section=data.kind,
    )
    db.add(asset)
    db.commit()
    db.refresh(asset)
    return asset


@router.get("", response_model=list[AssetOut])
def list_assets(project_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    get_owned_project(project_id, db, user)
    return db.scalars(select(Asset).where(Asset.project_id == project_id).order_by(Asset.id)).all()


@router.delete("/{asset_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_asset(
    project_id: int,
    asset_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    get_owned_project(project_id, db, user)
    asset = db.get(Asset, asset_id)
    if asset is None or asset.project_id != project_id:
        raise HTTPException(status_code=404, detail="Asset not found")
    if asset.stored_path:
        Path(asset.stored_path).unlink(missing_ok=True)
    db.delete(asset)
    db.commit()


@router.post("/{asset_id}/assess", response_model=QualityResult)
def assess_asset(
    project_id: int,
    asset_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    get_owned_project(project_id, db, user)
    asset = db.get(Asset, asset_id)
    if asset is None or asset.project_id != project_id:
        raise HTTPException(status_code=404, detail="Asset not found")
    if asset.asset_type != AssetType.IMAGE:
        raise HTTPException(status_code=400, detail="Only images can be assessed")

    scores = assess_image(Path(asset.stored_path))
    asset.quality_score = scores["final"]
    db.commit()

    return QualityResult(
        asset_id=asset.id,
        passed=scores["final"] >= settings.QUALITY_THRESHOLD,
        **scores,
    )
@router.post("/{asset_id}/classify", response_model=SceneResult)
def classify_asset(
    project_id: int,
    asset_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    get_owned_project(project_id, db, user)
    asset = db.get(Asset, asset_id)
    if asset is None or asset.project_id != project_id:
        raise HTTPException(status_code=404, detail="Asset not found")
    if asset.asset_type != AssetType.IMAGE:
        raise HTTPException(status_code=400, detail="Only images can be classified")

    result = classify_image(Path(asset.stored_path))
    low = result["confidence"] < settings.SCENE_CONFIDENCE_THRESHOLD

    asset.section = None if low else result["section"]
    asset.section_confidence = result["confidence"]
    db.commit()

    return SceneResult(
        asset_id=asset.id,
        section=asset.section,
        confidence=result["confidence"],
        all_scores=result["all_scores"],
        low_confidence=low,
    )