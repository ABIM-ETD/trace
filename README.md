# Calgary-Cambridge Clinical Conversation Evaluation Pipeline

An end-to-end ML pipeline that automatically evaluates doctor-patient conversations against the [Calgary-Cambridge Guide](https://www.skillscascade.com/handouts/CalgaryCambridgeGuide.pdf) — a gold-standard framework for clinical communication. The system uses LLM-based labeling (Llama 3.3 70B via Ollama) to score **985 clinical conversations** across six communication dimensions, then distills that knowledge into a lightweight multi-task BERT classifier for fast, scalable inference.

**Mean F1 on test set: 0.812**

<p align="center">
  <img src="src/label-data/test_f1_bar_chart.png" alt="Test Set F1 Scores" width="700"/>
</p>

---

## Table of Contents

- [Background & Motivation](#background--motivation)
- [What is the Calgary-Cambridge Guide?](#what-is-the-calgary-cambridge-guide)
- [Pipeline Architecture](#pipeline-architecture)
- [Repository Structure](#repository-structure)
- [Dataset](#dataset)
- [Phase 1 — LLM-Based Data Labeling](#phase-1--llm-based-data-labeling)
- [Phase 2 — Multi-Task BERT Fine-Tuning](#phase-2--multi-task-bert-fine-tuning)
- [Results](#results)
- [Setup & Installation](#setup--installation)
- [Usage](#usage)
- [Experiment Tracking (MLflow)](#experiment-tracking-mlflow)
- [Key Design Decisions](#key-design-decisions)
- [Future Work & Known Limitations](#future-work--known-limitations)

---

## Background & Motivation

ABIM (American Board of Internal Medicine) uses clinical conversations — both real encounters and physician-acted simulations — for medical education and assessment. Evaluating the *communication quality* of these conversations is critical for training effective physicians, but doing it manually is expensive and slow.

This project automates that evaluation with a two-phase approach:

1. **Label**: Use a 70B-parameter LLM to score 985 conversations with carefully engineered, per-dimension prompts grounded in the Calgary-Cambridge framework.
2. **Distill**: Fine-tune a lightweight BERT model (~110M parameters) on those labels so that inference is fast, cheap, and deployable without GPU infrastructure.

The result is a model that can classify a new conversation across all six communication dimensions in milliseconds, compared to minutes per conversation with the LLM.

---

## What is the Calgary-Cambridge Guide?

The Calgary-Cambridge Guide is a widely adopted framework for structuring medical consultations. This project evaluates six core dimensions, each scored as **0 (Absent)** or **1 (Present)**:

| Dimension | Column | What It Measures |
|-----------|--------|------------------|
| **Opening** | `cc_opening` | Does the doctor greet the patient and build rapport before clinical content? |
| **Agenda Setting** | `cc_agenda_set` | Does the doctor establish the visit scope and invite additional concerns? |
| **Patient Narrative** | `cc_patient_narrative_supported` | Is the patient given space to tell their story in their own words? |
| **Structure & Signposting** | `cc_structure_signposting` | Does the doctor announce transitions and organize the clinical exploration? |
| **Summary & Checkback** | `cc_summary_checkback` | Does the doctor summarize findings and check for understanding? |
| **Closing & Next Steps** | `cc_closing_next_steps` | Does the doctor propose a plan, follow-up, or provide closure? |

Each dimension is independently scored — a conversation can score 1 on closing but 0 on summary. Scoring is based on **communicative function and intent**, not keyword matching.

A parallel **nurse evaluation pipeline** is also included, evaluating an additional NURSE framework dimension: **Exploring the Emotion (E)** — whether the clinician actively digs deeper into the patient's emotional experience.

---

## Pipeline Architecture

```
┌──────────────────────────────────────────────────────────────────┐
│                     Phase 1: Data Labeling                       │
│                                                                  │
│   985 Conversations (CSV)                                        │
│   ├── 402 real clinical encounters (VHA)                         │
│   ├── 321 simulated (ACI-Bench)                                  │
│   ├── 213 simulated (Respiratory Cases)                          │
│   └── 46 simulated (Musculoskeletal Cases)                       │
│         │                                                        │
│         ▼                                                        │
│   6 × DataLabel scripts (one per dimension)                      │
│     ├── Each loads the full conversation corpus                  │
│     ├── Constructs a dimension-specific evaluation prompt        │
│     └── Calls Ollama (Llama 3.3 70B) at temperature=0           │
│           ├── System prompt: evaluator role definition            │
│           └── Detailed rubric with worked examples               │
│         │                                                        │
│         ▼                                                        │
│   6 labeled CSVs → merged into merged_dataset_clean.csv (972)    │
└──────────────────────┬───────────────────────────────────────────┘
                       │
                       ▼
┌──────────────────────────────────────────────────────────────────┐
│                    Phase 2: Fine-Tuning                           │
│                                                                  │
│   merged_dataset_clean.csv (972 conversations)                   │
│   └── Filters out REAL encounters → trains on simulated only     │
│         │                                                        │
│         ▼                                                        │
│   DataClass                                                      │
│     ├── Tokenizes with BERT tokenizer (max_length=512)           │
│     └── Stratified split: 80% train / 10% val / 10% test        │
│         │                                                        │
│         ▼                                                        │
│   MultiTaskBertClass                                             │
│     ├── Shared BERT encoder (bert-base-uncased)                  │
│     ├── Dropout layer                                            │
│     └── 6 independent binary classification heads                │
│         │                                                        │
│         ▼                                                        │
│   MultiTaskTrainer (custom HuggingFace Trainer)                  │
│     ├── Balanced class weights per head                          │
│     ├── Averaged CrossEntropy loss across 6 tasks                │
│     ├── MLflow experiment tracking                               │
│     └── Early stopping (patience=3, metric=eval_f1_mean)         │
│         │                                                        │
│         ▼                                                        │
│   Saved model + tokenizer + confusion matrices + F1 charts       │
└──────────────────────────────────────────────────────────────────┘
```

---

## Repository Structure

```
Intern-Project/
├── README.md
├── requirements.txt
│
└── src/
    ├── __init__.py
    │
    ├── label-data/                                    # Phase 1: LLM-based labeling
    │   ├── __init__.py
    │   │
    │   ├── calgary_files/                             # One labeling script per dimension
    │   │   ├── data_ingest_and_label_cc_opening.py
    │   │   ├── data_ingest_and_label_cc_closing.py
    │   │   ├── data_ingest_and_label_agenda_setting.py
    │   │   ├── data_ingest_and_label_patient_narrative.py
    │   │   ├── data_ingest_and_label_signposting.py
    │   │   └── data_ingest_and_label_summary_checkback.py
    │   │
    │   ├── calgary_prompts/                           # Dimension-specific evaluation prompts
    │   │   ├── __init__.py
    │   │   ├── system_prompt.py                       # Shared evaluator role definition
    │   │   ├── conversation_eval_prompt_cc_opening.py
    │   │   ├── conversation_eval_prompt_cc_closing.py
    │   │   ├── conversation_eval_prompt_agenda_setting.py
    │   │   ├── conversation_eval_prompt_patient_narrative.py
    │   │   ├── conversation_eval_prompt_signposting.py
    │   │   └── conversation_eval_prompt_summary_checkback.py
    │   │
    │   ├── calgary_data_files/                        # Source data + labeled outputs
    │   │   ├── __init__.py
    │   │   ├── ABIM_BehaviorAnalysis_medical_conversations.csv    # 985 conversations
    │   │   ├── AnalysisABIM_BehaviorConvos.csv                    # 20-conversation test subset
    │   │   ├── labeled_conversations_*_final.csv                  # Per-dimension labeled outputs
    │   │   ├── merged_dataset.csv                                 # All 6 dimensions merged
    │   │   └── merged_dataset_clean.csv                           # Cleaned merge (972 rows)
    │   │
    │   ├── nurse_files/                               # Nurse EXPLORE dimension labeling
    │   │   └── data_ingest_and_label_n.py
    │   │
    │   ├── nurse_prompts/                             # NURSE framework prompts
    │   │   ├── system_prompt.py
    │   │   └── conversation_eval_prompt_n.py
    │   │
    │   ├── nurse_data_files/                          # Nurse pipeline data
    │   │   ├── AnalysisABIM_BehaviorConvos.csv
    │   │   └── labeled_convos_n_20.csv
    │   │
    │   ├── confusion_matrices.png                     # Test set confusion matrices
    │   └── test_f1_bar_chart.png                      # Per-task F1 bar chart
    │
    └── fine-tune/                                     # Phase 2: BERT fine-tuning
        ├── __init__.py
        │
        ├── fine-tuning/                               # Primary BERT model
        │   ├── __init__.py
        │   ├── load_and_prepare_data.py               # DataClass: tokenization + stratified split
        │   ├── load_model.py                          # MultiTaskBertClass: BERT + 6 binary heads
        │   ├── metrics.py                             # Weighted F1 computation per task
        │   └── trainer.py                             # Training loop, MLflow, confusion matrices
        │
        └── fine-tuning-longformer/                    # Experimental Longformer variant
            ├── load_and_prepare_data.py
            ├── load_model.py                          # MultiTaskLongformerClass (4096 tokens)
            ├── metrics.py
            ├── trainer.py
            └── trainer1.py
```

---

## Dataset

The project uses **985 doctor-patient conversation transcripts** sourced from multiple clinical datasets. The conversations include both real clinical encounters and physician-acted simulations:

| Source | Code | Conversations | Type |
|--------|------|:------------:|------|
| Veterans Health Administration | VHA | 402 | Real clinical encounters |
| ACI-Bench | ACI | 321 | Simulated by physicians |
| Respiratory Cases | RES | 213 | Simulated by physicians |
| Musculoskeletal Cases | MSK | 46 | Simulated by physicians |
| **Total** | | **985** | |

After labeling and merging across all six dimensions, **972 conversations** remain in the cleaned dataset (`merged_dataset_clean.csv`). During fine-tuning, the REAL (VHA) conversations are filtered out, and the model trains exclusively on simulated conversations to keep the training data aligned with the ABIM evaluation domain.

**Key data files:**

| File | Conversations | Description |
|------|:------------:|-------------|
| `ABIM_BehaviorAnalysis_medical_conversations.csv` | 985 | Full corpus of conversation transcripts |
| `AnalysisABIM_BehaviorConvos.csv` | 20 | Small test subset (5 per source) |
| `labeled_conversations_*_final.csv` | 985 each | Per-dimension labeled outputs (6 files) |
| `merged_dataset_clean.csv` | 972 | All dimensions merged; input to fine-tuning |
| `labeled_convos_n_20.csv` | 20 | Nurse EXPLORE dimension (pilot run) |

---

## Phase 1 — LLM-Based Data Labeling

### How It Works

Each of the six Calgary-Cambridge dimensions has its own dedicated labeling script and prompt. For each dimension:

1. **Load** the full 985-conversation CSV (with automatic encoding detection for mixed-encoding files).
2. **For each conversation**, construct a prompt by combining the dimension-specific rubric with the conversation text.
3. **Send to Ollama** running Llama 3.3 70B locally, requesting structured JSON output at temperature 0 for deterministic consistency.
4. **Parse** the JSON response into a binary column (0 or 1) and append to the DataFrame.
5. **Save** the enriched CSV.

### The Evaluation Prompts

The prompt engineering is a core part of this project. Each dimension's evaluation prompt includes:

- A clear definition of what the dimension measures and where in the conversation to look.
- A rubric checklist with concrete examples of what counts and what doesn't.
- Explicit scoring rules for 0 vs. 1, including edge cases.
- "Key distinctions" sections addressing common pitfalls (e.g., "What brings you in?" alone does NOT count as agenda setting — it must also invite additional concerns).
- Instructions to score on **communicative function and intent**, not keyword matching — critical because real transcripts contain filler words, informal language, and interruptions.

### Ollama Configuration

| Setting | Value |
|---------|-------|
| Model | `llama3.3:70b` |
| Temperature | `0` (deterministic) |
| Context window | `12,000` tokens |
| Output format | `json` (structured enforcement) |

### Nurse Pipeline

A separate pipeline evaluates the **NURSE Explore** dimension — whether the clinician actively explores the patient's emotional experience beyond just naming it. This uses a different prompt optimized for the NURSE framework's "E" (Explore) component and has been piloted on 20 conversations.

---

## Phase 2 — Multi-Task BERT Fine-Tuning

### Model Architecture

`MultiTaskBertClass` extends HuggingFace's `BertPreTrainedModel`:

- **Encoder**: `bert-base-uncased` (shared across all tasks)
- **Dropout**: Applied to pooled output (uses BERT's configured dropout rate)
- **Classification heads**: 6 independent `nn.Linear(768, 2)` layers — one per Calgary-Cambridge dimension
- **Loss**: Balanced-weighted `CrossEntropyLoss` per head, averaged across all 6 tasks
- **Class weights**: Computed dynamically from training data using `sklearn`'s `compute_class_weight('balanced')`

### Data Preparation

The `DataClass` handles tokenization and splitting:

1. Loads `merged_dataset_clean.csv`.
2. Filters out `REAL` conversations (trains only on simulated data).
3. Stratified split by `dataset_name`: **80% train / 10% val / 10% test**.
4. Tokenizes with BERT tokenizer at `max_length=512` with padding and truncation.

### Training Configuration

| Parameter | Value |
|-----------|-------|
| Base model | `bert-base-uncased` |
| Epochs | 10 (with early stopping) |
| Batch size | 16 (effective 32 with gradient accumulation) |
| Learning rate | 2e-5 |
| LR scheduler | Linear with 5% warmup |
| Weight decay | 0.01 |
| Max gradient norm | 1.0 |
| Early stopping | Patience of 3, metric = `eval_f1_mean` |
| Class weights | Balanced (computed per task) |

### Custom Training Components

**`MultiTaskDataCollator`**: Maps the six label columns into the model's expected `calcam1_labels` through `calcam6_labels` format.

**`MultiTaskTrainer`**: Extends HuggingFace's `Trainer` with custom `compute_loss` and `prediction_step` methods that handle the multi-head label extraction.

**`MLflowLoggingCallback`**: Logs all metrics to MLflow at each training step and evaluation epoch.

### Longformer Variant (Experimental)

A `MultiTaskLongformerClass` variant is included in `fine-tuning-longformer/` that supports up to **4,096 tokens** — useful for longer conversations that get truncated at BERT's 512-token limit. This uses Longformer's global attention mechanism on the `[CLS]` token.

---

## Results

The BERT model achieves a **mean weighted F1 of 0.812** across all six dimensions on the held-out test set:

| Dimension | F1 Score |
|-----------|:--------:|
| Opening | 0.842 |
| Closing & Next Steps | 0.891 |
| Agenda Setting | 0.812 |
| Patient Narrative Supported | 0.766 |
| Structure & Signposting | 0.776 |
| Summary & Checkback | 0.785 |
| **Mean** | **0.812** |

<p align="center">
  <img src="src/label-data/confusion_matrices.png" alt="Confusion Matrices" width="700"/>
</p>

Closing & Next Steps performs best (F1 = 0.891), likely because closing patterns are linguistically distinctive. Patient Narrative and Signposting are harder to detect — they involve subtler conversational dynamics.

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

The `requirements.txt` includes: `pandas`, `transformers`, `requests`, `ollama`, `mlflow`, `torch`, `tqdm`, `datasets`.

You'll also need these (used in code but not listed in requirements):

```bash
pip install scikit-learn evaluate matplotlib
```

### Pull the Ollama Model (Phase 1 only)

```bash
ollama pull llama3.3:70b
```

---

## Usage

### Phase 1: Label Conversations

Each dimension has its own script. Example for the opening dimension:

```python
from src.label_data.calgary_files.data_ingest_and_label_cc_opening import DataLabel
from src.label_data.calgary_prompts.conversation_eval_prompt_cc_opening import CONVERSATION_EVAL_PROMPT
from src.label_data.calgary_prompts.system_prompt import SYSTEM_PROMPT

labeler = DataLabel(
    path_to_data="src/label-data/calgary_data_files/ABIM_BehaviorAnalysis_medical_conversations.csv",
    output_path="src/label-data/calgary_data_files/labeled_conversations_cc_opening_final.csv",
    model="llama3.3:70b",
    system_prompt=SYSTEM_PROMPT,
    conversation_eval_prompt=CONVERSATION_EVAL_PROMPT
)

labeled_df = labeler.load_and_label_conversations_together(limit=None)
```

Repeat for each dimension (agenda setting, patient narrative, signposting, summary/checkback, closing). Each script can run independently and in parallel.

**Note**: Labeling all 985 conversations with a 70B model takes significant time. Use `limit=N` for testing on a subset.

### Phase 2: Fine-Tune the BERT Model

Update the `data_path` in `trainer.py` to point to your `merged_dataset_clean.csv`, then run:

```bash
python -m src.fine-tune.fine-tuning.trainer
```

The training pipeline will:
1. Load and tokenize the labeled conversations.
2. Filter out REAL conversations and stratify-split into train/val/test.
3. Compute balanced class weights per dimension.
4. Train the multi-task BERT model with MLflow tracking.
5. Evaluate on test set and generate confusion matrices + F1 bar chart.
6. Save the model to `./results/experiment/final_model/` and tokenizer to `./results/experiment/tokenizer/`.

---

## Experiment Tracking (MLflow)

All training runs are tracked via MLflow, stored locally in `./mlruns/` (gitignored).

**Logged parameters**: model name, batch size, learning rate, effective batch size, train/val/test sizes, total/trainable parameter counts, class weights.

**Logged metrics**: Per-epoch training loss, evaluation loss, weighted F1 for all six tasks, mean F1, final test metrics.

**Logged artifacts**: Trained model weights, tokenizer, confusion matrix grid, F1 bar chart.

```bash
mlflow ui
# Then open http://localhost:5000
```

---

## Key Design Decisions

**Why LLM labeling → BERT fine-tuning?** Running a 70B model at inference time is expensive and slow. Using it to generate high-quality training labels, then distilling into BERT (~110M parameters) gives fast, cheap inference at scale while leveraging LLM-quality understanding during labeling.

**Why one script per dimension?** Each dimension's labeling script runs independently and in parallel. Prompts can evolve per-dimension without risk of cross-contaminating others, and a failure in one doesn't block the rest.

**Why binary (0/1) scoring?** Presence/absence maps cleanly to the Calgary-Cambridge "did this happen?" framing, reduces labeling ambiguity, and makes the training task well-defined.

**Why average the loss across heads?** Dividing the summed CrossEntropyLoss by 6 keeps loss magnitude stable regardless of head count and treats all six dimensions equally.

**Why balanced class weights?** Some dimensions are heavily skewed (e.g., most conversations have a closing but few have explicit agenda setting). Balanced weights prevent the model from defaulting to the majority class.

**Why filter REAL conversations during fine-tuning?** Real VHA clinical encounters differ in distribution from ABIM simulated conversations. Filtering them keeps training data aligned with the evaluation target domain.

**Why include a Longformer variant?** BERT truncates at 512 tokens. Many clinical conversations exceed this, potentially losing critical closing/summary content. The Longformer variant handles up to 4,096 tokens.

---

## Future Work & Known Limitations

- **Label quality validation**: No inter-rater reliability analysis comparing LLM labels against human expert annotations yet. Adding a human-labeled gold standard subset would strengthen confidence.
- **Token truncation**: The primary BERT model truncates at 512 tokens. The Longformer variant addresses this but hasn't been fully benchmarked.
- **Missing dependencies in `requirements.txt`**: `scikit-learn`, `evaluate`, and `matplotlib` are used but not listed.
- **Hardcoded paths**: `trainer.py` contains an absolute path from the DGX Spark development environment. This needs to be parameterized.
- **Prompt versioning**: Consolidating prompt iterations into a single versioned system would reduce confusion.
- **Nurse pipeline scale-up**: The NURSE Explore dimension has only been piloted on 20 conversations — scaling to the full corpus is a natural next step.
- **Cross-domain evaluation**: Testing on conversations from other clinical settings (e.g., telehealth, emergency) would assess generalizability.
