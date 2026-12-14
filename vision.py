"""Estimate street lighting from a night-time photo.

Method: zero-shot classification with CLIP (a pretrained image-text model). The photo is compared
against three text descriptions, so no training data is needed. If the model cannot be loaded the
function falls back to a simple brightness analysis.
"""
import numpy as np
from PIL import Image

PROMPTS = [
    "a photo of a brightly lit street at night with street lamps",
    "a photo of a dimly lit street at night",
    "a photo of a very dark street at night with no lights",
]
WEIGHTS = np.array([1.0, 0.5, 0.0])
_model = None


def _load():
    global _model
    if _model is None:
        from transformers import CLIPModel, CLIPProcessor

        name = "openai/clip-vit-base-patch32"
        _model = (CLIPModel.from_pretrained(name).eval(), CLIPProcessor.from_pretrained(name))
    return _model


def _luminance(img):
    g = np.asarray(img.convert("L"), dtype=float) / 255.0
    # median, so a few bright lamps do not inflate the average
    return float(np.clip(np.median(g) * 4, 0, 1))


CLASS_NAMES = ["Brightly lit street", "Dimly lit street", "Very dark street"]


def rate_lighting(file):
    """Rate street lighting in a night photo.

    Returns a dict: score (0-1, higher = better lit), label (High / Moderate / Low), method,
    probs (class name -> probability, or None in fallback mode) and confidence (top class probability).
    """
    img = Image.open(file).convert("RGB")
    probs = None
    try:
        import torch

        model, proc = _load()
        inputs = proc(text=PROMPTS, images=img, return_tensors="pt", padding=True)
        with torch.no_grad():
            p = model(**inputs).logits_per_image.softmax(dim=1)[0].numpy()
        probs = {n: float(x) for n, x in zip(CLASS_NAMES, p)}
        score = float((p * WEIGHTS).sum())
        confidence = float(p.max())
        method = "CLIP zero-shot"
    except Exception as e:  # model unavailable / offline
        score = _luminance(img)
        confidence = None
        method = f"brightness analysis (fallback: {type(e).__name__})"
    label = "High" if score >= 0.6 else ("Moderate" if score >= 0.35 else "Low")
    return {"score": score, "label": label, "method": method, "probs": probs, "confidence": confidence}
