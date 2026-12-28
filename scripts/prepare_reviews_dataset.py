"""Build a clean, balanced, short/medium IN-DOMAIN review dataset from:
  - Aishaaaaaahdiei3u/thawq-reviews (Talabat food/delivery/app reviews, HF)
  - hadyelsahar RES.csv (restaurants), PROD.csv (Souq products), HTL.csv (hotels)
  - irfan-ahmad/AURA-Sentiment (Arabic app reviews, HF)

Filters:
  - Length: 3 to 35 words (drops essays & 1-word noise)
  - Prioritizes Egyptian-dialect cue words inside each class
  - Balanced 3 classes: Negative, Neutral (from RES/PROD/HTL polarity=0), Positive
  - Zero exact or near-duplicate (>= 80% Jaccard) overlap with dataset/test_1400.csv
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

import pandas as pd
from datasets import load_dataset
from sklearn.model_selection import train_test_split

ROOT_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT_DIR / "src"))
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

MIN_LEN, MAX_LEN = 3, 35
NEAR_THRESHOLD = 0.8
MIN_OVERLAP_WORDS = 4

_AR_RE = re.compile(r"[\u0600-\u06FF]")
_EGY_CUES = re.compile(
    r"(?:^|\s)(?:اوي|أوي|خالص|مش|مفيش|مافيش|جامد|جامده|وحش|وحشه|وحشة|عايز|عاوز|"
    r"جنيه|جنية|كده|كدا|برضو|برضه|علشان|عشان|دلوقتي|الاوردر|الأوردر|اوردر|أوردر|"
    r"بتاع|بتاعت|بتوع|اللي|تحفه|تحفة|زباله|زبالة|بجد|ده|دي|دول|ازاي|إزاي|ليه|كويس|كويسه|كويسة|"
    r"تاني|لسه|لسة|بتشتغل|شغال|شغاله|شغالة|حاجات|حاجه|حاجة|الواحد|معايا|معاك|عليا|عليهم|بصراحه|بصراحة)(?:\s|$)"
)


def overlap_key(text: str) -> str:
    t = str(text).lower()
    t = re.sub(r"https?://\S+|htt\S*", " ", t)
    t = re.sub(r"^rt\s+@?\w+:?\s*", " ", t)
    t = re.sub(r"@\w+", " ", t)
    t = t.replace("#", " ").replace("_", " ")
    t = re.sub(r"[\u064B-\u0652\u0640]", "", t)
    t = re.sub(r"[أإآ]", "ا", t).replace("ى", "ي").replace("ة", "ه")
    t = re.sub(r"[^\w\s]", " ", t)
    return re.sub(r"\s+", " ", t).strip()


def is_near_dup(words: set[str], existing: list[set[str]]) -> bool:
    if len(words) < MIN_OVERLAP_WORDS:
        return False
    for other in existing:
        if len(other) < MIN_OVERLAP_WORDS:
            continue
        inter = len(words & other)
        if inter and inter / len(words | other) >= NEAR_THRESHOLD:
            return True
    return False


def egy_score(text: str) -> int:
    return len(_EGY_CUES.findall(text))


def main() -> None:
    tr_base = pd.read_csv(DATA_DIR / "train_1400.csv", encoding="utf-8-sig")
    va_base = pd.read_csv(DATA_DIR / "val_1400.csv", encoding="utf-8-sig")
    te_base = pd.read_csv(DATA_DIR / "test_1400.csv", encoding="utf-8-sig")

    seen_keys: set[str] = set()
    test_word_sets: list[set[str]] = []
    for df in (tr_base, va_base, te_base):
        for t in df["Text"].astype(str):
            k = overlap_key(t)
            if k:
                seen_keys.add(k)
    for t in te_base["Text"].astype(str):
        ws = set(overlap_key(t).split())
        if len(ws) >= MIN_OVERLAP_WORDS:
            test_word_sets.append(ws)

    pool: list[dict] = []

    def add_candidate(text: str, sentiment: str, category: str) -> None:
        text = str(text or "").strip()
        if not text or not _AR_RE.search(text):
            return
        n_words = len(text.split())
        if n_words < MIN_LEN or n_words > MAX_LEN:
            return
        k = overlap_key(text)
        if not k or k in seen_keys:
            return
        if is_near_dup(set(k.split()), test_word_sets):
            return
        cleaned = clean_tweet(text)
        if not cleaned:
            return
        seen_keys.add(k)
        pool.append({
            "Text": text,
            "Sentiment": sentiment,
            "Sarcasm": "No",
            "Language": "Arabic",
            "Category": category,
            "Reviewed": "No",
            "Group_ID": "",
            "Clean_Text": cleaned,
            "Label": LABEL_MAP[sentiment],
            "_egy": egy_score(text),
        })

    # 1) hadyelsahar RES, PROD, HTL (has Neutral=0!)
    h_dir = ROOT_DIR / "data" / "hadyelsahar"
    p_map = {1: "Positive", -1: "Negative", 0: "Neutral"}
    for fname, cat in [("RES.csv", "RES"), ("PROD.csv", "PROD"), ("HTL.csv", "HTL")]:
        df = pd.read_csv(h_dir / fname, encoding="utf-8-sig", on_bad_lines="skip")
        for _, r in df.iterrows():
            sent = p_map.get(int(r["polarity"])) if pd.notna(r["polarity"]) else None
            if sent:
                add_candidate(r["text"], sent, cat)

    # 2) thawq-reviews (Talabat delivery/food/app, 2-class)
    ds_thawq = load_dataset("Aishaaaaaahdiei3u/thawq-reviews")["train"]
    for item in ds_thawq:
        sent = "Positive" if int(item["label"]) == 1 else "Negative"
        add_candidate(item["text"], sent, "thawq_talabat")

    # 3) AURA-Sentiment (Arabic app reviews, 2-class)
    ds_aura = load_dataset("irfan-ahmad/AURA-Sentiment", verification_mode="no_checks")["train"]
    for item in ds_aura:
        s = str(item["sentiment"]).strip().lower()
        if s in {"positive", "negative"}:
            add_candidate(item["review"], s.capitalize(), "AURA_app")

    pool_df = pd.DataFrame(pool)
    print("Filtered in-domain pool:", pool_df["Sentiment"].value_counts().to_dict())
    print("By category:\n", pd.crosstab(pool_df["Category"], pool_df["Sentiment"]))
    print("Egyptian-cue rows (>0):", (pool_df["_egy"] > 0).sum())

    # Build a balanced set prioritizing Egyptian-cue reviews first, then random fill
    per_class = 2000
    selected_parts = []
    for cls in ("Negative", "Neutral", "Positive"):
        sub = pool_df[pool_df["Sentiment"] == cls]
        egy = sub[sub["_egy"] > 0].sort_values("_egy", ascending=False)
        non = sub[sub["_egy"] == 0].sample(frac=1.0, random_state=42)
        combined = pd.concat([egy, non], ignore_index=True)
        take = min(len(combined), per_class)
        # Keep diversity across categories if more than `take`
        selected_parts.append(combined.head(take))
        print(f"  Selected {take} {cls} (egy_cue={(combined.head(take)['_egy'] > 0).sum()})")

    sel_df = pd.concat(selected_parts, ignore_index=True)[COLUMNS]
    tr_df, va_df = train_test_split(sel_df, test_size=0.10, random_state=42, stratify=sel_df["Sentiment"])

    tr_df.to_csv(DATA_DIR / "train_reviews.csv", index=False, encoding="utf-8-sig")
    va_df.to_csv(DATA_DIR / "val_reviews.csv", index=False, encoding="utf-8-sig")
    te_base[COLUMNS].to_csv(DATA_DIR / "test_reviews.csv", index=False, encoding="utf-8-sig")

    print(f"\nSaved dataset tag 'reviews':")
    print(f"  train_reviews.csv: {len(tr_df)} -> {tr_df['Sentiment'].value_counts().to_dict()}")
    print(f"  val_reviews.csv:   {len(va_df)} -> {va_df['Sentiment'].value_counts().to_dict()}")
    print(f"  test_reviews.csv:  {len(te_base)} -> {te_base['Sentiment'].value_counts().to_dict()}")


if __name__ == "__main__":
    main()
