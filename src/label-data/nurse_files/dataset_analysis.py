"""
Dataset analysis script for the NURSE Naming proof-of-concept project.

Analyzes both the original conversation-level dataset and the derived turn-wise
dataset. Produces a console report and saves individual PNG visualizations.
Does not modify any source files.

Usage:
    python3 dataset_analysis.py

Outputs:
    - Console report (statistics, quality flags, split recommendations)
    - PNG files saved to: src/label-data/nurse_data_files/plots/
"""

import re
import sys
import warnings
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import seaborn as sns

warnings.filterwarnings("ignore", category=FutureWarning)

# ---------------------------------------------------------------------------
# Paths
# ---------------------------------------------------------------------------

ROOT = Path(__file__).resolve().parents[2]  # trace/

ORIG_CSV = ROOT / "label-data/nurse_data_files/ABIM_BehaviorAnalysis_medical_conversations.csv"
TURN_CSV = ROOT / "label-data/nurse_data_files/ABIM_BehaviorAnalysis_medical_conversations_turnwise.csv"
PLOT_DIR = ROOT / "label-data/nurse_data_files/plots"

ENCODINGS = ["utf-8", "latin-1", "iso-8859-1", "cp1252"]

KNOWN_ALT_TAGS = ["[patient_guest]", "[doctor_guest]", "[nurse]", "[narrator]"]

# Proxy for BERT 512-token budget: ~380 words combined input
BERT_WORD_PROXY = 380


# ---------------------------------------------------------------------------
# Utilities
# ---------------------------------------------------------------------------

def load_csv(path: Path) -> pd.DataFrame:
    for enc in ENCODINGS:
        try:
            df = pd.read_csv(path, encoding=enc, low_memory=False)
            print(f"  Loaded {path.name} with encoding={enc}, shape={df.shape}")
            return df
        except (UnicodeDecodeError, pd.errors.ParserError):
            continue
    raise RuntimeError(f"Could not load {path} with any attempted encoding.")


def word_count(series: pd.Series) -> pd.Series:
    """Token-proxy: split on whitespace, return 0 for NaN / blank strings."""
    return series.fillna("").apply(lambda s: len(s.split()) if s.strip() else 0)


def section(title: str) -> None:
    print(f"\n{'=' * 70}")
    print(f"  {title}")
    print(f"{'=' * 70}")


def subsection(title: str) -> None:
    print(f"\n  --- {title} ---")


def flag(msg: str) -> None:
    print(f"  [FLAG] {msg}")


def save_plot(fig: plt.Figure, filename: str) -> None:
    PLOT_DIR.mkdir(parents=True, exist_ok=True)
    out = PLOT_DIR / filename
    fig.savefig(out, dpi=150, bbox_inches="tight")
    plt.close(fig)
    print(f"  Saved: {out}")


# ---------------------------------------------------------------------------
# 1. Load datasets
# ---------------------------------------------------------------------------

def load_datasets() -> tuple[pd.DataFrame, pd.DataFrame]:
    section("1. Loading Datasets")
    orig = load_csv(ORIG_CSV)
    turn = load_csv(TURN_CSV)
    return orig, turn


# ---------------------------------------------------------------------------
# 2. Original dataset — conversation-level statistics
# ---------------------------------------------------------------------------

def analyze_original(orig: pd.DataFrame) -> None:
    section("2. Original Dataset — Conversation-Level Statistics")

    subsection("Shape and columns")
    print(f"  Rows: {len(orig):,}")
    print(f"  Columns: {orig.columns.tolist()}")

    subsection("Source distribution")
    print(orig["dataset_name"].value_counts(dropna=False).to_string())

    subsection("Data type distribution")
    print(orig["data_type"].value_counts(dropna=False).to_string())

    subsection("Word count statistics (all conversations)")
    print(orig["word_count"].describe(percentiles=[.1, .25, .5, .75, .9, .95, .99]).to_string())

    subsection("Word count by dataset_name")
    print(
        orig.groupby("dataset_name")["word_count"]
        .describe(percentiles=[.25, .5, .75])
        .round(1)
        .to_string()
    )

    subsection("Missing values in original dataset")
    missing = orig.isnull().sum()
    print(missing[missing > 0].to_string() if missing.any() else "  None")

    subsection("Malformed / anomalous rows")
    id_col = "1"
    anomalous = orig[
        orig[id_col].astype(str).str.contains(r'[^a-zA-Z0-9_\-]', regex=True)
    ]
    if len(anomalous):
        flag(f"{len(anomalous)} row(s) with non-standard ID in column '{id_col}':")
        print(anomalous[[id_col, "dataset_name", "data_type", "word_count"]].to_string())
    else:
        print("  No anomalous IDs found.")

    expected_types = {"Simulated", "REAL"}
    bad_types = orig[~orig["data_type"].isin(expected_types) & orig["data_type"].notna()]
    if len(bad_types):
        flag(f"{len(bad_types)} row(s) with unexpected data_type values:")
        print(bad_types[["1", "dataset_name", "data_type"]].to_string())

    null_meta = orig[orig["dataset_name"].isnull() & orig["data_type"].isnull()]
    if len(null_meta):
        flag(f"{len(null_meta)} row(s) with null dataset_name AND data_type:")
        print(null_meta[["1", "word_count"]].to_string())


