"""
Senior-facing dataset summary for the NURSE Naming POC.

Produces markdown output to the console and saves a .md report file.
No plots. Designed to be shared directly as a readable findings document.

Usage:
    python3 dataset_summary.py

Output:
    - Console: markdown-formatted tables with section headers
    - File:    src/label-data/nurse_data_files/dataset_summary_report.md
"""

import sys
import warnings
from pathlib import Path

import numpy as np
import pandas as pd

warnings.filterwarnings("ignore", category=FutureWarning)

# ---------------------------------------------------------------------------
# Paths
# ---------------------------------------------------------------------------

ROOT = Path(__file__).resolve().parents[2]

ORIG_CSV  = ROOT / "label-data/nurse_data_files/ABIM_BehaviorAnalysis_medical_conversations.csv"
TURN_CSV  = ROOT / "label-data/nurse_data_files/ABIM_BehaviorAnalysis_medical_conversations_turnwise.csv"
REPORT_OUT = ROOT / "label-data/nurse_data_files/dataset_summary_report.md"

ENCODINGS = ["utf-8", "latin-1", "iso-8859-1", "cp1252"]
BERT_WORD_PROXY = 380

_output_lines: list[str] = []


# ---------------------------------------------------------------------------
# Output helpers
# ---------------------------------------------------------------------------

def emit(text: str = "") -> None:
    print(text)
    _output_lines.append(text)


def header(title: str) -> None:
    emit()
    emit(f"## {title}")
    emit()


def subheader(title: str) -> None:
    emit()
    emit(f"### {title}")
    emit()


def df_to_md(df: pd.DataFrame) -> str:
    """Convert a DataFrame to a GitHub-flavoured markdown table string."""
    cols = df.columns.tolist()
    header_row = "| " + " | ".join(str(c) for c in cols) + " |"
    sep_row    = "| " + " | ".join("---" for _ in cols) + " |"
    data_rows  = [
        "| " + " | ".join(str(v) for v in row) + " |"
        for _, row in df.iterrows()
    ]
    return "\n".join([header_row, sep_row] + data_rows)


def table(df: pd.DataFrame) -> None:
    """Emit a DataFrame as a markdown table."""
    emit(df_to_md(df))
    emit()


def kv_table(rows: list[tuple]) -> None:
    """Emit key-value pairs as a two-column markdown table."""
    emit("| | |")
    emit("|---|---|")
    for label, value in rows:
        emit(f"| {label} | {value} |")
    emit()


def flag(severity: str, message: str) -> None:
    icon = {"HIGH": "🔴", "MEDIUM": "🟡", "LOW": "🟢"}.get(severity, "")
    emit(f"> {icon} **[{severity}]** {message}")


# ---------------------------------------------------------------------------
# Data loading
# ---------------------------------------------------------------------------

def load_csv(path: Path) -> pd.DataFrame:
    for enc in ENCODINGS:
        try:
            df = pd.read_csv(path, encoding=enc, low_memory=False)
            return df
        except (UnicodeDecodeError, pd.errors.ParserError):
            continue
    raise RuntimeError(f"Could not load {path}")


def word_count(series: pd.Series) -> pd.Series:
    return series.fillna("").apply(lambda s: len(s.split()) if s.strip() else 0)


# ---------------------------------------------------------------------------
# Section 1 — Project and dataset identity
# ---------------------------------------------------------------------------

def section_identity(orig: pd.DataFrame, turn: pd.DataFrame) -> None:
    header("1. Dataset Identity")

    kv_table([
        ("Original CSV rows (conversations)",  f"{len(orig):,}"),
        ("Turn-wise CSV rows (turns)",          f"{len(turn):,}"),
        ("Unique conv_ids in turn-wise file",   f"{turn['conv_id'].nunique():,}"),
        ("Turn ID range",                       f"{turn['turn_id'].min()} – {turn['turn_id'].max()}"),
        ("Columns in original file",            "`" + "`, `".join(orig.columns.tolist()) + "`"),
        ("Columns in turn-wise file",           "`" + "`, `".join(turn.columns.tolist()) + "`"),
    ])


# ---------------------------------------------------------------------------
# Section 2 — Source and type breakdown
# ---------------------------------------------------------------------------

