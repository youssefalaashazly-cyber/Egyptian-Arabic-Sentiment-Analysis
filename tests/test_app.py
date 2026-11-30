"""The demo app loads a model folder and returns label, cleaned text, and scores (tiny random model)."""

import importlib
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
pytest.importorskip("gradio")
pytest.importorskip("torch")
transformers = pytest.importorskip("transformers")

APP_LABELS = ["Negative", "Neutral", "Positive"]


def tiny_three_class_model(tmp_path: Path):
    samples = ["حلو اوي", "وحش جدا", "الماتش بكرة", "الخدمة تحفة"]
    letters = sorted({ch for t in samples for ch in t if ch != " "})
    vocab = ["[PAD]", "[UNK]", "[CLS]", "[SEP]", "[MASK]", *letters]
    vocab_file = tmp_path / "vocab.txt"
    vocab_file.write_text("\n".join(vocab), encoding="utf-8")
    tokenizer = transformers.BertTokenizerFast(vocab_file=str(vocab_file), do_lower_case=False)
    config = transformers.BertConfig(
        vocab_size=len(vocab),
        hidden_size=16,
        num_hidden_layers=1,
        num_attention_heads=2,
        intermediate_size=32,
        max_position_embeddings=64,
        num_labels=len(APP_LABELS),
        id2label=dict(enumerate(APP_LABELS)),
        label2id={label: i for i, label in enumerate(APP_LABELS)},
    )
    return transformers.BertForSequenceClassification(config), tokenizer


def test_analyze_sentiment_returns_label_cleaned_and_scores(tmp_path, monkeypatch):
    model, tokenizer = tiny_three_class_model(tmp_path)
    model_dir = tmp_path / "model"
    model.save_pretrained(model_dir)
    tokenizer.save_pretrained(model_dir)
    monkeypatch.setenv("MODEL_ID", str(model_dir))

    sys.modules.pop("app", None)
    app = importlib.import_module("app")
    display_label, cleaned, scores = app.analyze_sentiment("حلو اوي")

    assert display_label in set(app.LABELS_AR.values())
    assert cleaned == "حلو اوي"
    assert set(scores) == set(app.LABELS_AR.values())
    assert sum(scores.values()) == pytest.approx(1.0, abs=1e-4)

    empty_label, empty_cleaned, empty_scores = app.analyze_sentiment("   ")
    assert empty_label == "اكتب جملة الأول..."
    assert empty_cleaned == ""
    assert empty_scores == {}