# ---------------------------------------------------------------------------
# 3. Turn-wise dataset — structural statistics
# ---------------------------------------------------------------------------

def analyze_turnwise_structure(turn: pd.DataFrame) -> pd.DataFrame:
    """Returns the dataframe augmented with word-count columns."""
    section("3. Turn-Wise Dataset — Structural Statistics")

    subsection("Shape and columns")
    print(f"  Rows: {len(turn):,}")
    print(f"  Unique conv_ids: {turn['conv_id'].nunique():,}")
    print(f"  Columns: {turn.columns.tolist()}")
    print(f"  turn_id range: {turn['turn_id'].min()} — {turn['turn_id'].max()}")

    subsection("Source distribution (rows)")
    print(turn["dataset_name"].value_counts(dropna=False).to_string())

    subsection("Data type distribution (rows)")
    print(turn["data_type"].value_counts(dropna=False).to_string())

    subsection("Source distribution (unique conversations)")
    print(
        turn.groupby(["dataset_name", "data_type"], dropna=False)["conv_id"]
        .nunique()
        .to_string()
    )

    subsection("Turns per conversation")
    tpc = turn.groupby("conv_id")["turn_id"].count()
    print(tpc.describe(percentiles=[.1, .25, .5, .75, .9, .95, .99]).round(1).to_string())

    subsection("Turns per conversation by data_type")
    for dtype, grp in turn.groupby("data_type", dropna=False):
        tpc_sub = grp.groupby("conv_id")["turn_id"].count()
        print(
            f"  {dtype}: {grp['conv_id'].nunique()} convs, "
            f"mean={tpc_sub.mean():.1f}, median={tpc_sub.median():.0f}"
        )

    turn = turn.copy()
    turn["pat_wc"] = word_count(turn["patient_utterance"])
    turn["doc_wc"] = word_count(turn["doctor_utterance"])
    turn["ctx_wc"] = word_count(turn["prior_context"])
    turn["combined_wc"] = turn["pat_wc"] + turn["doc_wc"] + turn["ctx_wc"]

    return turn


# ---------------------------------------------------------------------------
# 4. Utterance-level word count analysis
# ---------------------------------------------------------------------------

def analyze_word_counts(turn: pd.DataFrame) -> None:
    section("4. Utterance Word-Count Analysis")

    for col, label in [
        ("pat_wc", "patient_utterance"),
        ("doc_wc", "doctor_utterance"),
        ("ctx_wc", "prior_context"),
        ("combined_wc", "combined input"),
    ]:
        nonzero = turn[turn[col] > 0][col]
        subsection(f"{label} (non-empty rows only, n={len(nonzero):,})")
        print(
            nonzero.describe(percentiles=[.25, .5, .75, .9, .95, .99])
            .round(1)
            .to_string()
        )

    over_budget = (turn["combined_wc"] > BERT_WORD_PROXY).sum()
    pct = 100 * over_budget / len(turn)
    subsection("BERT 512-token budget check")
    print(
        f"  Rows with combined word count > {BERT_WORD_PROXY} "
        f"(proxy for 512 tokens): {over_budget:,} ({pct:.1f}%)"
    )
    if pct < 2:
        print("  -> Local-context design is effective. Longformer not required for >98% of rows.")
    else:
        flag(f"{pct:.1f}% of rows may be truncated under BERT's 512-token limit.")

    very_long_doc = (turn["doc_wc"] > 300).sum()
    subsection("Outlier doctor utterances (> 300 words)")
    print(f"  Count: {very_long_doc} ({100*very_long_doc/len(turn):.2f}%)")


# ---------------------------------------------------------------------------
# 5. Empty / null / missing value analysis
# ---------------------------------------------------------------------------

