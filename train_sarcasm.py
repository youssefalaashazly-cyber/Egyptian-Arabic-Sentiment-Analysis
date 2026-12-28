"""Binary sarcasm detector (Sarcasm = Yes / No), fine-tuned from MARBERTv2.

Run from the project folder (the one with dataset/ and src/):
    python train_sarcasm.py --baseline-only     # quick: only the TF-IDF baseline, no GPU
    python train_sarcasm.py                     # fine-tune MARBERTv2, 3 seeds
    python train_sarcasm.py --extra dataset/sarcasm_extra.csv   # + extra TRAIN rows (columns: Text, Sarcasm)

The number that matters is F1 / precision / recall of the *sarcastic* class.
Plain accuracy is misleading: always answering "No" already scores about 69%.
"""
import argparse
import inspect
import json
import shutil
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import precision_recall_fscore_support

DATA = Path("dataset")
BASE = "UBC-NLP/MARBERTv2"
try:
    sys.path.insert(0, "src")
    from egysent.preprocess import clean_tweet  # same cleaning as app.py
except Exception:
    clean_tweet = None


def load(path):
    df = pd.read_csv(path, encoding="utf-8-sig")
    if clean_tweet:
        text = df["Text"].map(clean_tweet)
    else:
        text = df["Clean_Text"] if "Clean_Text" in df else df["Text"]
    return pd.DataFrame({"text": text.astype(str), "y": (df["Sarcasm"] == "Yes").astype(int)})


def prf(y, pred):
    p, r, f, _ = precision_recall_fscore_support(
        y, pred, average="binary", pos_label=1, zero_division=0)
    return {"precision": p, "recall": r, "f1": f}


def best_threshold(y, prob):
    grid = np.linspace(0.1, 0.9, 33)
    scores = [prf(y, (prob >= t).astype(int))["f1"] for t in grid]
    return float(grid[int(np.argmax(scores))])


def tfidf_baseline(tr, va, te):
    vec = TfidfVectorizer(analyzer="char_wb", ngram_range=(2, 5), sublinear_tf=True)
    clf = LogisticRegression(max_iter=2000, class_weight="balanced")
    clf.fit(vec.fit_transform(tr["text"]), tr["y"])
    thr = best_threshold(va["y"], clf.predict_proba(vec.transform(va["text"]))[:, 1])
    pt = clf.predict_proba(vec.transform(te["text"]))[:, 1]
    return prf(te["y"], (pt >= thr).astype(int)), thr


