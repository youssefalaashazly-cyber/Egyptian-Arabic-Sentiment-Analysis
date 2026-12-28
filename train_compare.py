"""Train + compare models on dataset/train_1400.csv, val_1400.csv, test_1400.csv.

Colab (Runtime > Change runtime type > T4 GPU), from the project folder:
    !pip install -q -r requirements-train.txt
    %run train_compare.py
"""
import argparse
import inspect
import shutil
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, f1_score

sys.path.insert(0, "src")
from egysent.preprocess import clean_tweet

DATA_DIR = "dataset"
DATASET_TAG = "1400"
BEST_MODEL_DIR = "saved_best_model"

LABELS = ["Negative", "Neutral", "Positive"]
L2I = {l: i for i, l in enumerate(LABELS)}
MODELS = [
    "CAMeL-Lab/bert-base-arabic-camelbert-mix",
    "UBC-NLP/MARBERTv2",
]
SEEDS = [42, 7, 123]
EPOCHS, LR, BATCH, MAXLEN = 6, 2e-5, 16, 128


def load(name, tag=DATASET_TAG):
    df = pd.read_csv(f"{DATA_DIR}/{name}_{tag}.csv", encoding="utf-8-sig")
    df["y"] = df["Sentiment"].map(L2I)
    df["processed_text"] = df["Text"].astype(str).apply(clean_tweet)
    return df


def score(df, pred):
    """Accuracy and macro-F1 overall, plus accuracy on subsets of the test set."""
    pred = np.asarray(pred)
    y = df["y"].to_numpy()
    out = {
        "acc": accuracy_score(y, pred),
        "f1": f1_score(y, pred, average="macro", labels=[0, 1, 2]),
    }
    subsets = {
        "arabic": df["Language"] == "Arabic",
        "franco": df["Language"] == "Franco",
        "sarcasm": df["Sarcasm"] == "Yes",
        "no_sarcasm": df["Sarcasm"] == "No",
    }
    for k, mask in subsets.items():
        m = mask.to_numpy()
        out["acc_" + k] = accuracy_score(y[m], pred[m]) if m.any() else float("nan")
    return out


def baselines(tr, te):
    rows = {}
    rows["majority"] = score(te, np.full(len(te), tr["y"].mode()[0]))
    vec = TfidfVectorizer(analyzer="char_wb", ngram_range=(2, 5), sublinear_tf=True)
    clf = LogisticRegression(max_iter=2000, class_weight="balanced")
    clf.fit(vec.fit_transform(tr["processed_text"]), tr["y"])
    rows["tfidf_logreg"] = score(te, clf.predict(vec.transform(te["processed_text"])))
    return rows


def younes_zero_shot(te):
    """Pretrained 4-class model, no training. 'objective' -> Neutral; 'mixed' counts as wrong."""
    from transformers import pipeline

    clf = pipeline("text-classification",
                   model="abdElrahmanWaelYounes/egyptian-arabic-sentiment", top_k=None)
    outs = clf(te["processed_text"].tolist(), truncation=True, max_length=512, batch_size=16)
    m = {"negative": 0, "objective": 1, "positive": 2}
    pred = [m.get(max(o, key=lambda s: s["score"])["label"].lower(), -1) for o in outs]
    return score(te, pred)