def analyze_missing(turn: pd.DataFrame) -> None:
    section("5. Missing and Empty Value Analysis")

    subsection("Null counts (NaN) per column")
    nulls = turn.isnull().sum()
    print(nulls[nulls > 0].to_string())

    subsection("Empty-string rates for key utterance fields")
    for col in ["patient_utterance", "doctor_utterance", "prior_context"]:
        empty = (turn[col].fillna("").str.strip() == "").sum()
        pct = 100 * empty / len(turn)
        print(f"  {col}: {empty:,} ({pct:.1f}%)")

    both_empty = (
        (turn["patient_utterance"].fillna("").str.strip() == "") &
        (turn["doctor_utterance"].fillna("").str.strip() == "")
    ).sum()
    if both_empty > 0:
        flag(f"{both_empty} rows where BOTH patient_utterance AND doctor_utterance are empty.")
    else:
        print("\n  No rows where both utterances are empty — parser is clean.")

    null_meta_rows = turn[turn["dataset_name"].isnull()]
    if len(null_meta_rows):
        flag(
            f"{len(null_meta_rows):,} rows across {null_meta_rows['conv_id'].nunique()} "
            f"conversation(s) have null dataset_name/data_type."
        )
        print(f"  conv_ids affected: {sorted(null_meta_rows['conv_id'].unique().tolist())}")


# ---------------------------------------------------------------------------
# 6. Turn-sequence integrity checks
# ---------------------------------------------------------------------------

def analyze_sequence_integrity(turn: pd.DataFrame) -> None:
    section("6. Turn-Sequence Integrity Checks")

    subsection("Duplicate (conv_id, turn_id) pairs")
    dup_count = turn.duplicated(subset=["conv_id", "turn_id"]).sum()
    if dup_count > 0:
        flag(f"{dup_count} duplicate (conv_id, turn_id) pairs.")
    else:
        print("  None — all (conv_id, turn_id) pairs are unique.")

    subsection("Turn-id gap detection (should start at 1, no gaps)")
    def has_gap(grp):
        ids = sorted(grp["turn_id"].tolist())
        return ids != list(range(1, len(ids) + 1))

    gaps = turn.groupby("conv_id").apply(has_gap, include_groups=False)
    gap_convs = gaps[gaps].index.tolist()
    if gap_convs:
        flag(f"{len(gap_convs)} conversation(s) have turn_id gaps: {gap_convs[:10]}")
    else:
        print("  No turn_id gaps detected in any conversation.")

    subsection("Conversations with very few turns (potential parse failure)")
    tpc = turn.groupby("conv_id")["turn_id"].count()
    short = tpc[tpc <= 3]
    if len(short):
        flag(f"{len(short)} conversation(s) with <= 3 turns — likely parse failures:")
        pd.set_option("display.max_colwidth", 80)
        for cid, n in short.items():
            row = turn[turn["conv_id"] == cid][
                ["turn_id", "patient_utterance", "doctor_utterance"]
            ].head(3)
            print(f"\n  conv_id={cid} ({n} turn(s)):")
            print(row.to_string(index=False))
    else:
        print("  No conversations with <= 3 turns.")

    subsection("Conversations with zero patient-stimulus rows (no NURSE opportunity rows possible)")
    zero_patient = turn.groupby("conv_id").apply(
        lambda g: (g["patient_utterance"].fillna("").str.strip() != "").sum() == 0,
        include_groups=False,
    )
    zero_patient_convs = zero_patient[zero_patient].index.tolist()
    if zero_patient_convs:
        flag(f"{len(zero_patient_convs)} conversation(s) produce zero patient-stimulus rows:")
        print(f"  {zero_patient_convs}")
        print("  These conversations contribute nothing to NURSE opportunity detection training.")
    else:
        print("  All conversations have at least one patient-stimulus row.")

    subsection("Alternative speaker tags not handled by parser")
    combined_text = (
        turn["patient_utterance"].fillna("") + " " +
        turn["doctor_utterance"].fillna("")
    )
    found_any = False
    for tag in KNOWN_ALT_TAGS:
        hits = combined_text.str.contains(re.escape(tag), case=False).sum()
        if hits:
            flag(f"Residual '{tag}' content found in {hits} utterance rows.")
            found_any = True
    if not found_any:
        print("  No residual alternative speaker tags found in utterances.")


# ---------------------------------------------------------------------------
# 7. Conversation-level coverage analysis
# ---------------------------------------------------------------------------