def finetune(seed, tr, va, te, epochs, best):
    import torch
    from datasets import Dataset
    from transformers import (AutoModelForSequenceClassification, AutoTokenizer,
                              DataCollatorWithPadding, Trainer, TrainingArguments, set_seed)

    set_seed(seed)
    tok = AutoTokenizer.from_pretrained(BASE)

    def prep(df):
        ds = Dataset.from_dict({"text": df["text"].tolist(), "label": df["y"].tolist()})
        return ds.map(lambda b: tok(b["text"], truncation=True, max_length=128),
                      batched=True, remove_columns=["text"])

    tr_ds, va_ds, te_ds = prep(tr), prep(va), prep(te)
    model = AutoModelForSequenceClassification.from_pretrained(BASE, num_labels=2)
    pos_w = (len(tr) - tr["y"].sum()) / max(tr["y"].sum(), 1)
    weights = torch.tensor([1.0, float(pos_w)])  # sarcastic rows count more

    class WeightedTrainer(Trainer):
        def compute_loss(self, model, inputs, return_outputs=False, **kwargs):
            labels = inputs.pop("labels")
            outputs = model(**inputs)
            loss = torch.nn.functional.cross_entropy(
                outputs.logits, labels, weight=weights.to(outputs.logits.device))
            return (loss, outputs) if return_outputs else loss

    def metrics(p):
        return {"f1": prf(p.label_ids, p.predictions.argmax(-1))["f1"]}

    out_dir = f"out_sarc/seed{seed}"
    warm = ({"warmup_ratio": 0.1}
            if "warmup_ratio" in inspect.signature(TrainingArguments.__init__).parameters
            else {"warmup_steps": 0.1})
    args = TrainingArguments(
        output_dir=out_dir, num_train_epochs=epochs, learning_rate=2e-5,
        per_device_train_batch_size=16, per_device_eval_batch_size=32,
        weight_decay=0.01, **warm,
        eval_strategy="epoch", save_strategy="epoch", save_total_limit=1,
        load_best_model_at_end=True, metric_for_best_model="f1",
        seed=seed, fp16=torch.cuda.is_available(), report_to="none", logging_strategy="no")
    tok_arg = "processing_class" if "processing_class" in inspect.signature(
        Trainer.__init__).parameters else "tokenizer"
    trainer = WeightedTrainer(model=model, args=args, train_dataset=tr_ds, eval_dataset=va_ds,
                              data_collator=DataCollatorWithPadding(tok),
                              compute_metrics=metrics, **{tok_arg: tok})
    trainer.train()

    def prob(ds):
        logits = trainer.predict(ds).predictions
        e = np.exp(logits - logits.max(-1, keepdims=True))
        return (e / e.sum(-1, keepdims=True))[:, 1]

    pv, pt = prob(va_ds), prob(te_ds)
    thr = best_threshold(va["y"], pv)
    res = {"seed": seed, "thr": thr,
           **{k + "@0.5": v for k, v in prf(te["y"], (pt >= 0.5).astype(int)).items()},
           **{k + "@tuned": v for k, v in prf(te["y"], (pt >= thr).astype(int)).items()}}
    val_f1 = prf(va["y"], (pv >= thr).astype(int))["f1"]
    if val_f1 > best["val"]:  # keep the best model by VALIDATION score
        best["val"] = val_f1
        trainer.save_model("saved_sarcasm_model")
        tok.save_pretrained("saved_sarcasm_model")
        Path("saved_sarcasm_model/threshold.json").write_text(json.dumps({"threshold": thr}))
    shutil.rmtree(out_dir, ignore_errors=True)
    return res


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--extra", help="optional CSV with extra TRAIN rows (Text, Sarcasm)")
    ap.add_argument("--seeds", default="42,7,123")
    ap.add_argument("--epochs", type=int, default=6)
    ap.add_argument("--baseline-only", action="store_true")
    a = ap.parse_args()

    tr, va, te = (load(DATA / f"{n}_1400.csv") for n in ("train", "val", "test"))
    if a.extra:
        tr = pd.concat([tr, load(a.extra)], ignore_index=True)
    print(f"train {len(tr)} ({tr['y'].mean():.0%} sarcastic) | val {len(va)} | "
          f"test {len(te)} ({te['y'].sum()} sarcastic)")
    print("always 'No' (never sarcastic): F1 = 0.000")
    b, thr = tfidf_baseline(tr, va, te)
    print(f"TF-IDF baseline (threshold {thr:.2f}): " + "  ".join(f"{k} {v:.3f}" for k, v in b.items()))
    if a.baseline_only:
        sys.exit()

    best, rows = {"val": -1.0}, []
    for s in [int(x) for x in a.seeds.split(",")]:
        r = finetune(s, tr, va, te, a.epochs, best)
        rows.append(r)
        print(f"seed {s}: tuned thr {r['thr']:.2f} -> P {r['precision@tuned']:.3f} "
              f"R {r['recall@tuned']:.3f} F1 {r['f1@tuned']:.3f} | at 0.5: F1 {r['f1@0.5']:.3f}")
    res = pd.DataFrame(rows)
    res.to_csv("results_sarcasm.csv", index=False)
    print("\nmean +- std over seeds (test set, sarcastic class):")
    for col in ("precision@tuned", "recall@tuned", "f1@tuned", "f1@0.5"):
        print(f"  {col}: {res[col].mean():.3f} +- {res[col].std():.3f}")
    print("\nBest-by-validation model saved in saved_sarcasm_model/ (with threshold.json).")
