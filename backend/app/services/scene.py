from pathlib import Path

import torch
from PIL import Image

from app.models import Section
from app.services.quality import _load_clip

# Har section ke liye kai descriptions (prompt ensembling, accuracy badhata hai)
SECTION_PROMPTS = {
    Section.FACILITIES: [
        "a photo of a university classroom or lecture hall",
        "a photo of a college library with books and study tables",
        "a photo of a campus building, cafeteria or hostel",
    ],
    Section.LABS: [
        "a photo of a computer lab with computers",
        "a photo of a science or engineering laboratory with equipment",
        "a photo of students working on electronics, robots or machines",
    ],
    Section.FACULTY: [
        "a portrait photo of a professor or teacher",
        "a photo of a teacher lecturing in front of a class",
        "a formal headshot of a person in professional clothes",
    ],
    Section.ACHIEVEMENTS: [
        "a photo of an award ceremony with trophies and certificates",
        "a photo of people receiving a medal or prize on stage",
        "a photo of a graduation or convocation ceremony",
    ],
    Section.STUDENT_ACTIVITIES: [
        "a photo of students at a college fest, event or cultural program",
        "a photo of students playing sports or a competition",
        "a photo of a group of students having fun on campus",
    ],
}

_text_features = None


@torch.no_grad()
def _get_text_features():
    """Prompts ke embeddings ek baar nikalta hai aur cache kar leta hai."""
    global _text_features
    if _text_features is None:
        model, processor = _load_clip()
        sections, feats = [], []
        for section, prompts in SECTION_PROMPTS.items():
            inputs = processor(text=prompts, return_tensors="pt", padding=True)
            out = model.get_text_features(**inputs)
            out = getattr(out, "pooler_output", out)  # transformers ke naye/purane version dono ke liye
            out = out / out.norm(dim=-1, keepdim=True)
            feats.append(out.mean(dim=0))  # ek section ke saare prompts ka average
            sections.append(section)
        text = torch.stack(feats)
        _text_features = (sections, text / text.norm(dim=-1, keepdim=True))
    return _text_features


@torch.no_grad()
def classify_image(image_path: Path) -> dict:
    model, processor = _load_clip()
    sections, text = _get_text_features()

    image = Image.open(image_path).convert("RGB")
    inputs = processor(images=image, return_tensors="pt")
    img = model.get_image_features(**inputs)
    img = getattr(img, "pooler_output", img)
    img = img / img.norm(dim=-1, keepdim=True)

    logits = 100.0 * img @ text.T
    probs = logits.softmax(dim=-1)[0]
    ranked = sorted(zip(sections, probs.tolist()), key=lambda x: x[1], reverse=True)

    best, conf = ranked[0]
    return {
        "section": best.value,
        "confidence": round(conf, 4),
        "all_scores": {s.value: round(p, 4) for s, p in ranked},
    }