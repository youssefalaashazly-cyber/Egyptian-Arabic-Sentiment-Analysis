"""Check the saved model: label order, clear sentences, and errors on the test set.

Run from the project folder (the one that contains saved_best_model/ and dataset/):
    python check_saved_model.py
Change MODEL_DIR below if your model folder has a different name or location.
"""
import sys
from pathlib import Path

import pandas as pd
from transformers import pipeline

ROOT_DIR = Path(__file__).resolve().parent
MODEL_DIR = str(ROOT_DIR / "saved_best_model")
TEST_CSV = str(ROOT_DIR / "dataset" / "test_1400.csv")
ORDER = ["Negative", "Neutral", "Positive"]  # label order used in train_compare.py

try:
    sys.path.insert(0, str(ROOT_DIR / "src"))
    from egysent.preprocess import clean_tweet
except Exception:
    clean_tweet = None
    print("clean_tweet not found: checking without cleaning only\n")

clf = pipeline("text-classification", model=MODEL_DIR, top_k=None)
print("id2label stored in the model:", clf.model.config.id2label)


def label_name(label):
    l = label.lower()
    if l.startswith("label_"):  # generic names: assume the training order above
        return ORDER[int(l.split("_")[1])]
    return l.capitalize()


def predict(texts, clean=None):
    if clean:
        texts = [clean(t) for t in texts]
    outs = clf(texts, truncation=True, max_length=128, batch_size=16)
    return [label_name(max(o, key=lambda s: s["score"])["label"]) for o in outs]


modes = [("raw", None)] + ([("cleaned", clean_tweet)] if clean_tweet else [])

# 1) Clear sentences: if these flip, suspect label order or cleaning, not the data size
CLEAR = [
    ("الأكل تحفة والخدمة سريعة جداً", "Positive"),
    ("الخدمة زبالة والأكل بارد", "Negative"),
    ("el akl ta7fa gdn", "Positive"),
    ("el khedma zebala", "Negative"),
]
for mode, fn in modes:
    print(f"\n=== clear sentences ({mode}) ===")
    preds = predict([t for t, _ in CLEAR], fn)
    for (t, gold), p in zip(CLEAR, preds):
        print(f"{'OK ' if p == gold else 'BAD'} {t} -> {p} (expected {gold})")

# 2) Test set: accuracy and Positive<->Negative flips
te = pd.read_csv(TEST_CSV, encoding="utf-8-sig")
for mode, fn in modes:
    te["pred"] = predict(te["Text"].tolist(), fn)
    acc = (te["pred"] == te["Sentiment"]).mean()
    flips = te[((te["Sentiment"] == "Positive") & (te["pred"] == "Negative"))
               | ((te["Sentiment"] == "Negative") & (te["pred"] == "Positive"))]
    print(f"\n=== test set ({mode}) ===")
    print(f"accuracy {acc:.3f} on {len(te)} rows | Positive<->Negative flips: {len(flips)}")
    if len(flips):
        print(f"  of the flips: {(flips['Sarcasm'] == 'Yes').sum()} sarcastic, "
              f"{(flips['Language'] == 'Franco').sum()} Franco")
        print(flips[["Text", "Sentiment", "pred", "Sarcasm", "Language"]].to_string())
    te.to_csv(f"saved_model_preds_{mode}.csv", index=False, encoding="utf-8-sig")
print("\nSaved saved_model_preds_*.csv")
