"""Two-stage fine-tuning for MARBERTv2 on Egyptian Arabic & Franco sentiment:
  Stage 1: Train on clean, zero-overlap 5,000-row Egyptian dataset (ArSarcasm + ASTD + 1400).
  Stage 2: Adapt gently on the curated 1,400-row reviews (Arabic/Franco/Sarcasm domain).

Evaluates both stages on dataset/test_1400.csv (verified 0 overlap) and saves the
stronger checkpoint (by validation macro-F1 on val_1400.csv) to saved_best_model/.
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


def make_ds(df: pd.DataFrame, tok) -> Dataset:
    ds = Dataset.from_dict({"text": df["processed_text"].tolist(), "label": df["y"].tolist()})
    return ds.map(lambda b: tok(b["text"], truncation=True, max_length=MAXLEN), batched=True, remove_columns=["text"])


def run_stage(
    stage_name: str,
    model_path: str,
    tr_df: pd.DataFrame,
    va_df: pd.DataFrame,
    te_df: pd.DataFrame,
    epochs: int,
    lr: float,
    batch_size: int = 16,
    out_dir: str = "out/stage_tmp",
    val_1400_df: pd.DataFrame | None = None,
):
    set_seed(SEED)
    tok = AutoTokenizer.from_pretrained(model_path)
    model = AutoModelForSequenceClassification.from_pretrained(
        model_path,
        num_labels=3,
        id2label=dict(enumerate(LABELS)),
        label2id=L2I,
    )

    tr_ds, va_ds, te_ds = make_ds(tr_df, tok), make_ds(va_df, tok), make_ds(te_df, tok)

    def metrics(p):
        return {"f1": f1_score(p.label_ids, p.predictions.argmax(-1), average="macro")}

    args = TrainingArguments(
        output_dir=out_dir,
        num_train_epochs=epochs,
        learning_rate=lr,
        per_device_train_batch_size=batch_size,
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
        train_dataset=tr_ds,
        eval_dataset=va_ds,
        data_collator=DataCollatorWithPadding(tok),
        compute_metrics=metrics,
        **{tok_arg: tok},
    )
    trainer.train()

    val_f1_1400 = float(trainer.evaluate(make_ds(val_1400_df, tok))["eval_f1"]) if val_1400_df is not None else float(trainer.evaluate(va_ds)["eval_f1"])
    pred = trainer.predict(te_ds).predictions.argmax(-1)
    s = score(te_df, pred)
    print(f"\n[{stage_name}] val_1400_F1={val_f1_1400:.3f} | test_acc={s['acc']:.3f} | test_F1={s['f1']:.3f} | "
          f"ar={s['acc_arabic']:.3f} | fr={s['acc_franco']:.3f} | sarc={s['acc_sarcasm']:.3f} | nosarc={s['acc_no_sarcasm']:.3f}")
    return trainer, tok, val_f1_1400, s


def main() -> None:
    tr5 = load("train", "5000")
    va5 = load("val", "5000")
    tr14 = load("train", "1400")
    va14 = load("val", "1400")
    te14 = load("test", "1400")

    print(f"Stage 1 data: train_5000={len(tr5)}, val_5000={len(va5)} (0 overlap vs test_1400)")
    print(f"Stage 2 data: train_1400={len(tr14)}, val_1400={len(va14)}, test_1400={len(te14)}")

    stage1_dir = ROOT_DIR / "out" / "stage1_marbert_5000"
    stage2_dir = ROOT_DIR / "out" / "stage2_marbert_1400"
    for d in (stage1_dir, stage2_dir):
        if d.exists():
            shutil.rmtree(d)

    t1, tok1, vf1_1, s1 = run_stage(
        "Stage 1 (clean 5000)",
        MODEL_NAME,
        tr5,
        va5,
        te14,
        epochs=4,
        lr=2e-5,
        out_dir=str(stage1_dir),
        val_1400_df=va14,
    )
    t1.save_model(str(stage1_dir / "best"))
    tok1.save_pretrained(str(stage1_dir / "best"))

    t2, tok2, vf1_2, s2 = run_stage(
        "Stage 2 (adapt 1400)",
        str(stage1_dir / "best"),
        tr14,
        va14,
        te14,
        epochs=4,
        lr=1e-5,
        out_dir=str(stage2_dir),
        val_1400_df=va14,
    )
    t2.save_model(str(stage2_dir / "best"))
    tok2.save_pretrained(str(stage2_dir / "best"))

    # Select winner strictly by validation F1 on val_1400 (no peeking at test_1400!)
    if vf1_2 >= vf1_1:
        winner_name, winner_dir, winner_vf1, winner_s = "Stage 2 (5000 -> 1400)", stage2_dir / "best", vf1_2, s2
    else:
        winner_name, winner_dir, winner_vf1, winner_s = "Stage 1 (clean 5000)", stage1_dir / "best", vf1_1, s1

    if BEST_MODEL_DIR.exists():
        shutil.rmtree(BEST_MODEL_DIR)
    shutil.copytree(winner_dir, BEST_MODEL_DIR)

    # Save summary CSV
    summary = pd.DataFrame([
        {"stage": "stage1_clean_5000", "val_1400_f1": round(vf1_1, 3), **{k: round(v, 3) for k, v in s1.items()}},
        {"stage": "stage2_adapt_1400", "val_1400_f1": round(vf1_2, 3), **{k: round(v, 3) for k, v in s2.items()}},
    ])
    summary.to_csv(ROOT_DIR / "results_two_stage.csv", index=False)

    print("\n" + "=" * 70)
    print(summary.to_string(index=False))
    print(f"\nWinner saved to saved_best_model/: {winner_name} (val_1400_F1={winner_vf1:.3f}, test_acc={winner_s['acc']:.3f})")

    shutil.rmtree(ROOT_DIR / "out", ignore_errors=True)


if __name__ == "__main__":
    main()
