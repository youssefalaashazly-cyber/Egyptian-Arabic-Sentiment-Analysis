"""Gradio demo: type Egyptian Arabic or Franco-Arabic text, see the sentiment and confidence.

Loads the local fine-tuned mBERT model from ./saved_mbert_model if available,
or falls back to MODEL_ID (Hugging Face Hub or custom path).
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

import gradio as gr
from transformers import pipeline

ROOT_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT_DIR / "src"))
from egysent.preprocess import clean_tweet  # noqa: E402

LOCAL_MODEL_DIR = ROOT_DIR / "saved_mbert_model"
DEFAULT_MODEL = (
    str(LOCAL_MODEL_DIR)
    if LOCAL_MODEL_DIR.exists()
    else "bert-base-multilingual-cased"
)
MODEL_ID = os.getenv("MODEL_ID", DEFAULT_MODEL)

DISPLAY = {
    "Positive": "Positive 😊",
    "Negative": "Negative 😠",
    "Neutral": "Neutral 😐",
    "positive": "Positive 😊",
    "negative": "Negative 😠",
    "neutral": "Neutral 😐",
}

classifier = pipeline(
    "text-classification", model=MODEL_ID, tokenizer=MODEL_ID, top_k=None
)


def predict(text: str) -> dict[str, float]:
  text = (text or "").strip()
  if not text:
    return {}
  cleaned = clean_tweet(text)
  if not cleaned:
    return {}
  scores = classifier(cleaned)
  scores = scores[0] if scores and isinstance(scores[0], list) else scores
  return {DISPLAY.get(s["label"], s["label"]): float(s["score"]) for s in scores}


demo = gr.Interface(
    fn=predict,
    inputs=gr.Textbox(
        label="Text (Egyptian Arabic / Franco-Arabic)",
        lines=3,
        placeholder="اكتب جملة بالمصري أو الفرانكو... e.g. el service to7fa gedan",
    ),
    outputs=gr.Label(label="Sentiment", num_top_classes=3),
    title="Egyptian Arabic & Franco Sentiment Analysis",
    description=(
        "mBERT (bert-base-multilingual-cased) fine-tuned on 400 Egyptian Arabic"
        " & Franco reviews across 4 domains. Classes: Positive, Negative,"
        " Neutral (Test macro-F1 ≈ 0.541 across 3 seeds)."
    ),
    examples=[
        ["الخدمة ممتازة والناس ذوق جداً"],
        ["el service to7fa w el team mo7taram gedan"],
        ["الأسعار مبالغ فيها جداً على جودة أقل من العادية"],
        ["الجهاز بيجي معاه شاحن وجراب وضمان سنة"],
        ["أكتر حاجة عجبتني في المطعم إن الأكل جه بارد والبيبسي سخن"],
    ],
    flagging_mode="never",
)

if __name__ == "__main__":
  demo.launch()