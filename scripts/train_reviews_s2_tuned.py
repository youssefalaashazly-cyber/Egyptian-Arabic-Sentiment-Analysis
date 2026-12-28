"""Tuned two-stage MARBERTv2 training:
  Stage 1: Train on clean, zero-overlap train_reviews.csv (4,005 Egyptian reviews)
           using inverse-frequency class weights so Neutral (406 rows) is not ignored.
  Stage 2: Fine-tune from Stage 1 across 3 seeds [42, 7, 123] with lr=2e-5, epochs=6
           on train_1400.csv / val_1400.csv (same hyperparameters as train_compare.py).

Selects the winning checkpoint strictly by val_1400 Macro-F1 and saves to saved_best_model/.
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
SEEDS = [42, 7, 123]
MAXLEN = 128


class WeightedTrainer(Trainer):
    def __init__(self, *args, class_weights: torch.Tensor | None = None, **kwargs):
        super().__init__(*args, **kwargs)
        self.class_weights = class_weights

    def compute_loss(self, model, inputs, return_outputs=False, **kwargs):
        labels = inputs.pop("labels")
        outputs = model(**inputs)
        logits = outputs.logits
        if self.class_weights is not None:
            loss_fct = torch.nn.CrossEntropyLoss(weight=self.class_weights.to(logits.device))
        else:
            loss_fct = torch.nn.CrossEntropyLoss()
        loss = loss_fct(logits.view(-1, model.config.num_labels), labels.view(-1))
        return (loss, outputs) if return_outputs else loss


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


def main() -> None:
    tr_rev, va_rev = load("train", "reviews"), load("val", "reviews")
    tr14, va14, te14 = load("train", "1400"), load("val", "1400"), load("test", "1400")

    out_root = ROOT_DIR / "out" / "reviews_tuned"
    if out_root.exists():
        shutil.rmtree(out_root)
    stage1_best = out_root / "stage1_best"

    tok_arg = "processing_class" if "processing_class" in inspect.signature(Trainer.__init__).parameters else "tokenizer"
    metrics_fn = lambda p: {"f1": f1_score(p.label_ids, p.predictions.argmax(-1), average="macro")}

    # --- Stage 1: Weighted Egyptian reviews ---
    set_seed(42)
    tok = AutoTokenizer.from_pretrained(MODEL_NAME)
    m1 = AutoModelForSequenceClassification.from_pretrained(
        MODEL_NAME, num_labels=3, id2label=dict(enumerate(LABELS)), label2id=L2I
    )
    counts = np.bincount(tr_rev["y"].to_numpy(), minlength=3).astype(np.float32)
    weights = counts.sum() / (3.0 * counts)
    class_weights = torch.tensor(weights, dtype=torch.float32)
    print(f"Stage 1 class counts={counts.tolist()} weights={[round(float(x), 3) for x in weights]}")

    args1 = TrainingArguments(
        output_dir=str(out_root / "s1"),
        num_train_epochs=4,
        learning_rate=2e-5,
        per_device_train_batch_size=16,
        per_device_eval_batch_size=32,
        warmup_steps=30,
        weight_decay=0.01,
        eval_strategy="epoch",
        save_strategy="epoch",
        save_total_limit=1,
        load_best_model_at_end=True,
        metric_for_best_model="f1",
        seed=42,
        fp16=torch.cuda.is_available(),
        report_to="none",
        logging_strategy="no",
    )
    t1 = WeightedTrainer(
        model=m1,
        args=args1,
        train_dataset=make_ds(tr_rev, tok),
        eval_dataset=make_ds(va_rev, tok),
        data_collator=DataCollatorWithPadding(tok),
        compute_metrics=metrics_fn,
        class_weights=class_weights,
        **{tok_arg: tok},
    )
    t1.train()
    t1.save_model(str(stage1_best))
    tok.save_pretrained(str(stage1_best))
    s1_pred = t1.predict(make_ds(te14, tok)).predictions.argmax(-1)
    s1_scores = score(te14, s1_pred)
    print(f"\n[Stage 1 weighted reviews] test_acc={s1_scores['acc']:.3f} | test_F1={s1_scores['f1']:.3f}")

    # --- Stage 2: 3 seeds, lr=2e-5, 6 epochs on train_1400 ---
    rows = []
    best_vf1 = -1.0
    best_info = ""
    best_dir = out_root / "best_overall"

    tr14_ds = make_ds(tr14, tok)
    va14_ds = make_ds(va14, tok)
    te14_ds = make_ds(te14, tok)

    for seed in SEEDS:
        set_seed(seed)
        m2 = AutoModelForSequenceClassification.from_pretrained(
            str(stage1_best), num_labels=3, id2label=dict(enumerate(LABELS)), label2id=L2I
        )
        s2_dir = out_root / f"s2_{seed}"
        args2 = TrainingArguments(
            output_dir=str(s2_dir),
            num_train_epochs=6,
            learning_rate=2e-5,
            per_device_train_batch_size=16,
            per_device_eval_batch_size=32,
            warmup_steps=30,
            weight_decay=0.01,
            eval_strategy="epoch",
            save_strategy="epoch",
            save_total_limit=1,
            load_best_model_at_end=True,
            metric_for_best_model="f1",
            seed=seed,
            fp16=torch.cuda.is_available(),
            report_to="none",
            logging_strategy="no",
        )
        t2 = Trainer(
            model=m2,
            args=args2,
            train_dataset=tr14_ds,
            eval_dataset=va14_ds,
            data_collator=DataCollatorWithPadding(tok),
            compute_metrics=metrics_fn,
            **{tok_arg: tok},
        )
        t2.train()
        vf1 = float(t2.evaluate(va14_ds)["eval_f1"])
        pred = t2.predict(te14_ds).predictions.argmax(-1)
        s = score(te14, pred)
        rows.append({"seed": seed, "val_1400_f1": round(vf1, 3), **{k: round(v, 3) for k, v in s.items()}})
        print(
            f"[Stage 2 seed={seed}] val_1400_F1={vf1:.3f} | test_acc={s['acc']:.3f} | test_F1={s['f1']:.3f} | "
            f"ar={s['acc_arabic']:.3f} | fr={s['acc_franco']:.3f} | sarc={s['acc_sarcasm']:.3f} | nosarc={s['acc_no_sarcasm']:.3f}"
        )
        if vf1 > best_vf1:
            best_vf1 = vf1
            best_info = f"seed={seed}, val_1400_F1={vf1:.3f}, test_acc={s['acc']:.3f}, test_F1={s['f1']:.3f}"
            if best_dir.exists():
                shutil.rmtree(best_dir)
            t2.save_model(str(best_dir))
            tok.save_pretrained(str(best_dir))
        shutil.rmtree(s2_dir, ignore_errors=True)

    df = pd.DataFrame(rows)
    df.to_csv(ROOT_DIR / "results_reviews_s2_tuned.csv", index=False)

    print("\n" + "=" * 70)
    print(df.to_string(index=False))
    cols = ["val_1400_f1", "acc", "f1", "acc_arabic", "acc_franco", "acc_sarcasm", "acc_no_sarcasm"]
    print("\nMean across 3 seeds:")
    print(df[cols].mean().round(3).to_string())
    print("\nStd (acc, f1):")
    print(df[["acc", "f1"]].std().round(3).to_string())

    if BEST_MODEL_DIR.exists():
        shutil.rmtree(BEST_MODEL_DIR)
    shutil.copytree(best_dir, BEST_MODEL_DIR)
    print(f"\nWinner saved to saved_best_model/: {best_info}")

    shutil.rmtree(out_root, ignore_errors=True)


if __name__ == "__main__":
    main()