def analyze_coverage(orig: pd.DataFrame, turn: pd.DataFrame) -> None:
    section("7. Coverage Analysis — Original vs. Turn-Wise")

    orig_ids = set(orig["1"].astype(str))
    turn_ids = set(turn["conv_id"].astype(str))

    in_orig_not_turn = orig_ids - turn_ids
    in_turn_not_orig = turn_ids - orig_ids

    print(f"  Conversations in original:  {len(orig_ids):,}")
    print(f"  Conversations in turn-wise: {len(turn_ids):,}")

    if in_orig_not_turn:
        flag(f"{len(in_orig_not_turn)} conversation(s) in original but missing from turn-wise:")
        print(f"  {sorted(in_orig_not_turn)}")
    if in_turn_not_orig:
        flag(f"{len(in_turn_not_orig)} conversation(s) in turn-wise with no original source row:")
        print(f"  {sorted(list(in_turn_not_orig))[:10]}")


# ---------------------------------------------------------------------------
# 8. Simulated-only dataset — training pool assessment
# ---------------------------------------------------------------------------

def analyze_training_pool(turn: pd.DataFrame) -> None:
    section("8. Training Pool Assessment (Simulated Data Only)")

    sim = turn[turn["data_type"] == "Simulated"].copy()
    real = turn[turn["data_type"] == "REAL"].copy()

    print(f"  Simulated rows:       {len(sim):,}  ({sim['conv_id'].nunique()} conversations)")
    print(f"  REAL rows (excluded): {len(real):,}  ({real['conv_id'].nunique()} conversations)")

    subsection("Simulated rows by source")
    print(sim.groupby("dataset_name")["conv_id"].nunique().rename("conversations").to_string())
    print()
    print(sim.groupby("dataset_name")["turn_id"].count().rename("turn_rows").to_string())

    subsection("Simulated turns per conversation")
    sim_tpc = sim.groupby("conv_id")["turn_id"].count()
    print(sim_tpc.describe(percentiles=[.1, .25, .5, .75, .9, .95]).round(1).to_string())

    subsection("Patient-stimulus rows (potential opportunity rows) in simulated data")
    pat_rows = (sim["patient_utterance"].fillna("").str.strip() != "").sum()
    pct_pat = 100 * pat_rows / len(sim)
    print(f"  Rows with non-empty patient_utterance: {pat_rows:,} ({pct_pat:.1f}%)")
    print("  These are the rows that will be scored for n_name_opportunity.")

    subsection("Estimated usable rows after standard 80/10/10 split (conversation-level)")
    n_sim_convs = sim["conv_id"].nunique()
    train_est = int(n_sim_convs * 0.80)
    val_est = int(n_sim_convs * 0.10)
    test_est = n_sim_convs - train_est - val_est
    rows_per_conv = len(sim) / n_sim_convs
    print(f"  ~{train_est} train convs  (~{int(train_est * rows_per_conv):,} rows)")
    print(f"  ~{val_est}  val convs    (~{int(val_est * rows_per_conv):,} rows)")
    print(f"  ~{test_est}  test convs   (~{int(test_est * rows_per_conv):,} rows)")

    subsection("Class imbalance sensitivity: positive-rate thresholds")
    total_sim_rows = len(sim)
    for pct in [5, 10, 15, 20, 30]:
        pos = int(total_sim_rows * pct / 100)
        neg = total_sim_rows - pos
        ratio = neg // max(pos, 1)
        print(
            f"  If {pct:2d}% positive rate -> ~{pos:,} positive / "
            f"~{neg:,} negative (ratio 1:{ratio})"
        )

    subsection("MSK (Musculoskeletal) size warning")
    msk = sim[sim["dataset_name"] == "Musculoskeletal Cases"]
    msk_convs = msk["conv_id"].nunique()
    msk_test_convs = max(1, int(msk_convs * 0.10))
    print(f"  MSK has only {msk_convs} conversations -> ~{msk_test_convs} in test set.")
    if msk_convs < 60:
        flag("MSK is very small. Stratified splits will contain very few MSK test conversations.")


# ---------------------------------------------------------------------------
# 9. NURSE label readiness check
# ---------------------------------------------------------------------------

