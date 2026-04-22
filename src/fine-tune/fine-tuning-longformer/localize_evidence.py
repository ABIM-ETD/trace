"""
localize_evidence.py
─────────────────────────────────────────────────────────────────────────────
Post-hoc evidence localization for the MultiTaskLongformerClass model.

For every conversation where the model predicts a Calgary-Cambridge dimension
as PRESENT (1), this script identifies WHICH [doctor] turn(s) drove that
prediction using leave-one-out attribution:

  1. Run inference on the full conversation  → baseline P(present) per dim.
  2. For each [doctor] turn, remove it and re-run inference.
  3. The turn(s) whose removal causes the largest drop in P(present) are
     written to an  <dim>_evidence  column in the output CSV.

No retraining required.

Usage
─────
    python localize_evidence.py \\
        --input  path/to/conversations.csv \\
        --output path/to/output_with_evidence.csv \\
        --model  /path/to/results/experiment/final_model \\
        --device cuda          # or cpu

The input CSV must have a  "conversation"  column whose values look like:
    [doctor] hi there. [patient] hi doc. [doctor] what brings you in?
"""

import re
import sys
import os
import argparse
from typing import List, Optional

import pandas as pd
import torch
import torch.nn.functional as F
from tqdm import tqdm
from transformers import AutoTokenizer

# ── make sure load_model.py (same directory) is importable ───────────────────
sys.path.insert(0, os.path.dirname(__file__))
from load_model import MultiTaskLongformerClass  # noqa: E402


# ─── Constants ───────────────────────────────────────────────────────────────

# Label order must match trainer.py  label_names
DIMENSIONS: List[str] = [
    'cc_opening',                      # CalCam1
    'cc_closing_next_steps',           # CalCam2
    'cc_agenda_set',                   # CalCam3
    'cc_patient_narrative_supported',  # CalCam4
    'cc_structure_signposting',        # CalCam5
    'cc_summary_checkback',            # CalCam6
]

# Minimum confidence drop (baseline − modified) to count a turn as evidence.
# Turns below this threshold are ignored unless no turn clears the bar,
# in which case the single highest-drop turn is returned as a fallback.
DROP_THRESHOLD: float = 0.05

# Must match what was used during training (load_and_prepare_data.py)
MAX_LENGTH: int = 4096


# ─── Model loading ───────────────────────────────────────────────────────────

def load_model_and_tokenizer(model_path: str, device: str):
    tokenizer = AutoTokenizer.from_pretrained(model_path)
    model = MultiTaskLongformerClass.from_pretrained(model_path, class_weights=None)
    model.eval()
    model.to(device)
    return model, tokenizer


# ─── Inference helper ────────────────────────────────────────────────────────

def run_inference(model, tokenizer, text: str, device: str) -> List[float]:
    """
    Tokenize *text* and return P(present=1) for each of the 6 dimensions.
    Returns a list of 6 floats in DIMENSIONS order.
    """
    enc = tokenizer(
        text,
        return_tensors='pt',
        max_length=MAX_LENGTH,
        truncation=True,
        padding='max_length',
    )
    input_ids = enc['input_ids'].to(device)
    attention_mask = enc['attention_mask'].to(device)

    # Longformer requires global attention on [CLS] (index 0)
    global_attention_mask = torch.zeros_like(input_ids)
    global_attention_mask[:, 0] = 1

    with torch.no_grad():
        outputs = model(
            input_ids=input_ids,
            attention_mask=attention_mask,
            global_attention_mask=global_attention_mask,
        )

    # outputs = (loss=None, logits_dim1, ..., logits_dim6)
    probs = []
    for logits in outputs[1:]:
        p = F.softmax(logits, dim=-1)[0]  # shape [2]
        probs.append(p[1].item())          # P(class=1 / present)
    return probs                           # length 6


# ─── Conversation parsing ─────────────────────────────────────────────────────

def parse_doctor_turns(conversation: str) -> List[dict]:
    """
    Split a conversation into its [doctor] turns.
    Returns a list of dicts, one per doctor turn, in order:
        {'text': <turn content>, 'full_segment': '[doctor] <turn content>'}
    """
    # Split on speaker tags, keeping the tags as delimiters
    parts = re.split(r'(\[doctor\]|\[patient\])', conversation)
    turns = []
    i = 1
    while i < len(parts) - 1:
        speaker = parts[i].strip()
        content = parts[i + 1].strip() if i + 1 < len(parts) else ''
        if speaker == '[doctor]' and content:
            turns.append({
                'text': content,
                'full_segment': f'[doctor] {content}',
            })
        i += 2
    return turns