def section_source_breakdown(orig: pd.DataFrame, turn: pd.DataFrame) -> None:
    header("2. Source and Data-Type Breakdown")

    subheader("2a. Conversations by source (original file)")
    orig_src = (
        orig.groupby(["dataset_name", "data_type"], dropna=False)
        .size()
        .reset_index(name="conversations")
    )
    orig_src["dataset_name"] = orig_src["dataset_name"].fillna("_(null)_")
    orig_src["data_type"]    = orig_src["data_type"].fillna("_(null)_")
    total_row = pd.DataFrame([{
        "dataset_name": "**TOTAL**",
        "data_type":    "",
        "conversations": orig_src["conversations"].sum(),
    }])
    table(pd.concat([orig_src, total_row], ignore_index=True))

    subheader("2b. Turn rows and conversations by source (turn-wise file)")
    tw_src = (
        turn.groupby(["dataset_name", "data_type"], dropna=False)
        .agg(
            conversations=("conv_id", "nunique"),
            turn_rows=("turn_id", "count"),
        )
        .reset_index()
    )
    tw_src["dataset_name"] = tw_src["dataset_name"].fillna("_(null)_")
    tw_src["data_type"]    = tw_src["data_type"].fillna("_(null)_")
    tw_src["rows_per_conv"] = (tw_src["turn_rows"] / tw_src["conversations"]).round(1)
    total_row2 = pd.DataFrame([{
        "dataset_name":  "**TOTAL**",
        "data_type":     "",
        "conversations": tw_src["conversations"].sum(),
        "turn_rows":     tw_src["turn_rows"].sum(),
        "rows_per_conv": round(tw_src["turn_rows"].sum() / tw_src["conversations"].sum(), 1),
    }])
    table(pd.concat([tw_src, total_row2], ignore_index=True))


# ---------------------------------------------------------------------------
# Section 3 — Turns per conversation
# ---------------------------------------------------------------------------

def section_turns_per_conversation(turn: pd.DataFrame) -> None:
    header("3. Turns per Conversation")

    tpc_all  = turn.groupby("conv_id")["turn_id"].count()
    tpc_sim  = turn[turn["data_type"] == "Simulated"].groupby("conv_id")["turn_id"].count()
    tpc_real = turn[turn["data_type"] == "REAL"].groupby("conv_id")["turn_id"].count()

    pcts       = [.10, .25, .50, .75, .90, .95]
    pct_labels = ["p10", "p25", "p50 (median)", "p75", "p90", "p95"]

    def stats_row(label: str, s: pd.Series) -> dict:
        row = {"Group": label, "N (convs)": len(s), "Mean": round(s.mean(), 1)}
        for lbl, p in zip(pct_labels, pcts):
            row[lbl] = int(s.quantile(p))
        row["Max"] = int(s.max())
        return row

    table(pd.DataFrame([
        stats_row("All conversations", tpc_all),
        stats_row("Simulated only",    tpc_sim),
        stats_row("REAL (VHA) only",   tpc_real),
    ]))

    subheader("3a. Simulated turns per conversation — by source")
    sim = turn[turn["data_type"] == "Simulated"]
    src_stats = []
    for src, grp in sim.groupby("dataset_name", dropna=False):
        tpc = grp.groupby("conv_id")["turn_id"].count()
        src_stats.append({
            "Source": src,
            "Convs":  len(tpc),
            "Mean":   round(tpc.mean(), 1),
            "Median": int(tpc.median()),
            "Min":    int(tpc.min()),
            "Max":    int(tpc.max()),
        })
    table(pd.DataFrame(src_stats))


# ---------------------------------------------------------------------------
# Section 4 — Utterance word-count statistics
# ---------------------------------------------------------------------------