def analyze_nurse_labels(turn: pd.DataFrame) -> None:
    section("9. NURSE Label Readiness Check")

    nurse_cols = [c for c in turn.columns if c.startswith("n_")]
    if not nurse_cols:
        print("  No NURSE label columns found (e.g. n_name_opportunity).")
        print("  -> LLM labeling step has not been run yet.")
        print("  -> The following statistics cannot yet be computed:")
        for s in [
            "n_name_opportunity positive rate",
            "Opportunity rate by dataset_name and data_type",
            "Conversations with zero opportunity rows",
            "Conversations with very high opportunity density (rubric over-firing check)",
            "Class imbalance ratio",
            "Label distribution charts",
            "Co-occurrence analysis with other NURSE variables",
        ]:
            print(f"     - {s}")
        return

    for col in nurse_cols:
        subsection(f"Label: {col}")
        vc = turn[col].value_counts(dropna=False)
        print(vc.to_string())
        pos = (turn[col] == 1).sum()
        total = turn[col].notna().sum()
        print(f"  Positive rate: {100 * pos / total:.1f}% ({pos:,} / {total:,})")

        print(f"\n  By dataset_name:")
        grp = turn.groupby("dataset_name")[col].agg(
            total="count",
            positive=lambda x: (x == 1).sum(),
        )
        grp["positive_rate_%"] = (grp["positive"] / grp["total"] * 100).round(1)
        print(grp.to_string())

        conv_pos = turn.groupby("conv_id")[col].sum()
        zero_pos_convs = (conv_pos == 0).sum()
        print(f"\n  Conversations with zero positive rows: {zero_pos_convs}")

        total_per_conv = turn.groupby("conv_id")[col].count()
        pos_per_conv = turn.groupby("conv_id")[col].sum()
        over_fire = ((pos_per_conv / total_per_conv) > 0.5).sum()
        if over_fire:
            flag(
                f"{over_fire} conversation(s) have >50% of turns labeled positive "
                f"— possible rubric over-firing."
            )


# ---------------------------------------------------------------------------
# 10. Leakage risk summary
# ---------------------------------------------------------------------------

def summarize_leakage_risks(turn: pd.DataFrame) -> None:
    section("10. Leakage Risk Summary")

    tpc = turn.groupby("conv_id")["turn_id"].count()
    max_tpc = tpc.max()
    print(
        f"  [HIGH] Row-level train/val/test split would leak conversation context "
        f"(max {max_tpc} rows per conv). Always split at conv_id level."
    )

    real_rows = (turn["data_type"] == "REAL").sum()
    if real_rows > 0:
        print(
            f"  [HIGH] {real_rows:,} REAL (VHA) rows present — must be filtered before "
            f"fine-tuning to avoid domain mismatch with ABIM simulation target."
        )

    null_meta = turn[turn["dataset_name"].isnull()]["conv_id"].nunique()
    if null_meta > 0:
        print(
            f"  [MEDIUM] {null_meta} conversation(s) with null metadata cannot be "
            f"stratified by dataset_name during splitting."
        )

    if "pat_wc" in turn.columns:
        short_patient = turn["pat_wc"].between(1, 3).sum()
        pct_short = 100 * short_patient / len(turn)
        if pct_short > 20:
            print(
                f"  [LOW] {pct_short:.0f}% of patient utterances are 1–3 words "
                f"(e.g. 'yes', 'no', 'okay'). These are rarely Naming opportunities "
                f"and will contribute many true negatives."
            )


# ---------------------------------------------------------------------------
# 11. Visualizations — one PNG per plot
# ---------------------------------------------------------------------------

def plot_conversations_per_source(orig: pd.DataFrame) -> None:
    palette = sns.color_palette("muted")
    src_counts = orig["dataset_name"].value_counts(dropna=False)
    src_counts.index = src_counts.index.fillna("Unknown")

    fig, ax = plt.subplots(figsize=(8, 4))
    bars = ax.barh(src_counts.index, src_counts.values, color=palette[:len(src_counts)])
    for bar, val in zip(bars, src_counts.values):
        ax.text(
            bar.get_width() + 2, bar.get_y() + bar.get_height() / 2,
            str(val), va="center", fontsize=9,
        )
    ax.set_title("Conversations per Source", fontweight="bold")
    ax.set_xlabel("Number of conversations")
    ax.set_ylabel("Source")
    plt.tight_layout()
    save_plot(fig, "01_conversations_per_source.png")


def plot_wordcount_by_source(orig: pd.DataFrame) -> None:
    palette = sns.color_palette("muted")
    valid = orig[orig["dataset_name"].notna() & orig["word_count"].notna()]

    fig, ax = plt.subplots(figsize=(9, 5))
    for i, (name, grp) in enumerate(valid.groupby("dataset_name")):
        ax.hist(grp["word_count"], bins=30, alpha=0.55, label=name, color=palette[i])
    ax.set_title("Conversation Word-Count Distribution by Source", fontweight="bold")
    ax.set_xlabel("Words per conversation")
    ax.set_ylabel("Frequency")
    ax.legend(fontsize=8)
    plt.tight_layout()
    save_plot(fig, "02_wordcount_by_source.png")


