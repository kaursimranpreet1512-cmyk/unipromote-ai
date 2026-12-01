from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from fastapi import BackgroundTasks
from fastapi.responses import FileResponse
from app.models import ProjectStatus
from app.services.pipeline import run_pipeline, video_path_for

from app.database import get_db
from app.dependencies import get_current_user
from app.models import Project, User, Role
from app.schemas import ProjectCreate, ProjectOut

router = APIRouter(prefix="/projects", tags=["Projects"])


@router.post("", response_model=ProjectOut, status_code=status.HTTP_201_CREATED)
def create_project(
    data: ProjectCreate,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    project = Project(
        title=data.title,
        department_type=data.department_type.upper(),
        description=data.description,
        owner_id=user.id,
    )
    db.add(project)
    db.commit()
    db.refresh(project)
    return project


@router.get("", response_model=list[ProjectOut])
def list_projects(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    query = select(Project).order_by(Project.created_at.desc())
    if user.role == Role.COORDINATOR:  # coordinator sirf apne projects dekhta hai
        query = query.where(Project.owner_id == user.id)
    return db.scalars(query).all()


@router.get("/{project_id}", response_model=ProjectOut)
def get_project(project_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    project = db.get(Project, project_id)
    if project is None:
        raise HTTPException(status_code=404, detail="Project not found")
    if user.role == Role.COORDINATOR and project.owner_id != user.id:
        raise HTTPException(status_code=403, detail="Not your project")
    return project

def _get_project_for_user(project_id: int, db: Session, user: User) -> Project:
    project = db.get(Project, project_id)
    if project is None:
        raise HTTPException(status_code=404, detail="Project not found")
    if user.role == Role.COORDINATOR and project.owner_id != user.id:
        raise HTTPException(status_code=403, detail="Not your project")
    return project


@router.post("/{project_id}/generate", status_code=status.HTTP_202_ACCEPTED)
def generate_video(
    project_id: int,
    background: BackgroundTasks,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    project = _get_project_for_user(project_id, db, user)
    if project.status == ProjectStatus.PROCESSING:
        raise HTTPException(status_code=400, detail="Already processing")
    project.status = ProjectStatus.PROCESSING
    db.commit()
    background.add_task(run_pipeline, project_id)
    return {"message": "Generation started", "status": "processing"}


@router.get("/{project_id}/status")
def project_status(project_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    project = _get_project_for_user(project_id, db, user)
    return {"project_id": project.id, "status": project.status.value}


@router.get("/{project_id}/video")
def download_video(project_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    _get_project_for_user(project_id, db, user)
    path = video_path_for(project_id)
    if not path.exists():
        raise HTTPException(status_code=404, detail="Video not generated yet")
    return FileResponse(path, media_type="video/mp4", filename=f"project_{project_id}.mp4")

@router.post("/{project_id}/approve")
def approve_video(project_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    project = _get_project_for_user(project_id, db, user)
    if project.status != ProjectStatus.IN_REVIEW:
        raise HTTPException(status_code=400, detail="Only videos in review can be approved")
    project.status = ProjectStatus.APPROVED
    db.commit()
    return {"status": "approved"}


@router.post("/{project_id}/reject")
def reject_video(project_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    project = _get_project_for_user(project_id, db, user)
    if project.status != ProjectStatus.IN_REVIEW:
        raise HTTPException(status_code=400, detail="Only videos in review can be rejected")
    project.status = ProjectStatus.REJECTED
    db.commit()
    return {"status": "rejected"}