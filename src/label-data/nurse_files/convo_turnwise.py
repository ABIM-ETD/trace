import re
from typing import List, Tuple

import pandas as pd


def _clean_text(x) -> str:
    if x is None:
        return ""
    s = str(x)
    if s.lower() == "nan":
        return ""
    return " ".join(s.split()).strip()


# CHANGED:
# Added patient_guest as a recognized speaker tag.
# The regex now captures:
#   [doctor]
#   [patient]
#   [patient_guest]
#
# patient_guest will be normalized to "patient" below.
TAG_RE = re.compile(
    r"\[(doctor|patient|patient_guest)\]\s*",
    flags=re.IGNORECASE,
)


def _normalize_speaker(raw_speaker: str) -> str:
    """
    Normalize speaker tags into the canonical labels used by the parser.

    CHANGED:
    [patient_guest] is treated as patient, so its utterance is placed in
    patient_utterance and can be paired with the following doctor response.
    """
    speaker = raw_speaker.lower().strip()

    if speaker == "patient_guest":
        return "patient"

    return speaker


def parse_conversation_to_blocks(conversation: str) -> List[Tuple[str, str]]:
    """
    Returns merged blocks: [("doctor", "..."), ("patient", "..."), ...]
    Consecutive same-speaker blocks are merged.

    [patient_guest] is recognized and normalized to ("patient", "...").
    """
    text = conversation or ""
    matches = list(TAG_RE.finditer(text))
    if not matches:
        return []

    blocks: List[Tuple[str, str]] = []
    for i, m in enumerate(matches):
        # CHANGED:
        # Normalize patient_guest -> patient.
        speaker = _normalize_speaker(m.group(1))

        start = m.end()
        end = matches[i + 1].start() if i + 1 < len(matches) else len(text)
        chunk = _clean_text(text[start:end])

        if not chunk:
            continue

        if blocks and blocks[-1][0] == speaker:
            blocks[-1] = (speaker, _clean_text(blocks[-1][1] + " " + chunk))
        else:
            blocks.append((speaker, chunk))

    return blocks


def blocks_to_turn_rows(blocks: List[Tuple[str, str]]) -> List[dict]:
    """
    One output row = patient stimulus plus matching doctor response.

    If the doctor speaks first, preserve that opening doctor utterance as:

        patient_utterance = ""
        doctor_utterance = opening doctor utterance

    After that, turns are structured as:

        patient_utterance = stimulus
        doctor_utterance = response

    Commented prior_context for now. But, contains only the 2 most recent completed pairs before this turn.
    """
    rows: List[dict] = []
    completed_pairs: List[str] = []
    turn_id = 0

    i = 0

    while i < len(blocks):
        speaker, utter = blocks[i]

        patient_utt = ""
        doctor_utt = ""

        if speaker == "doctor":
            # Preserve doctor-first openings, or any doctor block without
            # an immediately preceding patient stimulus.
            doctor_utt = utter
            i += 1

        elif speaker == "patient":
            # Patient stimulus.
            # CHANGED:
            # This now includes original [patient] and [patient_guest] tags,
            # because [patient_guest] is normalized to "patient" earlier.
            patient_utt = utter

            # Matched doctor response, if present.
            if i + 1 < len(blocks) and blocks[i + 1][0] == "doctor":
                doctor_utt = blocks[i + 1][1]
                i += 2
            else:
                i += 1

        else:
            i += 1
            continue

        turn_id += 1

        # prior_context = " ".join(completed_pairs[-2:]) if completed_pairs else ""

        rows.append(
            {
                "turn_id": turn_id,
                "patient_utterance": _clean_text(patient_utt),
                "doctor_utterance": _clean_text(doctor_utt),
                #"prior_context": _clean_text(prior_context),
            }
        )

        completed = _clean_text(
            f"[patient] {patient_utt} [doctor] {doctor_utt}".strip()
        )
        completed_pairs.append(completed)

    return rows


def main():
    in_csv = "/home/saksham/trace/src/label-data/nurse_data_files/ABIM_BehaviorAnalysis_medical_conversations.csv"
    out_csv = "/home/saksham/trace/src/label-data/nurse_data_files/ABIM_BehaviorAnalysis_medical_conversations_turnwise.csv"

    encodings = ["utf-8", "latin-1", "iso-8859-1", "cp1252", "utf-16"]

    df = None
    used_encoding = None

    for enc in encodings:
        try:
            df = pd.read_csv(in_csv, encoding=enc)
            used_encoding = enc
            print(f"Loaded successfully with encoding: {enc}")
            break
        except UnicodeDecodeError:
            pass

    if df is None:
        raise UnicodeDecodeError(
            "unknown",
            b"",
            0,
            1,
            "Could not decode CSV with attempted encodings",
        )

    out_rows = []

    for _, r in df.iterrows():
        base = {c: r[c] for c in df.columns}

        conv_id = base.get("1")
        conversation = base.get("conversation")

        blocks = parse_conversation_to_blocks(_clean_text(conversation))
        turn_rows = blocks_to_turn_rows(blocks)

        for tr in turn_rows:
            out_rows.append(
                {
                    **base,  # copy all original columns through
                    "conv_id": conv_id,
                    "turn_id": tr["turn_id"],
                    "patient_utterance": tr["patient_utterance"],
                    "doctor_utterance": tr["doctor_utterance"],
                    # "prior_context": tr["prior_context"],
                }
            )

    out_df = pd.DataFrame(out_rows)

    # Drop columns not needed.
    out_df = out_df.drop(
        columns=[c for c in ["id", "conversation", "1", "word_count"] if c in out_df.columns]
    )

    # Ensure patient comes before doctor in the final CSV.
    preferred_order = [
        "conv_id",
        "turn_id",
        "patient_utterance",
        "doctor_utterance",
        # "prior_context",
    ]

    existing_preferred = [c for c in preferred_order if c in out_df.columns]
    other_cols = [c for c in out_df.columns if c not in existing_preferred]

    out_df = out_df[other_cols + existing_preferred]

    # Move these columns to the end in exact order, keeping others in current relative order.
    tail_cols = ["source", "dataset_name", "data_type", "word_count", "source_encoded"]
    existing_tail = [c for c in tail_cols if c in out_df.columns]
    remaining = [c for c in out_df.columns if c not in existing_tail]
    out_df = out_df[remaining + existing_tail]

    out_df.to_csv(out_csv, index=False)

    print(f"Saved turn-wise CSV to: {out_csv}")
    print(f"Rows written: {len(out_df):,}")
    print(f"Encoding used: {used_encoding}")


if __name__ == "__main__":
    main()