# Egyptian Arabic & Franco Sentiment Analysis

Classifies Egyptian Arabic and Franco-Arabic (Arabizi) text — including sarcastic reviews — into **Positive**, **Negative**, or **Neutral** using a fine-tuned **MARBERTv2** model (`UBC-NLP/MARBERTv2`).

## Dataset

Curated dataset of **1,400** Egyptian Arabic & Franco-Arabic reviews (`dataset/merged_dataset_1400.csv`), split into:

| Split | Rows | Negative | Positive | Neutral |
|---|---|---|---|---|
| `dataset/train_1400.csv` | 1,049 | 473 | 289 | 287 |
| `dataset/val_1400.csv` | 207 | 82 | 62 | 63 |
| `dataset/test_1400.csv` | 144 | 80 | 33 | 31 |

Columns: `Text`, `Sentiment`, `Sarcasm`, `Language`, `Category`, `Reviewed`, `Group_ID`, `Clean_Text`, `Label`.

## Preprocessing

`src/egysent/preprocess.py` (`clean_tweet`) normalizes text before tokenization:
- Replaces URLs (`رابط`) and `@mentions` (`مستخدم`), and keeps hashtag words.
- Transliterates Franco-Arabic (Arabizi) to Arabic via `egyptian-arabizi-franco` (plus common English review words such as `service`, `team`, `order`, `delivery`, `app`, `price`, `quality`).
- Strips Arabic diacritics and tatweel, normalizes alef variants (`أ إ آ ٱ` → `ا`) and alef maksura (`ى` → `ي`), shortens repeated characters to 2 (`حلووو` → `حلوو`), and keeps emojis and negation words.

## Saved Model Evaluation (`dataset/test_1400.csv`)

Measured on `saved_best_model/` (MARBERTv2 fine-tuned via `train_compare.py`) over the 144-row test split:

- **Test Accuracy:** `0.750` (75.0%)
- **Test Macro-F1:** `0.717`
- **Per-class F1:** Negative `0.820` · Positive `0.733` · Neutral `0.597`
- **Subset Accuracy:** Arabic `76.0%` (92/121) · Franco `69.6%` (16/23) · Sarcasm `84.1%` (37/44) · Non-sarcasm `71.0%` (71/100)

## Run the Demo App

`app.py` launches a Gradio interface that loads `./saved_best_model` if present locally, or falls back to [`shazly1/egyptian-arabic-sentiment-marbertv2`](https://huggingface.co/shazly1/egyptian-arabic-sentiment-marbertv2) on Hugging Face Hub (or `MODEL_ID` if set).

Model checkpoints are intentionally not stored in this GitHub repository because each weights file is over 600 MB. The sentiment model downloads from Hugging Face when no local `saved_best_model/` is present. The optional sarcasm model is loaded only when `saved_sarcasm_model/` is supplied locally.

```bash
pip install -r requirements-app.txt
python app.py
```

## Run the Full Web App

The FastAPI server serves the sentiment API, authentication, account pages, and the full web interface.

```bash
pip install -r requirements-web.txt
uvicorn server:app --host 127.0.0.1 --port 8000
```

Then open `http://127.0.0.1:8000`. API health is available at `http://127.0.0.1:8000/api/health`.

For quick CLI testing with the same model:

```bash
python test_best_model.py
```

## Train & Compare Models

`train_compare.py` compares majority baseline, TF-IDF + Logistic Regression, `CAMeL-Lab/bert-base-arabic-camelbert-mix`, and `UBC-NLP/MARBERTv2` across 3 seeds (`42`, `7`, `123`) and saves the best checkpoint by validation macro-F1 to `saved_best_model/`:

```bash
pip install -r requirements-train.txt
python train_compare.py
```

## Project Layout

```
app.py                  Gradio web demo
train_compare.py        Training & comparison script (baselines, CAMeLBERT-Mix, MARBERTv2)
test_best_model.py      Interactive CLI test script for the saved/Hub model
check_saved_model.py    Quick sanity & flip-error check script on test_1400.csv
dataset/                1,400-row dataset and train/val/test CSV splits
src/egysent/
  preprocess.py         Arabic & Franco-Arabic cleaning pipeline
  data.py               ASTD dataset loader (legacy experiments)
  metrics.py            Accuracy, macro-F1, confusion matrix helpers
  train.py              Plain PyTorch fine-tuning loop (legacy ASTD experiments)
tests/                  Unit & app tests
requirements-app.txt    Dependencies for running app.py
requirements-train.txt  Dependencies for running train_compare.py
```

## Tests

```bash
pip install pytest
pytest
```

## License

Code is licensed under the [MIT License](LICENSE).

## Account pages (profile, recent, settings)

| Page | What it does |
| --- | --- |
| `web/account.html` | Profile: photo (resized in the browser), username, change password |
| `web/history.html` | Recent analyses of the signed-in user, with delete / "analyze again" |
| `web/settings.html` | Language, text size, 3D face, reduce motion, save history, clear history, log out of all devices, delete account |

The account menu (top right) links to all three. The new API endpoints are listed at the top of `auth_api.py`.
Old databases are upgraded automatically when the server starts (new `avatar` and `save_history` columns, new `analyses` table).
