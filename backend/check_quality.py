from pathlib import Path
from sqlalchemy import select

from app.database import SessionLocal
from app.models import Asset, AssetType
from app.services.quality import assess_image

db = SessionLocal()
images = db.scalars(select(Asset).where(Asset.asset_type == AssetType.IMAGE)).all()

for a in images:
    scores = assess_image(Path(a.stored_path))
    print(a.id, a.original_name, scores)