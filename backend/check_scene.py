from pathlib import Path
from sqlalchemy import select

from app.database import SessionLocal
from app.models import Asset, AssetType
from app.services.scene import classify_image

db = SessionLocal()
for a in db.scalars(select(Asset).where(Asset.asset_type == AssetType.IMAGE)).all():
    r = classify_image(Path(a.stored_path))
    print(a.id, a.original_name, "->", r["section"], r["confidence"])