# Calgary-Cambridge Clinical Conversation Evaluation Pipeline

An end-to-end ML pipeline for evaluating doctor-patient conversations against the [Calgary-Cambridge Guide](https://www.skillscascade.com/handouts/CalgaryCambridgeGuide.pdf) framework. The project uses LLM-based labeling (Ollama/Llama 3.3) to generate training data, then fine-tunes a multi-task BERT classifier to predict communication quality scores at scale.

---

## Table of Contents

- [Background & Motivation](#background--motivation)
- [What is the Calgary-Cambridge Guide?](#what-is-the-calgary-cambridge-guide)
- [Project Architecture](#project-architecture)
- [Repository Structure](#repository-structure)
- [Phase 1 — LLM-Based Data Labeling](#phase-1--llm-based-data-labeling)
- [Phase 2 — Multi-Task BERT Fine-Tuning](#phase-2--multi-task-bert-fine-tuning)
- [Data Sources](#data-sources)
- [Setup & Installation](#setup--installation)
- [Usage](#usage)
- [Experiment Tracking (MLflow)](#experiment-tracking-mlflow)
- [Key Design Decisions](#key-design-decisions)
- [Future Work & Known Limitations](#future-work--known-limitations)

---

## Background & Motivation

ABIM (American Board of Internal Medicine) uses simulated clinical conversations for medical education and assessment. Evaluating the *communication quality* of these conversations — not just clinical accuracy — is critical for training effective physicians. This project automates that evaluation by scoring conversations across six structured communication dimensions drawn from the Calgary-Cambridge Guide.

The pipeline follows a two-phase approach:

1. **Label**: Use a large language model (Llama 3.3 70B via Ollama) to score thousands of conversations with carefully engineered prompts.
2. **Train**: Use those LLM-generated labels to fine-tune a lightweight BERT model that can classify conversations cheaply and quickly at inference time.

---

## What is the Calgary-Cambridge Guide?

The Calgary-Cambridge Guide is a widely adopted framework for structuring medical consultations. This project evaluates six core dimensions, each scored as **0 (Absent)** or **1 (Present)**:

| Dimension | Column Name | What It Measures |
|-----------|-------------|------------------|
| **Opening** | `cc_opening` | Does the doctor greet the patient and build rapport before clinical content? |
| **Agenda Setting** | `cc_agenda_set` | Does the doctor establish the visit scope and invite additional concerns? |
| **Patient Narrative** | `cc_patient_narrative_supported` | Is the patient given space to tell their story in their own words? |
| **Structure & Signposting** | `cc_structure_signposting` | Does the doctor announce transitions and organize the clinical exploration? |
| **Summary & Checkback** | `cc_summary_checkback` | Does the doctor summarize findings and check for understanding? |
| **Closing & Next Steps** | `cc_closing_next_steps` | Does the doctor propose a plan, follow-up, or provide closure? |

Each dimension is independently scored — a conversation can score 1 on closing but 0 on summary. Scoring is based on **communicative function and intent**, not keyword matching.

---

## Project Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                    Phase 1: Data Labeling                    │
│                                                             │
│   Raw Conversations (CSV)                                   │
│         │                                                   │
│         ▼                                                   │
│   DataLabel class                                           │
│     ├── Loads CSV with encoding detection                   │
│     ├── Constructs evaluation prompt per conversation        │
│     └── Calls Ollama (Llama 3.3 70B) with:                  │
│           ├── System prompt (evaluator role)                 │
│           └── Detailed Calgary-Cambridge eval prompt         │
│                with scoring rubrics & worked examples        │
│         │                                                   │
│         ▼                                                   │
│   Labeled CSV (6 binary columns added)                      │
└─────────────────────┬───────────────────────────────────────┘
                      │
                      ▼
┌─────────────────────────────────────────────────────────────┐
│                  Phase 2: Fine-Tuning                        │
│                                                             │
│   Labeled CSV                                               │
│         │                                                   │
│         ▼                                                   │
│   DataClass                                                 │
│     ├── Tokenizes with BERT tokenizer (max_length=512)      │
│     └── Splits: 80% train / 10% val / 10% test             │
│         │                                                   │
│         ▼                                                   │
│   MultiTaskBertClass (custom model)                         │
│     ├── Shared BERT encoder (distilbert-base-uncased)       │
│     └── 6 independent classification heads (→ 3 classes)    │
│         │                                                   │
│         ▼                                                   │
│   MultiTaskTrainer (custom HF Trainer)                      │
│     ├── Custom loss: sum of 6 CrossEntropy losses           │
│     ├── MLflow experiment tracking                          │
│     ├── Early stopping (patience=3)                         │
│     └── Weighted F1 per task as metrics                     │
│         │                                                   │
│         ▼                                                   │
│   Saved model + tokenizer + MLflow artifacts                │
└─────────────────────────────────────────────────────────────┘
```

---

## Repository Structure

```
Intern-Project/
├── README.md
├── requirements.txt
├── .gitignore                          # Ignores mlruns/ and results/
│
└── src/
    ├── __init__.py
    │
    ├── label-data/                     # Phase 1: LLM-based labeling
    │   ├── __init__.py
    │   ├── data_ingest_and_label.py    # Core DataLabel class
    │   │
    │   ├── prompts/
    │   │   ├── system_prompt.py        # Evaluator role definition
    │   │   ├── conversation_eval_prompt.py   # Scoring rubric (shorter version)
    │   │   └── conversation_eval_prompt      # Extended rubric with detailed examples
    │   │
    │   └── data_source/                # Conversation datasets            
    │
    └── fine-tune/                      # Phase 2: BERT fine-tuning
        ├── __init__.py
        └── fine-tuning/
            ├── __init__.py
            ├── load_and_prepare_data.py     # Data loading, tokenization, train/val/test split
            ├── load_model.py                # MultiTaskBertClass architecture
            ├── metrics.py                   # Weighted F1 computation per task
            └── trainer.py                   # Training loop, MLflow logging, data collator
```

---

## Phase 1 — LLM-Based Data Labeling

### How It Works

The `DataLabel` class in `data_ingest_and_label.py` orchestrates the labeling pipeline:

1. **Load** a CSV of doctor-patient conversation transcripts (with automatic encoding detection).
2. **For each conversation**, construct a prompt by combining the Calgary-Cambridge evaluation rubric with the conversation text.
3. **Send to Ollama** running Llama 3.3 70B locally, requesting structured JSON output at temperature 0 for consistency.
4. **Parse** the JSON response into six binary columns and append to the DataFrame.
5. **Save** the enriched CSV.

### The Evaluation Prompt

The prompt engineering is a core part of this project. The evaluation prompt (`conversation_eval_prompt.py`) includes:

- Explicit scoring rubrics for all six dimensions with clear criteria for 0 vs. 1.
- **Grounding examples** pulled from real clinical conversations showing what each score looks like in practice.
- "Key distinctions" sections addressing common edge cases (e.g., "What brings you in?" alone does NOT count as agenda setting).
- A fully worked example showing the scoring process applied to a complete conversation.
- Instructions to score on **communicative function**, not keyword matching — important because real transcripts contain filler words, informal language, and interruptions.

### Ollama Configuration

The labeling uses these Ollama settings:

- **Model**: `llama3.3:70b`
- **Temperature**: `0` (deterministic output for consistency)
- **Context window**: `12,000` tokens (accommodates long conversations)
- **Output format**: `json` (structured output enforcement)

---

## Phase 2 — Multi-Task BERT Fine-Tuning

### Model Architecture (`load_model.py`)

`MultiTaskBertClass` extends `BertPreTrainedModel` with a shared-encoder, multi-head design:

- **Backbone**: `distilbert-base-uncased` (BERT encoder producing pooled [CLS] representations).
- **Classification heads**: Six independent `nn.Linear(hidden_size, 3)` layers — one per Calgary-Cambridge dimension. **Note**: Since labels are binary (0/1), these should ideally be `nn.Linear(hidden_size, 2)`. See [Key Design Decisions](#key-design-decisions).
- **Dropout**: Applied to the pooled output before the classification heads (uses BERT's configured dropout rate).
- **Loss**: Sum of six `CrossEntropyLoss` values — one per task. All tasks contribute equally.

### Data Pipeline (`load_and_prepare_data.py`)

The `DataClass` handles data preparation:

1. Loads the labeled CSV using HuggingFace `datasets`.
2. Tokenizes the `conversation` column with the BERT tokenizer (padding to `max_length=512`, truncation enabled).
3. Splits into **train (80%) / validation (10%) / test (10%)** using `train_test_split` with a fixed random seed (42).

### Training Configuration (`trainer.py`)

The training setup includes several custom components:

**`MultiTaskDataCollator`**: Maps the six Calgary-Cambridge label columns from the dataset into the model's expected `calcam1_labels` through `calcam6_labels` format, converting everything to tensors.

**`MultiTaskTrainer`**: Extends HuggingFace's `Trainer` with:
- Custom `compute_loss` that extracts the six label sets from inputs and passes them to the model.
- Custom `prediction_step` that returns all six sets of logits and labels for metric computation.

**`MLflowLoggingCallback`**: Logs all training and evaluation metrics to MLflow at each step/epoch.

**Hyperparameters**:

| Parameter | Value |
|-----------|-------|
| Base model | `distilbert-base-uncased` |
| Epochs | 1 |
| Batch size | 4 (effective 8 with gradient accumulation) |
| Learning rate | 2e-5 |
| LR scheduler | Linear with 5% warmup |
| Weight decay | 0.01 |
| Max gradient norm | 1.0 |
| Early stopping | Patience of 3 epochs |
| Best model metric | `eval_f1_calcam1` |

### Metrics (`metrics.py`)

Evaluation computes **weighted F1 score** for each of the six tasks independently, using `evaluate.load('f1')`. This gives a per-task performance breakdown: `f1_calcam1` through `f1_calcam6`.

---

## Data Sources

| File | Rows | Description |
|------|------|-------------|
| `ABIM_BehaviorAnalysis_medical_conversations.csv` | ~163K | Full corpus of medical conversation transcripts |
| `AnalysisABIM_BehaviorConvos.csv` | ~3.1K | Curated subset used as input to the labeling pipeline |
| `gpt-3.5_sampled.csv` | ~181 | Synthetically generated conversations from GPT-3.5 |
| `labeled_conversations_first10.csv` | ~606 | Partial labeling run output (with Calgary-Cambridge scores) |
| `labeled_conversations_first20.csv` | ~3.1K | Full labeling run output (with Calgary-Cambridge scores) |

---

## Setup & Installation

### Prerequisites

- **Python 3.10+**
- **Ollama** installed and running locally (for Phase 1 labeling) — [install guide](https://ollama.ai)
- **GPU recommended** for Phase 2 fine-tuning (CUDA-compatible)

### Install Dependencies

```bash
pip install -r requirements.txt
```

The `requirements.txt` includes:

```
pandas
transformers
requests
ollama
mlflow
torch
tqdm
datasets
```

You will also need `scikit-learn` and `evaluate` (used in the fine-tuning code but not listed in requirements):

```bash
pip install scikit-learn evaluate
```

### Pull the Ollama Model (Phase 1 only)

```bash
ollama pull llama3.3:70b
```

---

## Usage

### Phase 1: Label Conversations

```python
from src.label_data.data_ingest_and_label import DataLabel
from src.label_data.prompts.conversation_eval_prompt import CONVERSATION_EVAL_PROMPT
from src.label_data.prompts.system_prompt import SYSTEM_PROMPT

labeler = DataLabel(
    path_to_data="path/to/conversations.csv",
    output_path="path/to/labeled_output.csv",
    model="llama3.3:70b",
    system_prompt=SYSTEM_PROMPT,
    conversation_eval_prompt=CONVERSATION_EVAL_PROMPT
)

# Label all conversations (or pass limit=N for a subset)
labeled_df = labeler.load_and_label_conversations_together(limit=None)
```

**Note**: Labeling ~3K conversations with a 70B model takes significant time. Use `limit` for testing.

### Phase 2: Fine-Tune the BERT Model

The training script in `trainer.py` is currently configured to run as a module-level script. Update the `data_path` in the `DataClass` instantiation to point to your labeled CSV, then run:

```bash
cd src/fine-tune
python -m fine-tuning.trainer
```

The training pipeline will:
1. Load and tokenize the labeled conversations.
2. Train the multi-task BERT model with MLflow tracking.
3. Evaluate on validation and test sets.
4. Save the model, tokenizer, and all artifacts to `./results/experiment/`.

---

## Experiment Tracking (MLflow)

All training runs are tracked via MLflow, stored locally in `./mlruns/` (gitignored).

**Logged parameters**: model name, batch size, learning rate, train/val/test sizes, total/trainable parameter counts.

**Logged metrics**: Per-epoch training loss, evaluation loss, weighted F1 for all six tasks, final test metrics.

**Logged artifacts**: Trained model weights, tokenizer, training outputs.

To view past experiments:

```bash
mlflow ui
```

Then navigate to `http://localhost:5000` in your browser.

---

## Key Design Decisions

**Why LLM labeling → BERT fine-tuning?** Running a 70B parameter model on every conversation at inference time is expensive and slow. Using the LLM to generate high-quality training labels, then distilling that knowledge into a lightweight BERT model (~66M parameters) gives you fast, cheap inference at scale while leveraging LLM-quality understanding during the labeling phase.

**Why binary (0/1) scoring?** The Calgary-Cambridge dimensions are evaluated as "present" vs "absent" — this maps naturally to a binary classification task and reduces ambiguity in the labeling prompt compared to finer-grained Likert scales.

**Output classes**: The labels are strictly binary (0 or 1). 
**Why sum-of-losses?** Each task's CrossEntropyLoss is summed with equal weighting. This is a simple but effective approach for multi-task learning when tasks are of similar difficulty and importance.

**Why distilbert-base-uncased?** It offers a good balance of speed and quality for a fine-tuning base. 

---

## Future Work & Known Limitations

- **Missing dependencies in requirements.txt**: `scikit-learn` and `evaluate` are used but not listed.
- **Hardcoded paths**: The `trainer.py` and `data_ingest_and_label.py` have absolute paths from the development environment (DGX Spark workspace). These need to be parameterized or made relative.
- **Token truncation**: Conversations are truncated to 512 tokens. Long conversations may lose critical closing/summary content that appears at the end. Consider using a model with a longer context window (e.g., Longformer) or chunking strategies.
- **Label quality validation**: There is no inter-rater reliability analysis comparing LLM labels against human expert annotations. Adding a human-labeled gold standard subset would strengthen confidence in the training data.
- **Class imbalance**: If certain dimensions are rarely present/absent in the data, class-weighted loss or oversampling could improve performance.
- **Single epoch training**: The current config trains for only 1 epoch. Increasing this (with early stopping already configured) may improve convergence.
- **Prompt versioning**: There are two versions of the evaluation prompt (a shorter `.py` version and a longer raw file). Consolidating to a single, versioned prompt would reduce confusion.



### Execution: run it as a module from the root folder. python -m src.....