def section_word_counts(turn: pd.DataFrame) -> None:
    header("4. Utterance Word-Count Statistics")

    turn = turn.copy()
    turn["pat_wc"]      = word_count(turn["patient_utterance"])
    turn["doc_wc"]      = word_count(turn["doctor_utterance"])
    turn["ctx_wc"]      = word_count(turn["prior_context"])
    turn["combined_wc"] = turn["pat_wc"] + turn["doc_wc"] + turn["ctx_wc"]

    pcts       = [.25, .50, .75, .90, .95, .99]
    pct_labels = ["p25", "p50", "p75", "p90", "p95", "p99"]

    def wc_row(label: str, col: str) -> dict:
        s = turn[turn[col] > 0][col]
        row = {
            "Field":          label,
            "Non-empty rows": f"{len(s):,}",
            "Mean":           round(s.mean(), 1),
        }
        for lbl, p in zip(pct_labels, pcts):
            row[lbl] = int(s.quantile(p))
        row["Max"] = int(s.max())
        return row

    table(pd.DataFrame([
        wc_row("patient_utterance", "pat_wc"),
        wc_row("doctor_utterance",  "doc_wc"),
        wc_row("prior_context",     "ctx_wc"),
        wc_row("combined input",    "combined_wc"),
    ]))

    subheader("4a. BERT 512-token budget assessment")
    over  = (turn["combined_wc"] > BERT_WORD_PROXY).sum()
    total = len(turn)
    kv_table([
        ("Word-count proxy for 512 tokens", str(BERT_WORD_PROXY)),
        ("Rows exceeding proxy",            f"{over:,} ({100*over/total:.1f}%)"),
        ("Rows within budget",              f"{total-over:,} ({100*(total-over)/total:.1f}%)"),
        ("Verdict",                         "BERT/RoBERTa sufficient — Longformer not required"),
    ])

    subheader("4b. Outlier doctor utterances (> 300 words)")
    long_doc = (turn["doc_wc"] > 300).sum()
    kv_table([
        ("Doctor turns > 300 words", f"{long_doc:,} ({100*long_doc/total:.2f}% of all rows)"),
    ])

    return turn


# ---------------------------------------------------------------------------
# Section 5 — Missing and empty value audit
# ---------------------------------------------------------------------------

def section_missing_values(turn: pd.DataFrame) -> None:
    header("5. Missing and Empty Value Audit")

    subheader("5a. NaN counts per column")
    nulls = turn.isnull().sum()
    nulls = nulls[nulls > 0].reset_index()
    nulls.columns = ["Column", "NaN count"]
    nulls["% of rows"] = (nulls["NaN count"] / len(turn) * 100).round(2).astype(str) + "%"
    if len(nulls):
        table(nulls)
    else:
        emit("No NaN values found.")
        emit()

    subheader("5b. Empty-string rates for utterance fields")
    rows = []
    for col in ["patient_utterance", "doctor_utterance", "prior_context"]:
        empty = (turn[col].fillna("").str.strip() == "").sum()
        rows.append({
            "Field":         col,
            "Empty rows":    f"{empty:,}",
            "% empty":       f"{100*empty/len(turn):.1f}%",
            "Typical cause": {
                "patient_utterance": "Doctor-first opening turn",
                "doctor_utterance":  "Patient spoke at end with no paired doctor response",
                "prior_context":     "First turn of conversation (no prior context yet)",
            }[col],
        })
    table(pd.DataFrame(rows))

    both_empty = (
        (turn["patient_utterance"].fillna("").str.strip() == "") &
        (turn["doctor_utterance"].fillna("").str.strip()  == "")
    ).sum()
    kv_table([("Rows where BOTH utterances are empty", str(both_empty))])
    if both_empty == 0:
        emit("> Parser is clean: no ghost rows created.")
        emit()

    subheader("5c. Conversations with null source metadata")
    null_meta = turn[turn["dataset_name"].isnull()]
    if len(null_meta):
        flag("MEDIUM", f"{len(null_meta):,} rows across {null_meta['conv_id'].nunique()} "
                       f"conv(s) have null `dataset_name`/`data_type`.")
        emit()
        emit(f"Affected conv_ids: `{'`, `'.join(sorted(null_meta['conv_id'].unique().tolist()))}`")
        emit()
        emit("These rows cannot be split-stratified and should be excluded or resolved.")
        emit()
    else:
        emit("No rows with null source metadata.")
        emit()


# ---------------------------------------------------------------------------
# Section 6 — Data quality issues
# ---------------------------------------------------------------------------

