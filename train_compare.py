"""Train + compare models on dataset/train_400.csv, val_400.csv, test_400.csv.

Colab (Runtime > Change runtime type > T4 GPU), from the project folder:
    !pip install -q transformers datasets accelerate scikit-learn
    %run train_compare.py

Rows produced: majority baseline, TF-IDF + logistic regression, the pretrained
Younes model (no training), and fine-tuned XLM-R / multilingual BERT (3 seeds each).
Needs columns: Text, Sentiment (Negative/Neutral/Positive), Sarcasm (Yes/No), Language.
"""
import inspect
import shutil

import numpy as np
import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, f1_score

DATA_DIR = "dataset"
LABELS = ["Negative", "Neutral", "Positive"]
L2I = {l: i for i, l in enumerate(LABELS)}
MODELS = ["xlm-roberta-base", "bert-base-multilingual-cased"]
SEEDS = [1, 2, 3]
EPOCHS, LR, BATCH, MAXLEN = 10, 2e-5, 16, 96


def load(name):
    df = pd.read_csv(f"{DATA_DIR}/{name}_400.csv", encoding="utf-8-sig")
    df["y"] = df["Sentiment"].map(L2I)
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
    clf.fit(vec.fit_transform(tr["Text"]), tr["y"])
    rows["tfidf_logreg"] = score(te, clf.predict(vec.transform(te["Text"])))
    return rows


def younes_zero_shot(te):
    """Pretrained 4-class model, no training. 'objective' -> Neutral; 'mixed' counts as wrong.
    It has no sarcasm class, so acc_sarcasm = sentiment accuracy on the sarcastic rows
    (gold = the intended meaning, so a model reading the literal words is expected to score low)."""
    from transformers import pipeline

    clf = pipeline("text-classification",
                   model="abdElrahmanWaelYounes/egyptian-arabic-sentiment", top_k=None)
    outs = clf(te["Text"].tolist(), truncation=True, max_length=512, batch_size=16)
    m = {"negative": 0, "objective": 1, "positive": 2}
    pred = [m.get(max(o, key=lambda s: s["score"])["label"].lower(), -1) for o in outs]
    return score(te, pred)


def finetune(model_name, seed, tr, va, te):
    import torch
    from datasets import Dataset
    from transformers import (AutoModelForSequenceClassification, AutoTokenizer,
                              DataCollatorWithPadding, Trainer, TrainingArguments, set_seed)

    set_seed(seed)
    tok = AutoTokenizer.from_pretrained(model_name)

    def prep(df):
        ds = Dataset.from_dict({"text": df["Text"].tolist(), "label": df["y"].tolist()})
        return ds.map(lambda b: tok(b["text"], truncation=True, max_length=MAXLEN),
                      batched=True, remove_columns=["text"])

    tr_ds, va_ds, te_ds = prep(tr), prep(va), prep(te)
    model = AutoModelForSequenceClassification.from_pretrained(
        model_name, num_labels=3, id2label=dict(enumerate(LABELS)), label2id=L2I)

    def metrics(p):
        return {"f1": f1_score(p.label_ids, p.predictions.argmax(-1), average="macro")}

    out_dir = f"out/{model_name.replace('/', '_')}_{seed}"
    args = TrainingArguments(
        output_dir=out_dir, num_train_epochs=EPOCHS, learning_rate=LR,
        per_device_train_batch_size=BATCH, per_device_eval_batch_size=32,
        warmup_ratio=0.1, weight_decay=0.01,
        eval_strategy="epoch", save_strategy="epoch", save_total_limit=1,
        load_best_model_at_end=True, metric_for_best_model="f1",
        seed=seed, fp16=torch.cuda.is_available(), report_to="none", logging_strategy="no")
    # newer transformers call this argument processing_class, older ones tokenizer
    tok_arg = "processing_class" if "processing_class" in inspect.signature(
        Trainer.__init__).parameters else "tokenizer"
    trainer = Trainer(model=model, args=args, train_dataset=tr_ds, eval_dataset=va_ds,
                      data_collator=DataCollatorWithPadding(tok),
                      compute_metrics=metrics, **{tok_arg: tok})
    trainer.train()
    pred = trainer.predict(te_ds).predictions.argmax(-1)
    shutil.rmtree(out_dir, ignore_errors=True)
    return pred


if __name__ == "__main__":
    tr, va, te = load("train"), load("val"), load("test")
    print(f"train {len(tr)} | val {len(va)} | test {len(te)} | "
          f"test classes: {te['Sentiment'].value_counts().to_dict()}")

    rows = [{"model": k, "seed": 0, **v} for k, v in baselines(tr, te).items()]
    rows.append({"model": "younes_zero_shot", "seed": 0, **younes_zero_shot(te)})

    for name in MODELS:
        for seed in SEEDS:
            pred = finetune(name, seed, tr, va, te)
            s = score(te, pred)
            rows.append({"model": name, "seed": seed, **s})
            print(f"{name} seed {seed}: acc {s['acc']:.3f}  macro-F1 {s['f1']:.3f}")
            if seed == SEEDS[0]:  # keep one set of predictions for error analysis
                te.assign(pred=[LABELS[i] for i in pred]).drop(columns="y").to_csv(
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
    print("\nSaved results_all_runs.csv, results_summary.csv, preds_*.csv")