def finetune(model_name, seed, tr, va, te, epochs=EPOCHS):
    import torch
    from datasets import Dataset
    from transformers import (AutoModelForSequenceClassification, AutoTokenizer,
                              DataCollatorWithPadding, Trainer, TrainingArguments, set_seed)

    set_seed(seed)
    tok = AutoTokenizer.from_pretrained(model_name)

    def prep(df):
        ds = Dataset.from_dict({"text": df["processed_text"].tolist(), "label": df["y"].tolist()})
        return ds.map(lambda b: tok(b["text"], truncation=True, max_length=MAXLEN),
                      batched=True, remove_columns=["text"])

    tr_ds, va_ds, te_ds = prep(tr), prep(va), prep(te)
    model = AutoModelForSequenceClassification.from_pretrained(
        model_name, num_labels=3, id2label=dict(enumerate(LABELS)), label2id=L2I)

    def metrics(p):
        return {"f1": f1_score(p.label_ids, p.predictions.argmax(-1), average="macro")}

    out_dir = f"out/{model_name.replace('/', '_')}_{seed}"
    args = TrainingArguments(
        output_dir=out_dir, num_train_epochs=epochs, learning_rate=LR,
        per_device_train_batch_size=BATCH, per_device_eval_batch_size=32,
        warmup_steps=30, weight_decay=0.01,
        eval_strategy="epoch", save_strategy="epoch", save_total_limit=1,
        load_best_model_at_end=True, metric_for_best_model="f1",
        seed=seed, fp16=torch.cuda.is_available(), report_to="none", logging_strategy="no")
    tok_arg = "processing_class" if "processing_class" in inspect.signature(
        Trainer.__init__).parameters else "tokenizer"
    trainer = Trainer(model=model, args=args, train_dataset=tr_ds, eval_dataset=va_ds,
                      data_collator=DataCollatorWithPadding(tok),
                      compute_metrics=metrics, **{tok_arg: tok})
    trainer.train()
    val_metrics = trainer.evaluate(va_ds)
    val_f1 = val_metrics["eval_f1"]
    pred = trainer.predict(te_ds).predictions.argmax(-1)
    return pred, val_f1, trainer, tok, out_dir


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--tag", default=DATASET_TAG, help="Dataset tag for train/val CSVs (e.g. 1400, 5000, 10000)")
    parser.add_argument("--test-tag", default=None, help="Dataset tag for test CSV (defaults to --tag)")
    parser.add_argument("--seeds", type=int, nargs="+", default=SEEDS, help="Random seeds to run")
    parser.add_argument("--epochs", type=int, default=EPOCHS, help="Training epochs")
    parser.add_argument("--models", nargs="+", default=MODELS, help="HF model names to compare")
    cli = parser.parse_args()

    test_tag = cli.test_tag or cli.tag
    tr, va, te = load("train", cli.tag), load("val", cli.tag), load("test", test_tag)
    print(f"train({cli.tag}) {len(tr)} | val({cli.tag}) {len(va)} | test({test_tag}) {len(te)} | "
          f"test classes: {te['Sentiment'].value_counts().to_dict()}")

    rows = [{"model": k, "seed": 0, **v} for k, v in baselines(tr, te).items()]
    rows.append({"model": "younes_zero_shot", "seed": 0, **younes_zero_shot(te)})

    best_overall_val_f1 = -1.0
    best_model_info = ""

    for name in cli.models:
        for seed in cli.seeds:
            pred, val_f1, trainer, tok, out_dir = finetune(name, seed, tr, va, te, epochs=cli.epochs)
            s = score(te, pred)
            rows.append({"model": name, "seed": seed, **s})
            print(f"{name} seed {seed}: val_F1 {val_f1:.3f} | test_acc {s['acc']:.3f}  test_F1 {s['f1']:.3f}")

            if val_f1 > best_overall_val_f1:
                best_overall_val_f1 = val_f1
                best_model_info = f"{name} (seed={seed}, val_F1={val_f1:.3f}, test_acc={s['acc']:.3f})"
                if Path(BEST_MODEL_DIR).exists():
                    shutil.rmtree(BEST_MODEL_DIR)
                trainer.save_model(BEST_MODEL_DIR)
                tok.save_pretrained(BEST_MODEL_DIR)

            shutil.rmtree(out_dir, ignore_errors=True)
            if seed == cli.seeds[0]:
                te.assign(pred=[LABELS[i] for i in pred]).drop(columns=["y", "processed_text"]).to_csv(
                    f"preds_{name.replace('/', '_')}.csv", index=False, encoding="utf-8-sig")

    res = pd.DataFrame(rows)
    res.to_csv("results_all_runs.csv", index=False)
    cols = ["acc", "f1", "acc_arabic", "acc_franco", "acc_sarcasm", "acc_no_sarcasm"]
    mean = res.groupby("model")[cols].mean().round(3)
    std = res.groupby("model")[["acc", "f1"]].std().round(3).add_suffix("_std")
    summary = mean.join(std)
    summary.to_csv("results_summary.csv")
    print("\n" + "=" * 70)
    print(summary.to_string())
    print(f"\nBest model saved to '{BEST_MODEL_DIR}/': {best_model_info}")
    print("Saved results_all_runs.csv, results_summary.csv, preds_*.csv")