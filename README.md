<p align="center">
  <img src="https://img.shields.io/badge/Python-3.10+-3776AB?style=for-the-badge&logo=python&logoColor=white" alt="Python">
  <img src="https://img.shields.io/badge/PyTorch-EE4C2C?style=for-the-badge&logo=pytorch&logoColor=white" alt="PyTorch">
  <img src="https://img.shields.io/badge/HuggingFace-FFD21E?style=for-the-badge&logo=huggingface&logoColor=black" alt="HuggingFace">
  <img src="https://img.shields.io/badge/MLflow-0194E2?style=for-the-badge&logo=mlflow&logoColor=white" alt="MLflow">
  <img src="https://img.shields.io/badge/Ollama-000000?style=for-the-badge&logo=ollama&logoColor=white" alt="Ollama">
</p>

<h1 align="center">🩺 Calgary-Cambridge Clinical Conversation Evaluator</h1>

<p align="center">
  <strong>An end-to-end ML pipeline that scores doctor-patient conversations<br>against the Calgary-Cambridge Guide — the gold standard for clinical communication.</strong>
</p>

<p align="center">
  <em>LLM-powered labeling → Multi-task BERT fine-tuning → Fast inference at scale</em>
</p>

---

## The Problem

The **American Board of Internal Medicine (ABIM)** uses simulated clinical conversations for physician training and assessment. Evaluating the *communication quality* of these encounters — not just clinical correctness — is critical for training effective doctors. But manual evaluation doesn't scale: there are **163,000+ conversations** in the corpus.

