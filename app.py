import os
import sys
from pathlib import Path

import gradio as gr
import torch
from transformers import AutoModelForSequenceClassification, AutoTokenizer

ROOT_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT_DIR / "src"))
from egysent.preprocess import clean_tweet  # noqa: E402

LOCAL_MODEL_DIR = ROOT_DIR / "saved_best_model"
DEFAULT_MODEL = (
    str(LOCAL_MODEL_DIR)
    if LOCAL_MODEL_DIR.exists()
    else "shazly1/egyptian-arabic-sentiment-marbertv2"
)
MODEL_SOURCE = os.getenv("MODEL_ID", DEFAULT_MODEL)

tokenizer = AutoTokenizer.from_pretrained(MODEL_SOURCE)
model = AutoModelForSequenceClassification.from_pretrained(MODEL_SOURCE)
model.eval()

LABELS_AR = {
    "Positive": "إيجابي (Positive) 😊",
    "Negative": "سلبي (Negative) 😠",
    "Neutral": "محايد (Neutral) 😐",
}


def analyze_sentiment(text: str):
    text = (text or "").strip()
    if not text:
        return "اكتب جملة الأول...", "", {}

    cleaned = clean_tweet(text)
    if not cleaned:
        return "اكتب جملة الأول...", "", {}

    inputs = tokenizer(cleaned, return_tensors="pt", truncation=True, max_length=128)
    with torch.no_grad():
        probs = torch.softmax(model(**inputs).logits, dim=-1)[0]

    pred_id = int(probs.argmax().item())
    raw_label = model.config.id2label[pred_id]
    display_label = LABELS_AR.get(raw_label, raw_label)
    scores = {
        LABELS_AR.get(model.config.id2label[i], model.config.id2label[i]): float(probs[i])
        for i in range(len(probs))
    }
    return display_label, cleaned, scores


demo = gr.Interface(
    fn=analyze_sentiment,
    inputs=gr.Textbox(
        lines=3,
        placeholder="اكتب جملة بالمصري أو الفرانكو... مثال: el akl kan ta7fa awi",
        label="النص (عربي مصري أو فرانكو)",
    ),
    outputs=[
        gr.Textbox(label="النتيجة المتوقعة"),
        gr.Textbox(label="النص بعد المعالجة وتحويل الفرانكو"),
        gr.Label(label="نسب الثقة لكل تصنيف"),
    ],
    title="تحليل المشاعر باللهجة المصرية (MARBERTv2)",
    description="MARBERTv2 fine-tuned on 1,400 Egyptian Arabic & Franco reviews — يدعم العامية المصرية والفرانكو والسخرية بدقة 75%.",
    examples=[
        ["وحش جدا هوا"],
        ["الأكل تحفة والخدمة سريعة جداً بصراحة"],
        ["el akl kan ta7fa w el service gamda"],
        ["برافو عليكم بجد، النت فصل في نص الامتحان، خدمة عالمية!"],
    ],
    flagging_mode="never",
)

if __name__ == "__main__":
    demo.launch(share=not bool(os.getenv("SPACE_ID")))