def remove_turn(conversation: str, full_segment: str) -> str:
    """Remove one [doctor] segment from the conversation string."""
    modified = conversation.replace(full_segment, '', 1)
    return re.sub(r'\s+', ' ', modified).strip()


# ─── Leave-one-out localization ───────────────────────────────────────────────

def find_evidence(
    model,
    tokenizer,
    conversation: str,
    dim_idx: int,
    baseline_p: float,
    device: str,
) -> Optional[str]:
    """
    For a conversation where dimension *dim_idx* is predicted positive, find
    which [doctor] turn(s) are responsible.

    Returns a pipe-separated string of turn texts sorted by impact, or None
    if the conversation has no doctor turns.
    """
    doctor_turns = parse_doctor_turns(conversation)
    if not doctor_turns:
        return None

    drop_scores = []
    for turn in doctor_turns:
        modified = remove_turn(conversation, turn['full_segment'])
        mod_probs = run_inference(model, tokenizer, modified, device)
        drop = baseline_p - mod_probs[dim_idx]   # positive → removing this turn hurt
        drop_scores.append((drop, turn['text']))

    # Keep turns above the threshold
    evidence = [(drop, text) for drop, text in drop_scores if drop > DROP_THRESHOLD]

    if not evidence:
        # Fallback: return the single turn with the largest drop (even if small)
        evidence = [max(drop_scores, key=lambda x: x[0])]

    evidence.sort(key=lambda x: x[0], reverse=True)
    return ' | '.join(text for _, text in evidence)


# ─── Main pipeline ────────────────────────────────────────────────────────────

def process_dataframe(
    model,
    tokenizer,
    df: pd.DataFrame,
    device: str,
) -> pd.DataFrame:
    """
    Adds <dim>_evidence columns to *df* for every dimension predicted positive.
    Rows predicted negative (0) get None in the evidence column.
    """
    for dim in DIMENSIONS:
        df[f'{dim}_evidence'] = None

    for idx, row in tqdm(df.iterrows(), total=len(df), desc='Localizing evidence'):
        conversation = row['conversation']

        try:
            baseline_probs = run_inference(model, tokenizer, conversation, device)
        except Exception as exc:
            print(f'\n[row {idx}] inference failed: {exc}')
            continue

        for dim_idx, dim in enumerate(DIMENSIONS):
            baseline_p = baseline_probs[dim_idx]
            if baseline_p < 0.5:
                # Predicted absent — no evidence to find
                continue
            try:
                evidence = find_evidence(
                    model, tokenizer, conversation, dim_idx, baseline_p, device
                )
                df.at[idx, f'{dim}_evidence'] = evidence
            except Exception as exc:
                print(f'\n[row {idx}] evidence search failed for {dim}: {exc}')

    return df


# ─── Entry point ──────────────────────────────────────────────────────────────

def main() -> None:
    parser = argparse.ArgumentParser(
        description='Add evidence columns showing WHERE the model detected each '
                    'Calgary-Cambridge behavior in the doctor\'s dialogue.'
    )
    parser.add_argument(
        '--input', required=True,
        help='CSV with a "conversation" column.'
    )
    parser.add_argument(
        '--output', required=True,
        help='Output CSV path (adds <dim>_evidence columns).'
    )
    parser.add_argument(
        '--model',
        default=os.path.join(
            os.path.dirname(__file__), '..', '..', '..', 'results', 'experiment', 'final_model'
        ),
        help='Path to the saved MultiTaskLongformerClass model directory. '
             'Defaults to results/experiment/final_model relative to project root.'
    )
    parser.add_argument(
        '--device',
        default='cuda' if torch.cuda.is_available() else 'cpu',
        help='Compute device (cuda or cpu). Defaults to cuda if available.'
    )
    parser.add_argument(
        '--limit', type=int, default=None,
        help='Process only the first N rows (useful for testing).'
    )
    args = parser.parse_args()

    print(f'Device : {args.device}')
    print(f'Model  : {os.path.abspath(args.model)}')
    print(f'Input  : {args.input}')
    print(f'Output : {args.output}')

    model, tokenizer = load_model_and_tokenizer(args.model, args.device)

    df = pd.read_csv(args.input)
    if args.limit:
        df = df.head(args.limit)
    print(f'Loaded {len(df)} conversations.')

    df = process_dataframe(model, tokenizer, df, args.device)

    df.to_csv(args.output, index=False)
    print(f'\nDone. Evidence columns added and saved to {args.output}')
    print('New columns:')
    for dim in DIMENSIONS:
        n_found = df[f'{dim}_evidence'].notna().sum()
        print(f'  {dim}_evidence  ({n_found} rows with evidence)')


if __name__ == '__main__':
    main()
