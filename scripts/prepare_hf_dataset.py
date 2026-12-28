"""Build an expanded Egyptian Arabic sentiment dataset (e.g. 5,000 or 10,000 rows)
from Hugging Face (`iabufarha/ar_sarcasm`, Egyptian dialect) + ASTD Egyptian tweets,
merged with the existing curated 1,400-row splits without leaking `test_1400.csv`.

Usage:
    python scripts/prepare_hf_dataset.py --target 10000
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

import pandas as pd
from sklearn.model_selection import train_test_split

ROOT_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT_DIR / "src"))

from egysent.data import download as download_astd, load_splits as load_astd_splits  # noqa: E402
from egysent.preprocess import clean_tweet  # noqa: E402

DATA_DIR = ROOT_DIR / "dataset"
LABEL_MAP = {"Negative": 0, "Neutral": 1, "Positive": 2}
COLUMNS = [
    "Text",
    "Sentiment",
    "Sarcasm",
    "Language",
    "Category",
    "Reviewed",
    "Group_ID",
    "Clean_Text",
    "Label",
]
_ARABIC_RE = re.compile(r"[\u0600-\u06FF]")
_LATIN_RE = re.compile(r"[a-zA-Z]")
NEAR_THRESHOLD = 0.8
MIN_WORDS = 4


def overlap_key(text: str) -> str:
    """Same normalization as check_overlap.py to catch URL/mention/RT/spelling duplicates."""
    t = str(text).lower()
    t = re.sub(r"https?://\S+|htt\S*", " ", t)
    t = re.sub(r"^rt\s+@?\w+:?\s*", " ", t)
    t = re.sub(r"@\w+", " ", t)
    t = t.replace("#", " ").replace("_", " ")
    t = re.sub(r"[\u064B-\u0652\u0640]", "", t)
    t = re.sub(r"[أإآ]", "ا", t).replace("ى", "ي").replace("ة", "ه")
    t = re.sub(r"[^\w\s]", " ", t)
    return re.sub(r"\s+", " ", t).strip()


def is_near_duplicate(words: set[str], existing_sets: list[set[str]]) -> bool:
    if len(words) < MIN_WORDS:
        return False
    for other in existing_sets:
        if len(other) < MIN_WORDS:
            continue
        inter = len(words & other)
        if inter and inter / len(words | other) >= NEAR_THRESHOLD:
            return True
    return False


def detect_language(text: str) -> str:
    has_ar = bool(_ARABIC_RE.search(text))
    has_lat = bool(_LATIN_RE.search(text))
    if has_lat and not has_ar:
        return "Franco"
    return "Arabic"


def normalize_sentiment(val) -> str | None:
    s = str(val).strip().lower()
    if s in {"pos", "positive", "2"}:
        return "Positive"
    if s in {"neg", "negative", "0"}:
        return "Negative"
    if s in {"neu", "neutral", "obj", "objective", "1"}:
        return "Neutral"
    return None


def make_row(text: str, sentiment: str, sarcasm: str, category: str) -> dict | None:
    text = str(text).strip()
    if not text:
        return None
    cleaned = clean_tweet(text)
    if not cleaned:
        return None
    return {
        "Text": text,
        "Sentiment": sentiment,
        "Sarcasm": sarcasm,
        "Language": detect_language(text),
        "Category": category,
        "Reviewed": "No",
        "Group_ID": "",
        "Clean_Text": cleaned,
        "Label": LABEL_MAP[sentiment],
    }


def fetch_hf_ar_sarcasm() -> list[dict]:
    from datasets import load_dataset

    rows: list[dict] = []
    ds = load_dataset("iabufarha/ar_sarcasm")
    sent_map = {0: "Negative", 1: "Neutral", 2: "Positive"}
    for split_name in ds:
        dialect_feat = ds[split_name].features.get("dialect")
        sent_feat = ds[split_name].features.get("sentiment")
        sarc_feat = ds[split_name].features.get("sarcasm")
        for item in ds[split_name]:
            d_val = item.get("dialect")
            d_name = dialect_feat.int2str(d_val) if hasattr(dialect_feat, "int2str") and isinstance(d_val, int) else str(d_val)
            if "eg" not in d_name.lower() and "مصري" not in d_name:
                continue

            s_val = item.get("sentiment")
            if isinstance(s_val, int) and s_val in sent_map:
                sent = sent_map[s_val]
            else:
                s_name = sent_feat.int2str(s_val) if hasattr(sent_feat, "int2str") and isinstance(s_val, int) else str(s_val)
                sent = normalize_sentiment(s_name)
            if sent is None:
                continue

            sc_val = item.get("sarcasm", 0)
            sc_name = sarc_feat.int2str(sc_val) if hasattr(sarc_feat, "int2str") and isinstance(sc_val, int) else str(sc_val)
            sarc = "Yes" if sc_name.lower() in {"sarcastic", "1", "true", "yes"} else "No"

            row = make_row(item.get("tweet", item.get("text", "")), sent, sarc, "HF_ArSarcasm")
            if row:
                rows.append(row)
    return rows


def fetch_astd_egyptian() -> list[dict]:
    astd_dir = download_astd(ROOT_DIR / "data" / "astd")
    splits = load_astd_splits(astd_dir)
    rows: list[dict] = []
    for split_examples in splits.values():
        for ex in split_examples:
            sent = normalize_sentiment(ex.label)
            if sent is None:  # skips 'mixed'
                continue
            row = make_row(ex.text, sent, "No", "ASTD_Egyptian")
            if row:
                rows.append(row)
    return rows


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--target", type=int, default=10000, help="Target total dataset size (e.g. 5000 or 10000)")
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()

    tr_base = pd.read_csv(DATA_DIR / "train_1400.csv", encoding="utf-8-sig")
    va_base = pd.read_csv(DATA_DIR / "val_1400.csv", encoding="utf-8-sig")
    te_base = pd.read_csv(DATA_DIR / "test_1400.csv", encoding="utf-8-sig")

    seen_keys = set()
    test_word_sets: list[set[str]] = []
    for df in (tr_base, va_base, te_base):
        for t in df["Text"].astype(str):
            k = overlap_key(t)
            if k:
                seen_keys.add(k)
    for t in te_base["Text"].astype(str):
        ws = set(overlap_key(t).split())
        if len(ws) >= MIN_WORDS:
            test_word_sets.append(ws)

    candidates: list[dict] = []
    print("Fetching Egyptian tweets from Hugging Face (iabufarha/ar_sarcasm)...")
    try:
        hf_rows = fetch_hf_ar_sarcasm()
        print(f"  Loaded {len(hf_rows)} Egyptian rows from iabufarha/ar_sarcasm")
        candidates.extend(hf_rows)
    except Exception as exc:
        print(f"  Warning: failed to load iabufarha/ar_sarcasm ({exc})")

    need = max(0, args.target - (len(tr_base) + len(va_base) + len(te_base)))
    if len(candidates) < need:
        print("Fetching additional Egyptian tweets from ASTD...")
        astd_rows = fetch_astd_egyptian()
        print(f"  Loaded {len(astd_rows)} rows from ASTD")
        candidates.extend(astd_rows)

    unique_extra: list[dict] = []
    dropped_overlap = 0
    for row in candidates:
        k = overlap_key(row["Text"])
        if not k or k in seen_keys:
            dropped_overlap += 1
            continue
        if is_near_duplicate(set(k.split()), test_word_sets):
            dropped_overlap += 1
            continue
        seen_keys.add(k)
        unique_extra.append(row)
    print(f"  Filtered out {dropped_overlap} duplicate/overlapping rows (exact + near-dup vs test_1400)")

    extra_df = pd.DataFrame(unique_extra, columns=COLUMNS)
    if len(extra_df) > need and need > 0:
        # Balance classes as evenly as possible up to `need`
        per_class = max(1, need // 3)
        parts = []
        for cls in ("Negative", "Neutral", "Positive"):
            sub = extra_df[extra_df["Sentiment"] == cls]
            take = min(len(sub), per_class)
            parts.append(sub.sample(n=take, random_state=args.seed))
        balanced = pd.concat(parts)
        remaining_need = need - len(balanced)
        if remaining_need > 0:
            leftover = extra_df.drop(balanced.index)
            if len(leftover) > 0:
                balanced = pd.concat(
                    [balanced, leftover.sample(n=min(remaining_need, len(leftover)), random_state=args.seed)]
                )
        extra_df = balanced.reset_index(drop=True)

    if len(extra_df) == 0:
        raise RuntimeError("No extra Egyptian samples were collected.")

    extra_tr, extra_va = train_test_split(
        extra_df, test_size=0.10, random_state=args.seed, stratify=extra_df["Sentiment"]
    )

    tr_out = pd.concat([tr_base[COLUMNS], extra_tr[COLUMNS]], ignore_index=True).sample(
        frac=1.0, random_state=args.seed
    )
    va_out = pd.concat([va_base[COLUMNS], extra_va[COLUMNS]], ignore_index=True).sample(
        frac=1.0, random_state=args.seed
    )
    te_out = te_base[COLUMNS].copy()

    tag = str(args.target)
    tr_out.to_csv(DATA_DIR / f"train_{tag}.csv", index=False, encoding="utf-8-sig")
    va_out.to_csv(DATA_DIR / f"val_{tag}.csv", index=False, encoding="utf-8-sig")
    te_out.to_csv(DATA_DIR / f"test_{tag}.csv", index=False, encoding="utf-8-sig")

    print(f"\nSaved dataset tag '{tag}':")
    print(f"  train_{tag}.csv: {len(tr_out)} rows -> {tr_out['Sentiment'].value_counts().to_dict()}")
    print(f"  val_{tag}.csv:   {len(va_out)} rows -> {va_out['Sentiment'].value_counts().to_dict()}")
    print(f"  test_{tag}.csv:  {len(te_out)} rows -> {te_out['Sentiment'].value_counts().to_dict()}")


if __name__ == "__main__":
    main()
