from pathlib import Path

from sqlalchemy import select

from app.config import settings
from app.database import SessionLocal
from app.models import Asset, AssetType, Project, ProjectStatus, Section
from app.services.quality import assess_image
from app.services.scene import classify_image
from app.services.script import build_script
from app.services.video import build_video

GALLERY_KEY = "__gallery__"  # media with no usable section go to a "Campus Moments" gallery


def video_path_for(project_id: int) -> Path:
    return settings.OUTPUT_DIR / f"project_{project_id}.mp4"


def _kind(a) -> str:
    return str(getattr(a.asset_type, "value", a.asset_type)).lower()


def _frame_of(video_path: Path, out: Path):
    """Saves the middle frame of a video as a JPG so that CLIP can classify the clip."""
    import cv2
    cap = cv2.VideoCapture(str(video_path))
    try:
        n = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
        cap.set(cv2.CAP_PROP_POS_FRAMES, max(n // 2, 0))
        ok, frame = cap.read()
    finally:
        cap.release()
    if not ok:
        return None
    out.parent.mkdir(parents=True, exist_ok=True)
    cv2.imwrite(str(out), frame)
    return out


def _prepare_media(db, assets, work_dir: Path):
    """Scores and classifies every photo and video clip. NOTHING is thrown away."""
    ready = []
    for a in assets:
        kind = _kind(a)
        if kind not in ("image", "video"):
            continue
        path = Path(a.stored_path)
        if kind == "image":
            try:
                if a.quality_score is None:
                    a.quality_score = assess_image(path)["final"]
            except Exception as e:
                print(f"Quality check failed for {a.original_name}: {e}")
                a.quality_score = 0.0
        try:
            if a.section is None:
                src = path if kind == "image" else _frame_of(path, work_dir / "frames" / f"asset_{a.id}.jpg")
                if src is not None:
                    r = classify_image(src)
                    if r.get("section"):
                        a.section = Section(r["section"])
                        a.section_confidence = r.get("confidence")
        except Exception as e:
            print(f"Classification failed for {a.original_name}: {e}")
        ready.append(a)
    db.commit()
    return ready


def run_pipeline(project_id: int) -> None:
    db = SessionLocal()
    try:
        project = db.get(Project, project_id)
        assets = db.scalars(select(Asset).where(Asset.project_id == project_id)).all()
        work_dir = settings.PROCESSED_DIR / f"project_{project_id}"

        media, texts = {}, {}
        items = _prepare_media(db, assets, work_dir)
        clips = [a for a in items if _kind(a) == "video"]
        photos = sorted([a for a in items if _kind(a) == "image"], key=lambda x: x.quality_score or 0, reverse=True)
        # in every section: video clips first (movement), then photos from best to weakest
        for a in clips + photos:
            key = a.section.value if a.section else GALLERY_KEY
            media.setdefault(key, []).append(a.stored_path)

        for a in assets:
            if _kind(a) == "text" and a.section:
                texts.setdefault(a.section, []).append(a.text_content)

        print("Media used:", {k: len(v) for k, v in media.items()},
              "| photos:", len(photos), "| video clips:", len(clips))

        segments = build_script(project.department_type, texts)
        build_video(segments, media, work_dir, video_path_for(project_id), dept=project.department_type)

        project.status = ProjectStatus.IN_REVIEW
        db.commit()
    except Exception as e:
        import traceback
        traceback.print_exc()
        print("Pipeline failed:", e)
        db.rollback()
        project = db.get(Project, project_id)
        project.status = ProjectStatus.FAILED
        db.commit()
    finally:
        db.close()