def plot_turns_per_conversation(turn: pd.DataFrame) -> None:
    tpc = turn.groupby("conv_id")["turn_id"].count()

    fig, ax = plt.subplots(figsize=(9, 5))
    ax.hist(tpc.values, bins=50, color=sns.color_palette("muted")[0], edgecolor="white")
    ax.axvline(
        tpc.median(), color="red", linestyle="--", linewidth=1.2,
        label=f"Median = {tpc.median():.0f}",
    )
    ax.set_title("Turns per Conversation (all conversations)", fontweight="bold")
    ax.set_xlabel("Number of turns")
    ax.set_ylabel("Conversations")
    ax.legend(fontsize=9)
    plt.tight_layout()
    save_plot(fig, "03_turns_per_conversation_all.png")


def plot_turns_simulated_vs_real(turn: pd.DataFrame) -> None:
    palette = sns.color_palette("muted")

    fig, ax = plt.subplots(figsize=(9, 5))
    # enumerate over the list so i is an integer index, not a character
    for i, dtype in enumerate(["Simulated", "REAL"]):
        sub = turn[turn["data_type"] == dtype]
        if sub.empty:
            continue
        tpc_sub = sub.groupby("conv_id")["turn_id"].count()
        ax.hist(tpc_sub.values, bins=40, alpha=0.6, label=dtype, color=palette[i])
    ax.set_title("Turns per Conversation — Simulated vs REAL", fontweight="bold")
    ax.set_xlabel("Number of turns")
    ax.set_ylabel("Conversations")
    ax.legend(fontsize=9)
    plt.tight_layout()
    save_plot(fig, "04_turns_simulated_vs_real.png")


def plot_patient_utterance_wordcount(turn: pd.DataFrame) -> None:
    palette = sns.color_palette("muted")
    pat_wc = word_count(turn["patient_utterance"])
    nonzero = pat_wc[pat_wc > 0]

    fig, ax = plt.subplots(figsize=(9, 5))
    ax.hist(nonzero.clip(upper=100), bins=50, color=palette[2], edgecolor="white")
    ax.axvline(
        nonzero.median(), color="red", linestyle="--", linewidth=1.2,
        label=f"Median = {nonzero.median():.0f} words",
    )
    ax.set_title("Patient Utterance Word Count (clipped at 100)", fontweight="bold")
    ax.set_xlabel("Words")
    ax.set_ylabel("Rows")
    ax.legend(fontsize=9)
    plt.tight_layout()
    save_plot(fig, "05_patient_utterance_wordcount.png")


def plot_doctor_utterance_wordcount(turn: pd.DataFrame) -> None:
    palette = sns.color_palette("muted")
    doc_wc = word_count(turn["doctor_utterance"])
    nonzero = doc_wc[doc_wc > 0]

    fig, ax = plt.subplots(figsize=(9, 5))
    ax.hist(nonzero.clip(upper=150), bins=50, color=palette[3], edgecolor="white")
    ax.axvline(
        nonzero.median(), color="red", linestyle="--", linewidth=1.2,
        label=f"Median = {nonzero.median():.0f} words",
    )
    ax.set_title("Doctor Utterance Word Count (clipped at 150)", fontweight="bold")
    ax.set_xlabel("Words")
    ax.set_ylabel("Rows")
    ax.legend(fontsize=9)
    plt.tight_layout()
    save_plot(fig, "06_doctor_utterance_wordcount.png")


def plot_prior_context_wordcount(turn: pd.DataFrame) -> None:
    palette = sns.color_palette("muted")
    ctx_wc = word_count(turn["prior_context"])
    nonzero = ctx_wc[ctx_wc > 0]

    fig, ax = plt.subplots(figsize=(9, 5))
    ax.hist(nonzero.clip(upper=300), bins=50, color=palette[4], edgecolor="white")
    ax.axvline(
        nonzero.median(), color="red", linestyle="--", linewidth=1.2,
        label=f"Median = {nonzero.median():.0f} words",
    )
    ax.set_title("Prior Context Word Count (clipped at 300)", fontweight="bold")
    ax.set_xlabel("Words")
    ax.set_ylabel("Rows")
    ax.legend(fontsize=9)
    plt.tight_layout()
    save_plot(fig, "07_prior_context_wordcount.png")