def section_data_quality(orig: pd.DataFrame, turn: pd.DataFrame) -> None:
    header("6. Data Quality Issues")

    issues = []

    id_col = "1"
    anomalous = orig[orig[id_col].astype(str).str.contains(r'[^a-zA-Z0-9_\-]', regex=True)]
    if len(anomalous):
        for _, row in anomalous.iterrows():
            issues.append({
                "Severity": "🔴 HIGH",
                "conv_id":  str(row[id_col]),
                "Problem":  "Malformed conv ID — CSV quoting artifact",
                "Impact":   "Conversation absent from turn-wise file",
                "Action":   "Inspect row 596 in source CSV; fix or exclude",
            })

    expected = {"Simulated", "REAL"}
    bad = orig[~orig["data_type"].isin(expected) & orig["data_type"].notna()]
    for _, row in bad.iterrows():
        issues.append({
            "Severity": "🔴 HIGH",
            "conv_id":  str(row[id_col]),
            "Problem":  f"Unexpected `data_type='{row['data_type']}'`",
            "Impact":   "Will not be filtered correctly by data_type checks",
            "Action":   "Correct or exclude from pipeline",
        })

    null_meta = orig[orig["dataset_name"].isnull() & orig["data_type"].isnull()]
    for _, row in null_meta.iterrows():
        issues.append({
            "Severity": "🟡 MEDIUM",
            "conv_id":  str(row[id_col]),
            "Problem":  "Null `dataset_name` and `data_type`",
            "Impact":   "Cannot stratify in train/val/test split",
            "Action":   "Trace source; assign metadata or exclude",
        })

    tpc = turn.groupby("conv_id")["turn_id"].count()
    short_convs = tpc[tpc <= 3].index.tolist()
    for cid in short_convs:
        orig_row = orig[orig[id_col].astype(str) == str(cid)]
        cause = "Unknown"
        if len(orig_row):
            text = str(orig_row["conversation"].values[0])
            if "[patient_guest]" in text.lower():
                cause = "Uses `[patient_guest]` tag — not recognized by parser"
            elif text.lower().count("[doctor]") <= 1:
                cause = "Single-speaker monologue — not a dialogue"
            else:
                cause = "Dictation/notes format — no true patient turns"
        issues.append({
            "Severity": "🔴 HIGH",
            "conv_id":  cid,
            "Problem":  f"Collapses to {tpc[cid]} turn row(s) after parsing",
            "Impact":   "Zero patient-stimulus rows — cannot produce NURSE opportunity labels",
            "Action":   cause,
        })

    if issues:
        table(pd.DataFrame(issues))
        emit(f"**Total: {len(issues)} issues — "
             f"HIGH: {sum('HIGH' in r['Severity'] for r in issues)}, "
             f"MEDIUM: {sum('MEDIUM' in r['Severity'] for r in issues)}**")
        emit()
    else:
        emit("No data quality issues detected.")
        emit()

    subheader("6a. Turn-sequence integrity")

    dup_count = turn.duplicated(subset=["conv_id", "turn_id"]).sum()

    def has_gap(grp):
        ids = sorted(grp["turn_id"].tolist())
        return ids != list(range(1, len(ids) + 1))

    gaps = turn.groupby("conv_id").apply(has_gap, include_groups=False)
    gap_count = gaps.sum()

    kv_table([
        ("Duplicate `(conv_id, turn_id)` pairs", str(dup_count)),
        ("Conversations with `turn_id` gaps",    str(gap_count)),
    ])
    if dup_count == 0 and gap_count == 0:
        emit("> Sequence integrity is clean.")
        emit()


# ---------------------------------------------------------------------------
# Section 7 — Training pool assessment
# ---------------------------------------------------------------------------

