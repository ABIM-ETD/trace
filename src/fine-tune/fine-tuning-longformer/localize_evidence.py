"""
localize_evidence.py
─────────────────────────────────────────────────────────────────────────────
Post-hoc evidence localization for the MultiTaskLongformerClass model.

For every conversation where the model predicts a Calgary-Cambridge dimension
as PRESENT (1), this script identifies WHICH [doctor] turn(s) drove that
prediction.  Two methods are available via --method:

  loo  (default)
  ──────────────────────────────────────────────────────────────────────────
  Leave-one-out attribution.  Removes each [doctor] turn and measures the
  drop in P(present); top-3 turns with the largest drops are returned.
  All N LOO variants are batched into a single forward pass per conversation.

  gradient  (faster on CPU)
  ──────────────────────────────────────────────────────────────────────────
  Gradient × Input saliency.  Runs one forward pass + one backward pass per
  positive dimension.  Token-level importance is computed as
      saliency = |grad(P(present)) × embedding|  summed over the hidden dim
  and then aggregated over each [doctor] turn's tokens.  Dimension-specific
  and ~N× faster than LOO on CPU (where N = number of doctor turns).

No retraining required.

Usage
─────
    python localize_evidence.py \\
        --input      path/to/conversations.csv \\
        --output     path/to/output_with_evidence.csv \\
        --model      /path/to/results/experiment/final_model \\
        --device     cpu               # or cuda
        --method     gradient          # or loo
        --batch-size 8                 # (loo only) texts per forward pass

The input CSV must have a  "conversation"  column whose values look like:
    [doctor] hi there. [patient] hi doc. [doctor] what brings you in?
"""

import re
import sys
import os
import argparse
from typing import Dict, List, Optional, Tuple

import pandas as pd
import torch
import torch.nn.functional as F
from tqdm import tqdm
from transformers import AutoTokenizer

# ── make sure load_model.py (same directory) is importable ───────────────────
sys.path.insert(0, os.path.dirname(__file__))
from load_model import MultiTaskLongformerClass  # noqa: E402


# ─── Constants ───────────────────────────────────────────────────────────────

DIMENSIONS: List[str] = [
    'cc_opening',
    'cc_closing_next_steps',
    'cc_agenda_set',
    'cc_patient_narrative_supported',
    'cc_structure_signposting',
    'cc_summary_checkback',
]

DROP_THRESHOLD: float = 0.05
MAX_LENGTH: int = 4096

# Number of texts to process in one GPU forward pass. Increase if you have
# more VRAM; decrease if you hit OOM.
INFERENCE_BATCH_SIZE: int = 8


# ─── Model loading ───────────────────────────────────────────────────────────

def load_model_and_tokenizer(model_path: str, device: str):
    tokenizer = AutoTokenizer.from_pretrained(model_path)
    model = MultiTaskLongformerClass.from_pretrained(model_path, class_weights=None)
    model.eval()
    model.to(device)
    return model, tokenizer


# ─── Batched inference ───────────────────────────────────────────────────────

def run_inference_batch(
    model,
    tokenizer,
    texts: List[str],
    device: str,
    batch_size: int = INFERENCE_BATCH_SIZE,
) -> List[List[float]]:
    """
    Tokenize a list of texts and return P(present=1) for each of the 6
    dimensions. Returns a list of length len(texts), each a list of 6 floats.

    Processes in chunks of *batch_size* to avoid OOM on large turn counts.
    Uses dynamic padding (pad to longest in mini-batch) for efficiency.
    """
    all_probs: List[List[float]] = []

    for start in range(0, len(texts), batch_size):
        chunk = texts[start : start + batch_size]

        enc = tokenizer(
            chunk,
            return_tensors='pt',
            max_length=MAX_LENGTH,
            truncation=True,
            padding=True,  # pad to longest in this chunk, not global max_length
        )
        input_ids = enc['input_ids'].to(device)
        attention_mask = enc['attention_mask'].to(device)

        global_attention_mask = torch.zeros_like(input_ids)
        global_attention_mask[:, 0] = 1

        with torch.no_grad():
            outputs = model(
                input_ids=input_ids,
                attention_mask=attention_mask,
                global_attention_mask=global_attention_mask,
            )

        # outputs = (loss=None, logits_dim1, ..., logits_dim6)
        # Each logits tensor: shape [chunk_size, 2]
        for i in range(input_ids.shape[0]):
            probs = [
                F.softmax(logits[i], dim=-1)[1].item()
                for logits in outputs[1:]
            ]
            all_probs.append(probs)

    return all_probs


# ─── Conversation parsing ─────────────────────────────────────────────────────

