# Egyptian Arabic & Franco-Arabic Sentiment Analysis

An NLP sentiment classification project built to detect sentiment (**Positive**, **Negative**, **Neutral**) and handle **sarcasm** in both **Egyptian Arabic** and **Franco-Arabic (Arabizi)** text.

## Dataset Overview
The dataset is stored in the `dataset/` directory and consists of **400 balanced samples** across four domains (**Services**, **Shopping**, **Technology**, **Food**):
- **Total Samples:** 400 (`228` Arabic, `172` Franco-Arabic, including `85` sarcastic examples).
- **Leak-Free Split (`Group_ID`):** Split into `train_400.csv` (276), `val_400.csv` (56), and `test_400.csv` (68) using `GroupShuffleSplit` so Arabic sentences and their Franco translations stay in the same split.

## Models Compared
1. **Majority-Class Baseline**
2. **Classical ML:** Word (1–2) + Character (2–5) TF-IDF with Logistic Regression
3. **Pretrained Multilingual Transformers:** Fine-tuned `xlm-roberta-base` and `bert-base-multilingual-cased`

## Project Structure
```text
├── dataset/                 # Cleaned & split CSV files (400 samples)
├── notebooks/
│   └── train_colab.ipynb    # Google Colab notebook for GPU training & evaluation
├── scripts/                 # Plotting, ONNX export, and Hugging Face publishing
├── src/egysent/
│   ├── data.py              # Dataset loader for local CSV splits
│   ├── preprocess.py        # Text normalization (preserves emojis & Franco numbers)
│   ├── train.py             # Baseline and PyTorch fine-tuning loops
│   └── metrics.py           # Accuracy, Macro-F1, and Confusion Matrix
├── tests/                   # Automated unit tests (pytest)
├── app.py                   # Interactive Demo UI
└── README.md
```

## How to Run

### 1. Train & Evaluate on Google Colab (Recommended)
Open `notebooks/train_colab.ipynb` in Google Colab, select **T4 GPU** (*Runtime > Change runtime type > T4 GPU*), and run all cells.

### 2. Run Locally
Install dependencies and run the demo interface:
```bash
pip install -r requirements-app.txt
python app.py
```

## Team Workflow
- **Data & NLP Pipeline:** Preprocessing, dataset balancing, and transformer fine-tuning.
- **Frontend & Character Integration:** Interactive web interface and 2D character reactions connected to model predictions.