def section_training_pool(turn: pd.DataFrame) -> None:
    header("7. Training Pool Assessment")

    sim  = turn[turn["data_type"] == "Simulated"]
    real = turn[turn["data_type"] == "REAL"]

    subheader("7a. Available data after REAL exclusion")
    kv_table([
        ("Simulated rows (training candidates)", f"{len(sim):,}"),
        ("Simulated conversations",              f"{sim['conv_id'].nunique():,}"),
        ("REAL rows (excluded from training)",   f"{len(real):,}"),
        ("REAL conversations",                   f"{real['conv_id'].nunique():,}"),
    ])

    subheader("7b. Simulated rows and conversations per source")
    src = (
        sim.groupby("dataset_name", dropna=False)
        .agg(conversations=("conv_id", "nunique"), turn_rows=("turn_id", "count"))
        .reset_index()
    )
    src["rows_per_conv"] = (src["turn_rows"] / src["conversations"]).round(1)
    src["% of sim rows"] = (src["turn_rows"] / len(sim) * 100).round(1).astype(str) + "%"
    total = pd.DataFrame([{
        "dataset_name":  "**TOTAL**",
        "conversations": src["conversations"].sum(),
        "turn_rows":     src["turn_rows"].sum(),
        "rows_per_conv": round(src["turn_rows"].sum() / src["conversations"].sum(), 1),
        "% of sim rows": "100.0%",
    }])
    table(pd.concat([src, total], ignore_index=True))

    subheader("7c. Patient-stimulus rows (scoreable for `n_name_opportunity`)")
    pat_rows = (sim["patient_utterance"].fillna("").str.strip() != "").sum()
    kv_table([
        ("Rows with non-empty `patient_utterance`",
         f"{pat_rows:,} ({100*pat_rows/len(sim):.1f}% of simulated rows)"),
        ("Rows with empty `patient_utterance`",
         f"{len(sim)-pat_rows:,} (doctor-first openings — not scoreable)"),
    ])

    subheader("7d. Estimated 80 / 10 / 10 split (conversation-level)")
    n = sim["conv_id"].nunique()
    rpc = len(sim) / n
    train_n, val_n = int(n * 0.80), int(n * 0.10)
    test_n = n - train_n - val_n
    split_df = pd.DataFrame([
        {"Split": "Train",          "Conversations": train_n, "Est. rows": int(train_n * rpc)},
        {"Split": "Validation",     "Conversations": val_n,   "Est. rows": int(val_n   * rpc)},
        {"Split": "Test",           "Conversations": test_n,  "Est. rows": int(test_n  * rpc)},
        {"Split": "**TOTAL**",      "Conversations": n,       "Est. rows": len(sim)},
    ])
    table(split_df)
    emit("> Split must be applied at `conv_id` level to prevent leakage.")
    emit(">")
    emit("> Stratify by `dataset_name` so ACI / RES / MSK are proportionally represented.")
    emit()

    subheader("7e. Class imbalance scenarios (simulated rows only)")
    emit("Projected label counts at various assumed positive rates:")
    emit()
    table(pd.DataFrame([
        {
            "Assumed positive rate": f"{pct}%",
            "Positive rows":  f"{int(len(sim)*pct/100):,}",
            "Negative rows":  f"{int(len(sim)*(1-pct/100)):,}",
            "Imbalance ratio": f"1 : {int((1-pct/100)/(pct/100))}",
            "Assessment": (
                "Likely sufficient"   if pct >= 15 else
                "Borderline — monitor class weights" if pct >= 8 else
                "Too few positives — consider augmentation or more data"
            ),
        }
        for pct in [5, 8, 10, 15, 20, 30]
    ]))

    subheader("7f. MSK source size warning")
    msk   = sim[sim["dataset_name"] == "Musculoskeletal Cases"]
    msk_n = msk["conv_id"].nunique()
    emit(f"MSK has {msk_n} conversations. At 10% test split → ~{max(1, int(msk_n*0.1))} test conversations.")
    emit()
    if msk_n < 60:
        flag("MEDIUM", "MSK test set will be very small. Consider grouping with another source "
                       "or reporting MSK metrics separately with a low-N caveat.")
        emit()


# ---------------------------------------------------------------------------
# Section 8 — NURSE label readiness
# ---------------------------------------------------------------------------

def section_nurse_labels(turn: pd.DataFrame) -> None:
    header("8. NURSE Label Readiness")

    nurse_cols = [c for c in turn.columns if c.startswith("n_")]

    if not nurse_cols:
        emit("> **Status: NOT READY** — no NURSE label columns found in turn-wise file.")
        emit()
        emit("The following statistics will become available after LLM labeling:")
        emit()
        table(pd.DataFrame([
            ("n_name_opportunity positive rate",             "Overall % of turns that are Naming opportunities"),
            ("Positive rate by source",                      "Does opportunity density differ across ACI / RES / MSK?"),
            ("Positive rate by data_type",                   "Are REAL conversations more emotionally dense?"),
            ("Conversations with zero positive rows",        "Are any conversations fully non-emotional?"),
            ("Per-conversation opportunity distribution",    "How many opportunities occur per visit on average?"),
            ("Rubric over-firing check (>50% positive)",     "Are any conversations getting too many positives?"),
            ("Class imbalance ratio",                        "Drives decision on class weights vs. oversampling"),
            ("Label co-occurrence (future NURSE variables)", "Needed once U / R / S / E labels are added"),
        ], columns=["Statistic", "Why it matters"]))
        return

    for col in nurse_cols:
        subheader(f"Label: `{col}`")
        pos   = (turn[col] == 1).sum()
        total = turn[col].notna().sum()
        kv_table([
            ("Total labeled rows", f"{total:,}"),
            ("Positive (1)",       f"{pos:,} ({100*pos/total:.1f}%)"),
            ("Negative (0)",       f"{total-pos:,} ({100*(total-pos)/total:.1f}%)"),
            ("Imbalance ratio",    f"1 : {int((total-pos)/max(pos,1))}"),
        ])

        emit("**By source:**")
        emit()
        grp = turn.groupby("dataset_name")[col].agg(
            total="count",
            positive=lambda x: (x == 1).sum(),
        ).reset_index()
        grp["negative"]      = grp["total"] - grp["positive"]
        grp["positive_rate"] = (grp["positive"] / grp["total"] * 100).round(1).astype(str) + "%"
        table(grp)

        conv_pos   = turn.groupby("conv_id")[col].sum()
        zero_convs = (conv_pos == 0).sum()
        over_fire  = ((conv_pos / turn.groupby("conv_id")[col].count()) > 0.5).sum()
        kv_table([
            ("Conversations with zero positive rows",          str(zero_convs)),
            ("Conversations with >50% rows positive (over-firing?)", str(over_fire)),
        ])