def parse_doctor_turns(conversation: str) -> List[dict]:
    """
    Split a conversation into its [doctor] turns.
    Returns a list of dicts per turn:
        {'text', 'full_segment', 'char_start', 'char_end'}
    char_start/end are character positions of full_segment in conversation.
    """
    parts = re.split(r'(\[doctor\]|\[patient\])', conversation)
    turns = []
    i = 1
    while i < len(parts) - 1:
        speaker = parts[i].strip()
        content = parts[i + 1].strip() if i + 1 < len(parts) else ''
        if speaker == '[doctor]' and content:
            turns.append({'text': content, 'full_segment': f'[doctor] {content}'})
        i += 2

    # Resolve character positions in order so duplicate turn texts are handled correctly
    search_start = 0
    for turn in turns:
        pos = conversation.find(turn['full_segment'], search_start)
        turn['char_start'] = pos
        turn['char_end'] = pos + len(turn['full_segment']) if pos != -1 else -1
        if pos != -1:
            search_start = pos + len(turn['full_segment'])

    return turns


def remove_turn(conversation: str, full_segment: str) -> str:
    """Remove one [doctor] segment from the conversation string."""
    modified = conversation.replace(full_segment, '', 1)
    return re.sub(r'\s+', ' ', modified).strip()


# ─── Gradient × Input saliency ───────────────────────────────────────────────

def localize_gradient(
    model,
    tokenizer,
    conversation: str,
    positive_dims: List[Tuple[int, str]],
    device: str,
) -> Dict[str, str]:
    """
    Identify which [doctor] turns drove each positive prediction using
    Gradient × Input saliency.

    Steps per conversation:
      1. One forward pass through Longformer + all classifier heads.
      2. For each positive dimension, one backward pass to get
         d P(present) / d embedding.
      3. Token saliency = |gradient × embedding| summed over hidden dim.
      4. Turn saliency  = sum of token saliencies over the turn's tokens.

    Returns {dim_name: "turn text | turn text"} for positive dims only.
    """
    doctor_turns = parse_doctor_turns(conversation)
    if not doctor_turns:
        return {}

    enc = tokenizer(
        conversation,
        return_tensors='pt',
        max_length=MAX_LENGTH,
        truncation=True,
        return_offsets_mapping=True,
    )
    offset_mapping = enc.pop('offset_mapping')[0].tolist()  # [[char_s, char_e], ...]

    input_ids      = enc['input_ids'].to(device)
    attention_mask = enc['attention_mask'].to(device)
    global_attention_mask = torch.zeros_like(input_ids)
    global_attention_mask[:, 0] = 1

    # ── Step 1: embed → detach → make leaf so .grad is populated ─────────────
    with torch.no_grad():
        embeds = model.longformer.embeddings(input_ids=input_ids)
    embeds = embeds.detach().requires_grad_(True)   # shape [1, seq_len, hidden]

    # ── Step 2: single forward pass (no torch.no_grad) ───────────────────────
    lf_out = model.longformer(
        inputs_embeds=embeds,
        attention_mask=attention_mask,
        global_attention_mask=global_attention_mask,
    )
    cls_hidden = model.dropout(lf_out[0][:, 0, :])  # [1, hidden]

    all_logits = [
        model.CalCam1(cls_hidden), model.CalCam2(cls_hidden),
        model.CalCam3(cls_hidden), model.CalCam4(cls_hidden),
        model.CalCam5(cls_hidden), model.CalCam6(cls_hidden),
    ]

    # ── Step 3: per-dim backward → saliency → rank turns ─────────────────────
    results: Dict[str, str] = {}
    for i, (dim_idx, dim) in enumerate(positive_dims):
        if embeds.grad is not None:
            embeds.grad.zero_()

        prob_present = F.softmax(all_logits[dim_idx], dim=-1)[0, 1]
        # retain_graph for all but the last dim (graph is shared)
        prob_present.backward(retain_graph=(i < len(positive_dims) - 1))

        # |grad × embed| summed over hidden dim → [seq_len]
        saliency = (embeds.grad * embeds).sum(-1)[0].abs().detach().cpu()

        # Sum saliency over each doctor turn's tokens
        turn_scores: List[Tuple[float, str]] = []
        for turn in doctor_turns:
            cs, ce = turn['char_start'], turn['char_end']
            if cs == -1:
                turn_scores.append((0.0, turn['text']))
                continue
            indices = [
                t for t, (ts, te) in enumerate(offset_mapping)
                if ts < ce and te > cs and ts < te
            ]
            score = saliency[indices].sum().item() if indices else 0.0
            turn_scores.append((score, turn['text']))

        # Keep top-3 turns within 50 % of the max score
        max_score = max(s for s, _ in turn_scores) if turn_scores else 1.0
        threshold = max_score * 0.5
        top = sorted(
            [(s, txt) for s, txt in turn_scores if s >= threshold],
            key=lambda x: x[0], reverse=True,
        )[:3]
        if not top:
            top = [max(turn_scores, key=lambda x: x[0])]

        results[dim] = ' | '.join(txt for _, txt in top)

    return results


# ─── Main pipeline ────────────────────────────────────────────────────────────

