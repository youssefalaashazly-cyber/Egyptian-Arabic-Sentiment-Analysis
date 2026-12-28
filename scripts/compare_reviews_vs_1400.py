"""Clean apples-to-apples comparison on dataset/test_1400.csv (0 overlap verified):
  1) Baseline:    MARBERTv2 trained ONLY on train_1400.csv (5 epochs, lr=2e-5)
  2) Reviews S1:  MARBERTv2 trained on train_reviews.csv (4,005 real Egyptian reviews, 4 epochs, lr=2e-5)
  3) Reviews S2:  Reviews S1 adapted gently on train_1400.csv (4 epochs, lr=1e-5)

Saves the winner (strictly by val_1400 Macro-F1) to saved_best_model/.
"""
from __future__ import annotations

import inspect
import shutil
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import torch
from datasets import Dataset
from sklearn.metrics import accuracy_score, f1_score
from transformers import (
    AutoModelForSequenceClassification,
    AutoTokenizer,
    DataCollatorWithPadding,
    Trainer,
    TrainingArguments,
    set_seed,
)

ROOT_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT_DIR / "src"))
from egysent.preprocess import clean_tweet  # noqa: E402

DATA_DIR = ROOT_DIR / "dataset"
BEST_MODEL_DIR = ROOT_DIR / "saved_best_model"
MODEL_NAME = "UBC-NLP/MARBERTv2"
LABELS = ["Negative", "Neutral", "Positive"]
L2I = {l: i for i, l in enumerate(LABELS)}
SEED = 42
MAXLEN = 128


def load(name: str, tag: str) -> pd.DataFrame:
    df = pd.read_csv(DATA_DIR / f"{name}_{tag}.csv", encoding="utf-8-sig")
    df["y"] = df["Sentiment"].map(L2I)
    df["processed_text"] = df["Text"].astype(str).apply(clean_tweet)
    return df


def score(df: pd.DataFrame, pred: np.ndarray) -> dict[str, float]:
    pred = np.asarray(pred)
    y = df["y"].to_numpy()
    out = {
        "acc": accuracy_score(y, pred),
        "f1": f1_score(y, pred, average="macro", labels=[0, 1, 2]),
    }
    for k, col, val in [
        ("arabic", "Language", "Arabic"),
        ("franco", "Language", "Franco"),
        ("sarcasm", "Sarcasm", "Yes"),
        ("no_sarcasm", "Sarcasm", "No"),
    ]:
        m = (df[col] == val).to_numpy()
        out["acc_" + k] = accuracy_score(y[m], pred[m]) if m.any() else float("nan")
    return out


def make_ds(df: pd.DataFrame, tok) -> Dataset:
    ds = Dataset.from_dict({"text": df["processed_text"].tolist(), "label": df["y"].tolist()})
    return ds.map(lambda b: tok(b["text"], truncation=True, max_length=MAXLEN), batched=True, remove_columns=["text"])


def run_exp(name: str, model_path: str, tr_df, va_df, te_df, va14_df, epochs: int, lr: float, out_dir: Path):
    set_seed(SEED)
    tok = AutoTokenizer.from_pretrained(model_path)
    model = AutoModelForSequenceClassification.from_pretrained(
        model_path, num_labels=3, id2label=dict(enumerate(LABELS)), label2id=L2I
    )
    if out_dir.exists():
        shutil.rmtree(out_dir)

    args = TrainingArguments(
        output_dir=str(out_dir),
        num_train_epochs=epochs,
        learning_rate=lr,
        per_device_train_batch_size=16,
        per_device_eval_batch_size=32,
        warmup_steps=30,
        weight_decay=0.01,
        eval_strategy="epoch",
        save_strategy="epoch",
        save_total_limit=1,
        load_best_model_at_end=True,
        metric_for_best_model="f1",
        seed=SEED,
        fp16=torch.cuda.is_available(),
        report_to="none",
        logging_strategy="no",
    )
    tok_arg = "processing_class" if "processing_class" in inspect.signature(Trainer.__init__).parameters else "tokenizer"
    trainer = Trainer(
        model=model,
        args=args,
        train_dataset=make_ds(tr_df, tok),
        eval_dataset=make_ds(va_df, tok),
        data_collator=DataCollatorWithPadding(tok),
        compute_metrics=lambda p: {"f1": f1_score(p.label_ids, p.predictions.argmax(-1), average="macro")},
        **{tok_arg: tok},
    )
    trainer.train()

    val14_f1 = float(trainer.evaluate(make_ds(va14_df, tok))["eval_f1"])
    pred = trainer.predict(make_ds(te_df, tok)).predictions.argmax(-1)
    s = score(te_df, pred)

    best_path = out_dir / "best"
    trainer.save_model(str(best_path))
    tok.save_pretrained(str(best_path))

    print(
        f"\n[{name}] val_1400_F1={val14_f1:.3f} | test_acc={s['acc']:.3f} | test_F1={s['f1']:.3f} | "
        f"ar={s['acc_arabic']:.3f} | fr={s['acc_franco']:.3f} | sarc={s['acc_sarcasm']:.3f} | nosarc={s['acc_no_sarcasm']:.3f}"
    )
    return {"exp": name, "val_1400_f1": round(val14_f1, 3), **{k: round(v, 3) for k, v in s.items()}}, val14_f1, best_path


def main() -> None:
    tr14, va14, te14 = load("train", "1400"), load("val", "1400"), load("test", "1400")
    tr_rev, va_rev = load("train", "reviews"), load("val", "reviews")
    out_root = ROOT_DIR / "out"

    results = []
    candidates = []

    r0, vf0, p0 = run_exp("baseline_1400", MODEL_NAME, tr14, va14, te14, va14, epochs=5, lr=2e-5, out_dir=out_root / "exp_1400")
    results.append(r0)
    candidates.append((vf0, "baseline_1400", p0, r0))

    r1, vf1, p1 = run_exp("reviews_stage1", MODEL_NAME, tr_rev, va_rev, te14, va14, epochs=4, lr=2e-5, out_dir=out_root / "exp_rev_s1")
    results.append(r1)
    candidates.append((vf1, "reviews_stage1", p1, r1))

    r2, vf2, p2 = run_exp("reviews_then_1400", str(p1), tr14, va14, te14, va14, epochs=4, lr=1e-5, out_dir=out_root / "exp_rev_s2")
    results.append(r2)
    candidates.append((vf2, "reviews_then_1400", p2, r2))

    # Pick winner strictly by val_1400_f1
    candidates.sort(key=lambda x: x[0], reverse=True)
    win_vf, win_name, win_path, win_row = candidates[0]

    if BEST_MODEL_DIR.exists():
        shutil.rmtree(BEST_MODEL_DIR)
    shutil.copytree(win_path, BEST_MODEL_DIR)

    df = pd.DataFrame(results)
    df.to_csv(ROOT_DIR / "results_reviews_compare.csv", index=False)
    print("\n" + "=" * 70)
    print(df.to_string(index=False))
    print(f"\nWinner saved to saved_best_model/: {win_name} (val_1400_F1={win_vf:.3f}, test_acc={win_row['acc']:.3f}, test_F1={win_row['f1']:.3f})")

    shutil.rmtree(out_root, ignore_errors=True)


if __name__ == "__main__":
    main()