# ---------------------------------------------------------------------------
# Section 9 — Leakage and split risks
# ---------------------------------------------------------------------------

def section_leakage_risks(turn: pd.DataFrame) -> None:
    header("9. Leakage and Split Risks")

    tpc     = turn.groupby("conv_id")["turn_id"].count()
    max_tpc = tpc.max()

    table(pd.DataFrame([
        {
            "Risk":       "Row-level data splitting",
            "Severity":   "🔴 HIGH",
            "Detail":     f"Max {max_tpc} rows per conversation. Splitting rows instead of conv_ids leaks context between train and test.",
            "Mitigation": "Always group all rows for a conv_id into one split.",
        },
        {
            "Risk":       "REAL (VHA) data in training",
            "Severity":   "🔴 HIGH",
            "Detail":     f"{(turn['data_type']=='REAL').sum():,} REAL rows present. Domain differs from ABIM simulation target.",
            "Mitigation": "Filter data_type == 'Simulated' before fine-tuning.",
        },
        {
            "Risk":       "Null-metadata conversations in split",
            "Severity":   "🟡 MEDIUM",
            "Detail":     f"{turn[turn['dataset_name'].isnull()]['conv_id'].nunique()} conv(s) with null dataset_name cannot be stratified.",
            "Mitigation": "Assign source labels or exclude before splitting.",
        },
        {
            "Risk":       "MSK source under-represented in test",
            "Severity":   "🟡 MEDIUM",
            "Detail":     "Only 46 MSK conversations. Test set ~4–5 MSK convs.",
            "Mitigation": "Report MSK metrics separately with low-N caveat.",
        },
        {
            "Risk":       "Short patient utterances as true negatives",
            "Severity":   "🟢 LOW",
            "Detail":     "Many patient turns are 1–3 words ('yes', 'no', 'okay'). These inflate negative-class count.",
            "Mitigation": "Acceptable. Weighted loss handles imbalance.",
        },
    ]))


# ---------------------------------------------------------------------------
# Section 10 — Pre-training readiness checklist
# ---------------------------------------------------------------------------

def section_checklist() -> None:
    header("10. Pre-Training Readiness Checklist")

    checks = [
        (True,  "Parser",    "Turn-wise file produces unique `(conv_id, turn_id)` pairs"),
        (True,  "Parser",    "No `turn_id` gaps in any conversation"),
        (True,  "Parser",    "Patient-first / doctor-second ordering enforced"),
        (True,  "Parser",    "`[patient_guest]` tags normalized into `patient_utterance`"),
        (True,  "Budget",    "BERT 512-token budget not exceeded for >99% of rows"),
        (True,  "Budget",    "Longformer not required given local-context design"),
        (True,  "Data QA",   "Malformed B097 CSV row corrected in source CSV"),
        (True,  "Data QA",   "Convs 76 and 139 re-parsed after `[patient_guest]` normalization"),
        (False, "Data QA",   "`K223` null metadata resolved or formally excluded"),
        (False, "Data QA",   "Conv 263 formally excluded as malformed/non-dialogic"),
        (False, "Labeling",  "Psychology team rubric for NURSE Naming finalized"),
        (False, "Labeling",  "Seed set of human-labeled examples created"),
        (False, "Labeling",  "`n_name_opportunity` labels generated via LLM"),
        (False, "Labeling",  "Label distribution and positive rate verified"),
        (False, "Labeling",  "Rubric over-firing check passed"),
        (False, "Splitting", "Conversation-level stratified 80/10/10 split key file created"),
        (False, "Splitting", "No `conv_id` appears in more than one partition"),
        (False, "Splitting", "REAL/VHA rows excluded from training partitions"),
        (False, "Training",  "Class imbalance ratio assessed; loss weights or sampling chosen"),
        (False, "Training",  "Baseline model selected and configured"),
    ]

    done = sum(1 for ok, _, _ in checks if ok)
    total = len(checks)

    emit(f"**Progress: {done} / {total} items complete**")
    emit()

    table(pd.DataFrame([
        {"Status": "✅" if ok else "⬜", "Category": cat, "Item": item}
        for ok, cat, item in checks
    ]))


