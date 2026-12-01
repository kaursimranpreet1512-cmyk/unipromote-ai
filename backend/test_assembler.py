from pathlib import Path
from sqlalchemy import select

from app.database import SessionLocal
from app.models import Asset, AssetType, Section
from app.services.script import build_script
from app.services.video import build_video

db = SessionLocal()
assets = db.scalars(select(Asset).where(Asset.project_id == 1)).all()

photos = {}
texts = {}
for a in assets:
    if a.asset_type == AssetType.IMAGE and a.section:
        photos.setdefault(a.section.value, []).append(a.stored_path)
    elif a.asset_type == AssetType.TEXT and a.section:
        texts.setdefault(a.section, []).append(a.text_content)

print("photos:", {k: len(v) for k, v in photos.items()})
segments = build_script("CSE", texts)
out = build_video(segments, photos, Path("storage/processed/p1"), Path("storage/outputs/p1_final.mp4"))
print("done", out)