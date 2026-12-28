"""Check that no test sentence also appears in a training/validation file,
even slightly changed (retweet prefix, links, mentions, spelling variants).

Usage (from the project folder):
    python check_overlap.py dataset/test_1400.csv dataset/train_5000.csv dataset/val_5000.csv
The first file is the test set; every other file is compared against it.
"""
import re
import sys

import pandas as pd

NEAR = 0.8      # word-overlap (Jaccard) threshold for "near duplicate"
MIN_WORDS = 4   # ignore very short sentences, they match by accident


def key(text):
    t = str(text).lower()
    t = re.sub(r"https?://\S+|htt\S*", " ", t)          # links (also cut ones)
    t = re.sub(r"^rt\s+@?\w+:?\s*", " ", t)             # retweet prefix
    t = re.sub(r"@\w+", " ", t)                         # mentions
    t = t.replace("#", " ").replace("_", " ")           # hashtags -> plain words
    t = re.sub(r"[\u064B-\u0652\u0640]", "", t)         # diacritics, tatweel
    t = re.sub(r"[أإآ]", "ا", t).replace("ى", "ي").replace("ة", "ه")
    t = re.sub(r"[^\w\s]", " ", t)
    return re.sub(r"\s+", " ", t).strip()


def load(path):
    df = pd.read_csv(path, encoding="utf-8-sig")
    keys = [key(t) for t in df["Text"]]
    return df, keys, [set(k.split()) for k in keys]


def compare(test_path, other_path):
    test, tk, ts = load(test_path)
    other, ok, os_ = load(other_path)
    other_exact = {}
    for j, k in enumerate(ok):
        if k:
            other_exact.setdefault(k, j)
    exact, near = [], []
    for i, (k, s) in enumerate(zip(tk, ts)):
        if k and k in other_exact:
            exact.append((i, other_exact[k]))
            continue
        if len(s) < MIN_WORDS:
            continue
        for j, o in enumerate(os_):
            if len(o) < MIN_WORDS:
                continue
            inter = len(s & o)
            if inter and inter / len(s | o) >= NEAR:
                near.append((i, j))
                break
    print(f"\n{other_path}: {len(other)} rows")
    print(f"  test rows with an exact (normalised) copy: {len(exact)}")
    print(f"  test rows with a near-duplicate (>= {NEAR:.0%} shared words): {len(near)}")
    for i, j in (exact + near)[:8]:
        print("   test :", str(test['Text'][i])[:90].replace("\n", " "))
        print("   other:", str(other['Text'][j])[:90].replace("\n", " "))
    return len(exact) + len(near)


if __name__ == "__main__":
    if len(sys.argv) < 3:
        sys.exit("usage: python check_overlap.py TEST.csv OTHER.csv [OTHER2.csv ...]")
    total = sum(compare(sys.argv[1], p) for p in sys.argv[2:])
    print("\nTOTAL suspicious test rows:", total,
          "-> 0 means no overlap found; anything else needs fixing before you trust the test score.")