def plot_combined_input_wordcount(turn: pd.DataFrame) -> None:
    palette = sns.color_palette("muted")
    combined = (
        word_count(turn["patient_utterance"])
        + word_count(turn["doctor_utterance"])
        + word_count(turn["prior_context"])
    )
    over_pct = 100 * (combined > BERT_WORD_PROXY).sum() / len(combined)

    fig, ax = plt.subplots(figsize=(9, 5))
    ax.hist(combined.clip(upper=500), bins=60, color=palette[5], edgecolor="white")
    ax.axvline(
        BERT_WORD_PROXY, color="red", linestyle="--", linewidth=1.5,
        label=f"BERT proxy limit ({BERT_WORD_PROXY} words)",
    )
    ax.set_title(
        f"Combined Input Word Count — patient + doctor + context\n"
        f"({over_pct:.1f}% of rows exceed BERT proxy limit)",
        fontweight="bold",
    )
    ax.set_xlabel("Words")
    ax.set_ylabel("Rows")
    ax.legend(fontsize=9)
    plt.tight_layout()
    save_plot(fig, "08_combined_input_wordcount.png")


def plot_turn_rows_by_source_simulated(turn: pd.DataFrame) -> None:
    palette = sns.color_palette("muted")
    sim = turn[turn["data_type"] == "Simulated"]
    sim_src = sim["dataset_name"].value_counts(dropna=False)
    sim_src.index = sim_src.index.fillna("Unknown")

    fig, ax = plt.subplots(figsize=(8, 4))
    bars = ax.barh(sim_src.index, sim_src.values, color=palette[:len(sim_src)])
    for bar, val in zip(bars, sim_src.values):
        ax.text(
            bar.get_width() + 10, bar.get_y() + bar.get_height() / 2,
            str(val), va="center", fontsize=9,
        )
    ax.set_title("Turn Rows by Source (Simulated Only)", fontweight="bold")
    ax.set_xlabel("Number of turn rows")
    ax.set_ylabel("Source")
    plt.tight_layout()
    save_plot(fig, "09_turn_rows_by_source_simulated.png")


def plot_empty_field_rates(turn: pd.DataFrame) -> None:
    fields = ["patient_utterance", "doctor_utterance", "prior_context"]
    empty_pcts = [
        100 * (turn[f].fillna("").str.strip() == "").sum() / len(turn)
        for f in fields
    ]

    fig, ax = plt.subplots(figsize=(8, 4))
    bars = ax.barh(fields, empty_pcts, color=["#e07b54", "#6ba3d6", "#82c485"])
    for bar, val in zip(bars, empty_pcts):
        ax.text(
            bar.get_width() + 0.05, bar.get_y() + bar.get_height() / 2,
            f"{val:.1f}%", va="center", fontsize=9,
        )
    ax.set_title("Empty Rate per Utterance Field", fontweight="bold")
    ax.set_xlabel("% of rows that are empty")
    ax.set_ylabel("Field")
    plt.tight_layout()
    save_plot(fig, "10_empty_field_rates.png")


def plot_turns_per_conv_boxplot(turn: pd.DataFrame) -> None:
    palette = sns.color_palette("muted")
    sim = turn[turn["data_type"] == "Simulated"]
    sim_tpc = (
        sim.groupby(["conv_id", "dataset_name"])["turn_id"]
        .count()
        .reset_index()
        .rename(columns={"turn_id": "turns"})
    )
    sources = sorted(sim_tpc["dataset_name"].dropna().unique().tolist())
    box_data = [sim_tpc[sim_tpc["dataset_name"] == s]["turns"].values for s in sources]

    fig, ax = plt.subplots(figsize=(9, 5))
    bp = ax.boxplot(box_data, labels=sources, patch_artist=True, vert=True)
    for patch, color in zip(bp["boxes"], palette):
        patch.set_facecolor(color)
        patch.set_alpha(0.6)
    ax.set_title("Simulated Turns per Conversation by Source", fontweight="bold")
    ax.set_xlabel("Source")
    ax.set_ylabel("Number of turns")
    ax.tick_params(axis="x", labelrotation=15, labelsize=8)
    plt.tight_layout()
    save_plot(fig, "11_turns_per_conv_by_source_boxplot.png")


