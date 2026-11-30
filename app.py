import os
import sys
import gradio as gr
import torch
from transformers import AutoModelForSequenceClassification, AutoTokenizer

sys.path.insert(0, "src")
from egysent.preprocess import clean_tweet

MODEL_SOURCE = (
    "saved_best_model"
    if os.path.exists("saved_best_model")
    else "shazly1/egyptian-arabic-sentiment-marbertv2"
)

tokenizer = AutoTokenizer.from_pretrained(MODEL_SOURCE)
model = AutoModelForSequenceClassification.from_pretrained(MODEL_SOURCE)
model.eval()

LABELS_AR = {
    "Positive": "إيجابي (Positive) 😊",
    "Negative": "سلبي (Negative) 😠",
    "Neutral": "محايد (Neutral) 😐",
}


def analyze_sentiment(text: str):
    if not text or not text.strip():
        return "اكتب جملة الأول...", "", {}

    cleaned = clean_tweet(text)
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
)

if __name__ == "__main__":
    demo.launch(share=True)