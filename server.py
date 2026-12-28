"""Small web server for the sentiment demo.

Run from the project folder (the one that contains app.py and src/):
    uvicorn server:app

Then open http://localhost:8000

It loads the same model as app.py (./saved_best_model if it exists, otherwise the
Hugging Face model, or MODEL_ID if set) and uses the same clean_tweet() preprocessing.
"""

import json
import os
import sys
from pathlib import Path

import torch
from fastapi import FastAPI, Header, HTTPException
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from transformers import AutoModelForSequenceClassification, AutoTokenizer

ROOT_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT_DIR / "src"))
from egysent.preprocess import clean_tweet  # noqa: E402
import db  # noqa: E402
from auth_api import record_analysis, router as auth_router  # noqa: E402

LOCAL_MODEL_DIR = ROOT_DIR / "saved_best_model"
SARCASM_MODEL_DIR = ROOT_DIR / "saved_sarcasm_model"
DEFAULT_MODEL = (
    str(LOCAL_MODEL_DIR)
    if LOCAL_MODEL_DIR.exists()
    else "shazly1/egyptian-arabic-sentiment-marbertv2"
)
MODEL_SOURCE = os.getenv("MODEL_ID", DEFAULT_MODEL)
MAX_CHARS = 1000

# The model is loaded once, when the server starts.
tokenizer = AutoTokenizer.from_pretrained(MODEL_SOURCE)
model = AutoModelForSequenceClassification.from_pretrained(MODEL_SOURCE)
model.eval()

# Optional binary sarcasm detector (loaded only if saved_sarcasm_model/ exists).
sarcasm_tokenizer = None
sarcasm_model = None
sarcasm_threshold = 0.55
if SARCASM_MODEL_DIR.exists():
    sarcasm_tokenizer = AutoTokenizer.from_pretrained(str(SARCASM_MODEL_DIR))
    sarcasm_model = AutoModelForSequenceClassification.from_pretrained(str(SARCASM_MODEL_DIR))
    sarcasm_model.eval()
    thr_file = SARCASM_MODEL_DIR / "threshold.json"
    if thr_file.exists():
        try:
            sarcasm_threshold = float(json.loads(thr_file.read_text(encoding="utf-8"))["threshold"])
        except Exception:
            pass

db.init_db()

app = FastAPI(title="Egyptian Arabic Sentiment")
app.include_router(auth_router)


class AnalyzeRequest(BaseModel):
    text: str


@app.get("/api/health")
def health():
    return {
        "status": "ok",
        "model": MODEL_SOURCE,
        "sarcasm_model": str(SARCASM_MODEL_DIR) if sarcasm_model is not None else None,
        "sarcasm_threshold": sarcasm_threshold if sarcasm_model is not None else None,
    }


@app.post("/api/analyze")
def analyze(request: AnalyzeRequest, authorization: str | None = Header(default=None)):
    text = request.text.strip()
    if not text:
        raise HTTPException(status_code=400, detail="اكتب جملة الأول.")
    if len(text) > MAX_CHARS:
        raise HTTPException(status_code=400, detail=f"النص طويل. الحد الأقصى {MAX_CHARS} حرف.")

    cleaned = clean_tweet(text)
    if not cleaned:
        raise HTTPException(status_code=400, detail="النص مفيهوش كلمات يقدر الموديل يحللها.")

    inputs = tokenizer(cleaned, return_tensors="pt", truncation=True, max_length=128)
    with torch.no_grad():
        probs = torch.softmax(model(**inputs).logits, dim=-1)[0]

    id2label = model.config.id2label
    pred_id = int(probs.argmax().item())
    label = id2label[pred_id]
    scores = {id2label[i]: float(probs[i]) for i in range(len(probs))}

    is_sarcastic = False
    sarcasm_score = 0.0
    sarcasm_flipped = False
    if sarcasm_model is not None and sarcasm_tokenizer is not None:
        s_inputs = sarcasm_tokenizer(cleaned, return_tensors="pt", truncation=True, max_length=128)
        with torch.no_grad():
            s_probs = torch.softmax(sarcasm_model(**s_inputs).logits, dim=-1)[0]
        sarcasm_score = float(s_probs[1])
        is_sarcastic = sarcasm_score >= sarcasm_threshold
        if is_sarcastic and label == "Positive":
            # Flip Positive -> Negative so both label and 3D face reflect sarcasm.
            pos_val = scores.get("Positive", 0.0)
            neg_val = scores.get("Negative", 0.0)
            scores["Negative"] = pos_val
            scores["Positive"] = neg_val
            label = "Negative"
            sarcasm_flipped = True

    result = {
        "label": label,
        "cleaned_text": cleaned,
        "scores": scores,
        "sarcasm": is_sarcastic,
        "sarcasm_score": sarcasm_score,
        "sarcasm_flipped": sarcasm_flipped,
    }
    record_analysis(authorization, text, result)  # only if the user is signed in and history is on
    return result


# Must come last, so the /api routes above are matched first.
class FreshStaticFiles(StaticFiles):
    """Static files that the browser re-checks on every load (so edits show up right away)."""

    async def get_response(self, path, scope):
        response = await super().get_response(path, scope)
        response.headers["Cache-Control"] = "no-cache"
        return response


app.mount("/", FreshStaticFiles(directory=ROOT_DIR / "web", html=True), name="web")
