from pathlib import Path

import cv2
import numpy as np
import torch
from PIL import Image
from transformers import CLIPModel, CLIPProcessor

MODEL_NAME = "openai/clip-vit-base-patch32"

_model = None
_processor = None

POSITIVE_PROMPTS = [
    "a professional, high quality, sharp photograph",
    "a beautiful, well composed, well lit photo",
]
NEGATIVE_PROMPTS = [
    "a blurry, low quality, out of focus photo",
    "a dark, poorly lit, badly composed photo",
]


def _load_clip():
    """CLIP ko sirf pehli baar load karta hai (lazy loading)."""
    global _model, _processor
    if _model is None:
        _model = CLIPModel.from_pretrained(MODEL_NAME).eval()
        _processor = CLIPProcessor.from_pretrained(MODEL_NAME)
    return _model, _processor


def sharpness_score(image_path: Path) -> float:
    """Laplacian variance se sharpness. Output 0 se 1 ke beech."""
    img = cv2.imread(str(image_path), cv2.IMREAD_GRAYSCALE)
    if img is None:
        raise ValueError("Image could not be read")
    img = cv2.resize(img, (512, 512))
    variance = cv2.Laplacian(img, cv2.CV_64F).var()
    return float(min(np.log1p(variance) / np.log1p(2000), 1.0))


@torch.no_grad()
def clip_quality_score(image_path: Path) -> float:
    """CLIP zero-shot: positive prompts vs negative prompts. Output 0 se 1."""
    model, processor = _load_clip()
    image = Image.open(image_path).convert("RGB")
    prompts = POSITIVE_PROMPTS + NEGATIVE_PROMPTS
    inputs = processor(text=prompts, images=image, return_tensors="pt", padding=True)
    outputs = model(**inputs)
    probs = outputs.logits_per_image.softmax(dim=1)[0]
    n = len(POSITIVE_PROMPTS)
    return float(probs[:n].sum())


def brightness_ok(image_path: Path) -> bool:
    """Bahut dark ya bahut bright image ko pakadta hai."""
    img = cv2.imread(str(image_path), cv2.IMREAD_GRAYSCALE)
    if img is None:
        return False
    mean = float(np.mean(img))
    return 40 <= mean <= 220


def assess_image(image_path: Path) -> dict:
    """Dono scores ko milakar final quality score banata hai."""
    sharp = sharpness_score(image_path)
    clip_q = clip_quality_score(image_path)
    final = 0.4 * sharp + 0.6 * clip_q
    if not brightness_ok(image_path):
        final *= 0.7  # dark/overexposed image ka score kam
    return {
        "sharpness": round(sharp, 4),
        "clip_quality": round(clip_q, 4),
        "final": round(final, 4),
    }