This project automates that evaluation by scoring conversations across **six structured communication dimensions** drawn from the [Calgary-Cambridge Guide](https://www.skillscascade.com/handouts/CalgaryCambridgeGuide.pdf), the most widely adopted framework for medical consultation structure worldwide.

## The Approach

The pipeline uses a two-phase **knowledge distillation** strategy:

```
Phase 1: Label                              Phase 2: Train
┌──────────────────────────┐                ┌──────────────────────────┐
│  Llama 3.3 70B (Ollama)  │   ──labels──▶  │  Multi-Task BERT (110M)  │
│  Slow, expensive, smart  │                │  Fast, cheap, scalable   │
│  ~minutes per conversation│                │  ~milliseconds per conv  │
└──────────────────────────┘                └──────────────────────────┘
```

Use a powerful LLM to generate high-quality training labels with carefully engineered prompts, then distill that understanding into a lightweight BERT model for production inference.

---

## What Gets Scored

Each conversation is independently evaluated across six dimensions. Every dimension receives a binary score: **1 (Present)** or **0 (Absent)**.

| # | Dimension | What It Measures |
|:-:|-----------|------------------|
| 1 | **Opening & Rapport** | Does the doctor greet the patient and build a human connection before clinical content? |
| 2 | **Agenda Setting** | Does the doctor establish the visit scope and invite additional concerns? |
| 3 | **Patient Narrative** | Is the patient given space to tell their story in their own words? |
| 4 | **Structure & Signposting** | Does the doctor announce transitions and organize the clinical exploration? |
| 5 | **Summary & Checkback** | Does the doctor summarize findings and verify understanding? |
| 6 | **Closing & Next Steps** | Does the doctor propose a plan, follow-up, or provide closure? |

> Scoring is based on **communicative function and intent**, not keyword matching — real transcripts contain filler words, informal language, and interruptions.

---

## Architecture

```
                         ┌─────────────────────────────────────────┐
                         │          PHASE 1 · DATA LABELING        │
                         │                                         │
                         │   Raw Conversations (163K transcripts)  │
                         │              │                          │
                         │              ▼                          │
                         │   DataLabel class                       │
                         │     ├─ CSV loading (auto-encoding)      │
                         │     ├─ Prompt construction per convo    │
                         │     └─ Ollama API call ───────────┐     │
                         │         ├─ System prompt (role)   │     │
                         │         ├─ Rubric + examples      │     │
                         │         └─ Temperature 0 (JSON)   │     │
                         │              │                    │     │
                         │              ▼                          │
                         │   Labeled CSV (6 binary columns)        │
                         └──────────────┬──────────────────────────┘
                                        │
                                        ▼
                         ┌─────────────────────────────────────────┐
                         │          PHASE 2 · FINE-TUNING          │
                         │                                         │
                         │   Labeled CSV                           │
                         │              │                          │
                         │              ▼                          │
                         │   DataClass                             │
                         │     ├─ BERT tokenization (512 tokens)   │
                         │     └─ Stratified 80/10/10 split        │
                         │              │                          │
                         │              ▼                          │
                         │   MultiTaskBertClass                    │
                         │     ├─ Shared BERT encoder              │
                         │     ├─ 6 independent binary heads       │
                         │     └─ Balanced class weights           │
                         │              │                          │
                         │              ▼                          │
                         │   MultiTaskTrainer                      │
                         │     ├─ Averaged CrossEntropy (6 tasks)  │
                         │     ├─ MLflow experiment tracking       │
                         │     ├─ Early stopping (patience=3)      │
                         │     └─ Weighted F1 per task              │
                         │              │                          │
                         │              ▼                          │
                         │   Saved model + artifacts + plots       │
                         └─────────────────────────────────────────┘
```

---

## Repository Structure

```
Intern-Project/
├── README.md
├── requirements.txt
│
└── src/
    ├── label-data/                          # ── Phase 1: LLM Labeling ──
    │   │
    │   ├── calgary_files/                   # Labeling scripts (one per dimension)
    │   │   ├── data_ingest_and_label_cc_opening.py
    │   │   ├── data_ingest_and_label_cc_closing.py
    │   │   ├── data_ingest_and_label_agenda_setting.py
    │   │   ├── data_ingest_and_label_patient_narrative.py
    │   │   ├── data_ingest_and_label_signposting.py
    │   │   └── data_ingest_and_label_summary_checkback.py
    │   │
    │   ├── calgary_prompts/                 # Evaluation prompts & rubrics
    │   │   ├── system_prompt.py             # Evaluator role definition
    │   │   └── conversation_eval_prompt_*.py # Per-dimension scoring rubrics
    │   │
    │   ├── calgary_data_files/              # Datasets & labeled outputs
    │   │   ├── ABIM_BehaviorAnalysis_medical_conversations.csv  (163K rows)
    │   │   ├── AnalysisABIM_BehaviorConvos.csv                  (3.1K rows)
    │   │   ├── labeled_conversations_*_final.csv                (per-dimension)
    │   │   └── merged_dataset_clean.csv                         (training-ready)
    │   │
    │   ├── nurse_files/                     # Nurse conversation variant
    │   │   └── data_ingest_and_label_n.py
    │   ├── nurse_prompts/                   # Nurse-specific evaluation prompts
    │   └── nurse_data_files/                # Nurse conversation datasets
    │
    └── fine-tune/                           # ── Phase 2: Model Training ──
        │
        ├── fine-tuning/                     # BERT-based classifier
        │   ├── load_and_prepare_data.py     # Tokenization + stratified split
        │   ├── load_model.py                # MultiTaskBertClass (6-head BERT)
        │   ├── metrics.py                   # Weighted F1 per task
        │   └── trainer.py                   # Training loop + MLflow + visualization
        │
        └── fine-tuning-longformer/          # Longformer variant (4096 tokens)
            ├── load_model.py                # MultiTaskLongformerClass
            ├── load_and_prepare_data.py
            ├── metrics.py
            ├── trainer.py
            └── trainer1.py
```

---

## Phase 1 — LLM-Based Data Labeling

### How It Works

Each of the six Calgary-Cambridge dimensions has its own labeling script and evaluation prompt. The `DataLabel` class orchestrates the pipeline:

1. **Load** a CSV of conversation transcripts (with automatic encoding detection across UTF-8, Latin-1, CP1252, etc.)
2. **Construct** a per-conversation prompt combining the dimension-specific rubric with the transcript text
3. **Call Ollama** (Llama 3.3 70B) with structured JSON output at temperature 0
4. **Parse** the binary score and append to the DataFrame
5. **Save** the labeled CSV

### Prompt Engineering

The evaluation prompts are the backbone of labeling quality. Each dimension's prompt includes:

- **Explicit rubric checklists** with clear criteria for 0 vs. 1 scoring
- **Grounding examples** from real clinical conversations showing what each score looks like
- **Key distinctions** addressing common edge cases (e.g., *"What brings you in?"* alone does NOT constitute agenda setting)
- **A fully worked example** demonstrating the scoring process on a complete conversation
- **Function-over-form instructions** — score on communicative intent, not keyword matching

### Ollama Configuration

| Parameter | Value | Rationale |
|-----------|-------|-----------|
| Model | `llama3.3:70b` | Strong clinical reasoning ability |
| Temperature | `0` | Deterministic for labeling consistency |
| Context window | `12,000` tokens | Accommodates long transcripts |
| Output format | `json` | Enforced structured output |

---

## Phase 2 — Multi-Task BERT Fine-Tuning

### Model Architecture

**`MultiTaskBertClass`** — a shared BERT encoder with six independent binary classification heads:

```
                    Input Tokens
                        │
                        ▼
               ┌─────────────────┐
               │   BERT Encoder   │   (bert-base-uncased, 110M params)
               │   [CLS] pooling  │
               └────────┬────────┘
                        │
                    Dropout
                        │
            ┌───┬───┬───┼───┬───┬───┐
            ▼   ▼   ▼   ▼   ▼   ▼   ▼
          Head₁ Head₂ Head₃ Head₄ Head₅ Head₆
           │     │     │     │     │     │
           ▼     ▼     ▼     ▼     ▼     ▼
         Open  Close Agenda Narr. Sign. Summ.
```

Each head is a simple `Linear(hidden_size → 2)` layer. Loss is the **mean of six CrossEntropy losses** with per-task class balancing computed from training data.

### Longformer Variant

A `MultiTaskLongformerClass` is also included for handling longer conversations (up to 4,096 tokens vs. BERT's 512), using global attention on the `[CLS]` token.

### Training Configuration

| Parameter | Value |
|-----------|-------|
| Base model | `bert-base-uncased` |
| Epochs | 10 (early stopping, patience 3) |
| Batch size | 16 (effective 32 with gradient accumulation) |
| Learning rate | 2e-5 with linear warmup (5%) |
| Weight decay | 0.01 |
| Max gradient norm | 1.0 |
| Best model metric | `eval_f1_mean` |
| Class weights | Balanced (sklearn `compute_class_weight`) |

### Metrics & Evaluation

The pipeline computes **weighted F1** for each task independently and reports a mean across all six. Training produces:

- **Per-task F1 bar chart** — visualizes strengths and weaknesses across dimensions
- **Confusion matrices** — one per task on the held-out test set
- **Full MLflow tracking** — parameters, metrics, model artifacts, and plots

---

## Data Sources

| Dataset | Rows | Description |
|---------|-----:|-------------|
| `ABIM_BehaviorAnalysis_medical_conversations.csv` | ~163K | Full corpus of ABIM conversation transcripts |
| `AnalysisABIM_BehaviorConvos.csv` | ~3.1K | Curated subset used as labeling input |
| `labeled_conversations_*_final.csv` | ~163K each | Per-dimension labeled outputs |
| `merged_dataset_clean.csv` | ~157K | Merged and cleaned dataset ready for training |
| `labeled_convos_n_20.csv` | ~3.1K | Nurse conversation labels |

---

## Getting Started

### Prerequisites

- **Python 3.10+**
- **Ollama** installed and running locally — [install guide](https://ollama.ai) *(Phase 1 only)*
- **CUDA-compatible GPU** recommended for fine-tuning *(Phase 2)*

### Installation

```bash
# Clone the repository
git clone https://github.com/your-org/Intern-Project.git
cd Intern-Project

# Install dependencies
pip install -r requirements.txt

# Additional required packages (not in requirements.txt)
pip install scikit-learn evaluate matplotlib
```

### Pull the Ollama Model *(Phase 1 only)*

```bash
ollama pull llama3.3:70b
```

### Run Phase 1 — Label Conversations

```python
from src.label_data.calgary_files.data_ingest_and_label_cc_opening import DataLabel
from src.label_data.calgary_prompts.conversation_eval_prompt_cc_opening import CONVERSATION_EVAL_PROMPT
from src.label_data.calgary_prompts.system_prompt import SYSTEM_PROMPT

labeler = DataLabel(
    path_to_data="path/to/conversations.csv",
    output_path="path/to/labeled_output.csv",
    model="llama3.3:70b",
    system_prompt=SYSTEM_PROMPT,
    conversation_eval_prompt=CONVERSATION_EVAL_PROMPT
)

# Label all conversations (pass limit=N for testing)
labeled_df = labeler.load_and_label_conversations_together(limit=None)
```

> **Note:** Labeling ~163K conversations with a 70B model is time-intensive. Use `limit` for iterative testing.

### Run Phase 2 — Fine-Tune the Model

```bash
# Update the data_path in trainer.py to your labeled CSV, then:
cd src/fine-tune
python -m fine-tuning.trainer
```

The pipeline will tokenize, train with MLflow tracking, evaluate on test, generate plots, and save the model to `./results/experiment/`.

### View Experiments

```bash
mlflow ui
# Navigate to http://localhost:5000
```

---

## Design Decisions

**Why LLM → BERT distillation?** Running a 70B model per conversation at inference is prohibitively expensive. The LLM generates high-quality labels *once*, then a lightweight BERT model (~110M params) serves fast predictions at scale — milliseconds instead of minutes.

**Why per-dimension labeling scripts?** Each Calgary-Cambridge dimension has unique rubric criteria and edge cases. Dedicated prompts per dimension produce more accurate labels than a single monolithic prompt trying to score all six at once.

**Why binary scoring?** The Calgary-Cambridge dimensions map naturally to "present" vs. "absent." Binary classification reduces labeling ambiguity compared to Likert scales and simplifies the model architecture.

**Why balanced class weights?** Some dimensions are rarer than others in the corpus. Per-task class weighting (via `sklearn.compute_class_weight`) prevents the model from defaulting to the majority class.

**Why include a Longformer variant?** BERT truncates at 512 tokens. Long conversations may lose closing/summary content that appears at the end. Longformer handles up to 4,096 tokens with efficient attention.

---

## Known Limitations & Future Work

- **Missing dependencies** — `scikit-learn`, `evaluate`, and `matplotlib` are required but not listed in `requirements.txt`
- **Hardcoded paths** — Several scripts reference absolute DGX Spark workspace paths that need parameterization
- **Label quality validation** — No inter-rater reliability study comparing LLM labels vs. human expert annotations
- **Token truncation** — BERT's 512-token limit may miss critical closing/summary content in long conversations
- **Prompt versioning** — Multiple prompt versions exist; consolidating to a single versioned source would reduce confusion

---

## Tech Stack

| Component | Technology |
|-----------|------------|
| LLM Labeling | Ollama + Llama 3.3 70B |
| Tokenization & Base Model | HuggingFace Transformers (BERT / Longformer) |
| Training | PyTorch + HuggingFace Trainer |
| Experiment Tracking | MLflow |
| Data Processing | Pandas + scikit-learn |
| Metrics | HuggingFace Evaluate (weighted F1) |

---

<p align="center">
  <sub>Built for ABIM · Powered by the Calgary-Cambridge Guide</sub>
</p>