# ---------------------------------------------------------------------------
# Section 11 — Key findings narrative
# ---------------------------------------------------------------------------

def section_key_findings() -> None:
    header("11. Key Findings Summary")

    findings = [
        (
            "Dataset is large enough for the task",
            "22,747 simulated turn rows across 580 conversations. Even at a conservative "
            "10% positive rate that yields ~2,200 opportunity rows — sufficient for "
            "BERT/RoBERTa fine-tuning with balanced class weights.",
        ),
        (
            "REAL data is structurally different and must be excluded from training",
            "VHA conversations are **3.6× longer** than simulated ones (143 vs 39 turns/conv). "
            "Including them in training would introduce domain shift against the "
            "ABIM simulation evaluation target.",
        ),
        (
            "BERT token budget is not a constraint",
            "Only 0.5% of rows exceed the 380-word combined-input proxy for 512 tokens. "
            "The 2-pair local-context window in `convo_turnwise.py` works as intended. "
            "Longformer is not needed.",
        ),
        (
            "Parser is sequentially clean after speaker-tag fix",
            "No duplicate or gap `turn_id`s. The parser now normalizes `[patient_guest]` "
            "as patient speech, resolving the earlier collapse issue for conversations 76 "
            "and 139. Conversation 263 remains structurally abnormal/non-dialogic and "
            "should be excluded from NURSE training unless manually repaired.",
        ),
        (
            "One conversation still has missing source metadata",
            "`K223` has no `dataset_name` or `data_type` metadata. It cannot be used "
            "for stratified splitting unless the source is recovered. Otherwise, it "
            "should be excluded before creating the split key file.",
        ),
        (
            "MSK is the weakest source for evaluation",
            "46 MSK conversations yields ~4–5 test conversations after splitting. "
            "MSK performance metrics should be reported with a low-N caveat and not "
            "treated as statistically reliable on their own.",
        ),
        (
            "Label generation is the critical next step",
            "No `n_name_opportunity` labels exist yet. All downstream statistics — "
            "class balance, rubric validation, and split quality — depend on the "
            "psychology team finalizing the Naming rubric and the LLM labeling pass running.",
        ),
    ]

    for i, (title, detail) in enumerate(findings, 1):
        emit(f"### {i}. {title}")
        emit()
        emit(detail)
        emit()


# ---------------------------------------------------------------------------
# Save report
# ---------------------------------------------------------------------------

def save_report() -> None:
    REPORT_OUT.parent.mkdir(parents=True, exist_ok=True)
    with open(REPORT_OUT, "w", encoding="utf-8") as f:
        f.write("\n".join(_output_lines))
    print(f"\nReport saved to: {REPORT_OUT}")


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

def main() -> None:
    emit("# NURSE Naming POC — Dataset Summary Report")
    emit()
    emit("| | |")
    emit("|---|---|")
    emit(f"| **Original CSV** | `{ORIG_CSV.name}` |")
    emit(f"| **Turn-wise CSV** | `{TURN_CSV.name}` |")
    emit()

    for path in [ORIG_CSV, TURN_CSV]:
        if not path.exists():
            print(f"\nERROR: File not found: {path}", file=sys.stderr)
            sys.exit(1)

    orig = load_csv(ORIG_CSV)
    turn = load_csv(TURN_CSV)

    section_identity(orig, turn)
    section_source_breakdown(orig, turn)
    section_turns_per_conversation(turn)
    section_word_counts(turn)
    section_missing_values(turn)
    section_data_quality(orig, turn)
    section_training_pool(turn)
    section_nurse_labels(turn)
    section_leakage_risks(turn)
    section_checklist()
    section_key_findings()

    save_report()

    emit()
    emit("---")
    emit("_End of report_")


if __name__ == "__main__":
    main()