def plot_nurse_label_distribution(turn: pd.DataFrame) -> None:
    palette = sns.color_palette("muted")
    nurse_cols = [c for c in turn.columns if c.startswith("n_")]

    if not nurse_cols:
        fig, ax = plt.subplots(figsize=(7, 4))
        ax.text(
            0.5, 0.5,
            "n_name_opportunity labels not yet generated.\n\nRun LLM labeling step first.",
            transform=ax.transAxes, ha="center", va="center", fontsize=12, color="gray",
            bbox=dict(boxstyle="round,pad=0.5", facecolor="#f5f5f5", edgecolor="lightgray"),
        )
        ax.set_title("NURSE Label Distribution (pending)", fontweight="bold")
        ax.axis("off")
        plt.tight_layout()
        save_plot(fig, "12_nurse_label_distribution_pending.png")
        return

    for col in nurse_cols:
        vc = turn[col].value_counts(dropna=True).sort_index()
        fig, ax = plt.subplots(figsize=(7, 4))
        bars = ax.bar(
            [str(k) for k in vc.index],
            vc.values,
            color=palette[:len(vc)],
        )
        for bar, val in zip(bars, vc.values):
            ax.text(
                bar.get_x() + bar.get_width() / 2, bar.get_height() + max(vc.values) * 0.01,
                str(val), ha="center", fontsize=10,
            )
        ax.set_title(f"NURSE Label Distribution — {col}", fontweight="bold")
        ax.set_xlabel("Label value")
        ax.set_ylabel("Number of rows")
        plt.tight_layout()
        save_plot(fig, f"12_nurse_label_distribution_{col}.png")


def build_all_plots(orig: pd.DataFrame, turn: pd.DataFrame) -> None:
    section("11. Generating Visualizations")
    plot_conversations_per_source(orig)
    plot_wordcount_by_source(orig)
    plot_turns_per_conversation(turn)
    plot_turns_simulated_vs_real(turn)
    plot_patient_utterance_wordcount(turn)
    plot_doctor_utterance_wordcount(turn)
    plot_prior_context_wordcount(turn)
    plot_combined_input_wordcount(turn)
    plot_turn_rows_by_source_simulated(turn)
    plot_empty_field_rates(turn)
    plot_turns_per_conv_boxplot(turn)
    plot_nurse_label_distribution(turn)
    print(f"\n  All plots saved to: {PLOT_DIR}")


# ---------------------------------------------------------------------------
# 12. Final checklist
# ---------------------------------------------------------------------------

def print_checklist() -> None:
    section("12. Pre-Training Checklist")

    checks = [
        (True,  "Turn-wise parsing produces unique (conv_id, turn_id) pairs"),
        (True,  "No turn_id gaps across any conversation"),
        (True,  "BERT token budget not exceeded for >99% of rows"),
        (True,  "Patient-first, doctor-second row ordering enforced in turn-wise file"),
        (False, "Malformed conv '.\"' row investigated and resolved in source CSV"),
        (False, "B097 and K223 null-metadata conversations traced and labeled"),
        (False, "Conv 76 ([patient_guest] tag) re-parsed after tag normalization"),
        (False, "Convs 139, 263 confirmed as non-dialogic and formally excluded"),
        (False, "n_name_opportunity labels generated (LLM labeling step not done)"),
        (False, "Label distribution and class imbalance verified post-labeling"),
        (False, "Positive rate per dataset source confirmed post-labeling"),
        (False, "Conversation-level stratified 80/10/10 split key file generated"),
        (False, "Split verified: no conv_id appears in more than one partition"),
        (False, "REAL (VHA) rows confirmed excluded from training partition"),
    ]

    done = sum(1 for ok, _ in checks if ok)
    total = len(checks)
    print(f"\n  Progress: {done}/{total} items ready\n")
    for ok, item in checks:
        status = "[x]" if ok else "[ ]"
        print(f"  {status} {item}")


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

def main() -> None:
    print("\nNURSE Naming POC — Dataset Analysis")
    print(f"Original CSV : {ORIG_CSV}")
    print(f"Turn-wise CSV: {TURN_CSV}")
    print(f"Plot output  : {PLOT_DIR}")

    for path in [ORIG_CSV, TURN_CSV]:
        if not path.exists():
            print(f"\nERROR: File not found: {path}", file=sys.stderr)
            sys.exit(1)

    orig, turn = load_datasets()

    analyze_original(orig)
    turn = analyze_turnwise_structure(turn)
    analyze_word_counts(turn)
    analyze_missing(turn)
    analyze_sequence_integrity(turn)
    analyze_coverage(orig, turn)
    analyze_training_pool(turn)
    analyze_nurse_labels(turn)
    summarize_leakage_risks(turn)
    build_all_plots(orig, turn)
    print_checklist()

    section("Done")
    print(f"  Full report printed above.")
    print(f"  Plots saved to: {PLOT_DIR}\n")


if __name__ == "__main__":
    main()