def process_dataframe(
    model,
    tokenizer,
    df: pd.DataFrame,
    device: str,
    method: str = 'loo',
    batch_size: int = INFERENCE_BATCH_SIZE,
) -> pd.DataFrame:
    """
    Adds <dim>_evidence columns to *df* for every dimension predicted positive.

    method='loo'      — batched leave-one-out (accurate, better on GPU)
    method='gradient' — Gradient × Input saliency (1 fwd + K bwd per row,
                        much faster on CPU)
    """
    for dim in DIMENSIONS:
        df[f'{dim}_evidence'] = None

    conversations = df['conversation'].tolist()

    print('Running baseline inference on all conversations...')
    baseline_probs_all = run_inference_batch(model, tokenizer, conversations, device, batch_size)

    for list_idx, (row_idx, row) in enumerate(
        tqdm(df.iterrows(), total=len(df), desc=f'Localizing ({method})')
    ):
        conversation = row['conversation']
        baseline_probs = baseline_probs_all[list_idx]

        positive_dims = [
            (dim_idx, dim)
            for dim_idx, dim in enumerate(DIMENSIONS)
            if baseline_probs[dim_idx] >= 0.5
        ]
        if not positive_dims:
            continue

        try:
            if method == 'gradient':
                evidence_map = localize_gradient(
                    model, tokenizer, conversation, positive_dims, device
                )
                for dim, evidence in evidence_map.items():
                    df.at[row_idx, f'{dim}_evidence'] = evidence

            else:  # loo
                doctor_turns = parse_doctor_turns(conversation)
                if not doctor_turns:
                    continue

                modified_convs = [
                    remove_turn(conversation, turn['full_segment'])
                    for turn in doctor_turns
                ]
                mod_probs_all = run_inference_batch(
                    model, tokenizer, modified_convs, device, batch_size
                )

                for dim_idx, dim in positive_dims:
                    baseline_p = baseline_probs[dim_idx]
                    drop_scores = [
                        (baseline_p - mod_probs_all[t][dim_idx], doctor_turns[t]['text'])
                        for t in range(len(doctor_turns))
                    ]
                    evidence = sorted(
                        [(d, txt) for d, txt in drop_scores if d > DROP_THRESHOLD],
                        key=lambda x: x[0], reverse=True,
                    )[:3]
                    if not evidence:
                        evidence = [max(drop_scores, key=lambda x: x[0])]
                    df.at[row_idx, f'{dim}_evidence'] = ' | '.join(txt for _, txt in evidence)

        except Exception as exc:
            print(f'\n[row {row_idx}] localization failed: {exc}')

    return df


# ─── Entry point ──────────────────────────────────────────────────────────────

def main() -> None:
    parser = argparse.ArgumentParser(
        description='Add evidence columns showing WHERE the model detected each '
                    'Calgary-Cambridge behavior in the doctor\'s dialogue.'
    )
    parser.add_argument('--input', required=True, help='CSV with a "conversation" column.')
    parser.add_argument('--output', required=True, help='Output CSV path.')
    parser.add_argument(
        '--model',
        default=os.path.join(
            os.path.dirname(__file__), '..', '..', '..', 'results', 'experiment', 'final_model'
        ),
        help='Path to the saved MultiTaskLongformerClass model directory.',
    )
    parser.add_argument(
        '--device',
        default='cuda' if torch.cuda.is_available() else 'cpu',
        help='Compute device (cuda or cpu).',
    )
    parser.add_argument(
        '--method', choices=['loo', 'gradient'], default='loo',
        help='"loo" (default): batched leave-one-out, accurate. '
             '"gradient": Gradient x Input saliency, faster on CPU.',
    )
    parser.add_argument(
        '--batch-size', type=int, default=INFERENCE_BATCH_SIZE,
        help=f'Texts per forward pass for baseline + loo (default {INFERENCE_BATCH_SIZE}).',
    )
    parser.add_argument('--limit', type=int, default=None, help='Process only first N rows.')
    args = parser.parse_args()

    print(f'Device     : {args.device}')
    print(f'Model      : {os.path.abspath(args.model)}')
    print(f'Input      : {args.input}')
    print(f'Output     : {args.output}')
    print(f'Method     : {args.method}')
    print(f'Batch size : {args.batch_size}')

    model, tokenizer = load_model_and_tokenizer(args.model, args.device)

    df = pd.read_csv(args.input)
    if args.limit:
        df = df.head(args.limit)
    print(f'Loaded {len(df)} conversations.')

    df = process_dataframe(
        model, tokenizer, df, args.device,
        method=args.method,
        batch_size=args.batch_size,
    )

    df.to_csv(args.output, index=False)
    print(f'\nDone. Saved to {args.output}')
    for dim in DIMENSIONS:
        n_found = df[f'{dim}_evidence'].notna().sum()
        print(f'  {dim}_evidence  ({n_found} rows with evidence)')


if __name__ == '__main__':
    main()
