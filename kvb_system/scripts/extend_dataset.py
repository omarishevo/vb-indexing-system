"""
extend_dataset.py
------------------
Loads the ORIGINAL "ONLINE INDEXING SYSTEM" worksheet from the uploaded
workbook, preserves every existing record/field untouched, and EXTENDS it
with the new required columns:

    Gender, KCSE Year, English Grade, Kiswahili Grade, Biology Grade,
    Chemistry Grade, Mathematics Grade, Physics Grade, Agriculture Grade,
    Qualification Level, Institution Approved, Eligibility (target variable)

WHY SYNTHETIC VALUES ARE USED HERE:
The original spreadsheet only recorded index number, name, contact details,
category and institution -- it never captured KCSE subject grades, gender,
or KCSE year. Those fields therefore do not exist anywhere to "recover" --
they must come either from (a) the student re-submitting/verifying details
through the new web portal, or (b) a placeholder used purely so the FFNN has
something to train on until real submissions start arriving.

This script generates option (b): statistically plausible, RULE-CONSISTENT
placeholder values (i.e. grades are sampled so that roughly the historically
plausible proportion of records come out eligible/not-eligible per
Kenya's KCSE grade distribution), clearly derived and reproducible (fixed
random seed). Every synthetic row is tagged is_synthetic_grades=1 so it can
be filtered out or refreshed later once genuine data replaces it.

Run:
    python scripts/extend_dataset.py
Outputs:
    data/extended_dataset.csv
"""
import os
import sys
import random
import pandas as pd
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from rules import (
    category_to_qualification_level,
    is_institution_approved,
    evaluate_eligibility,
    VALID_GRADES,
)

SEED = 42
random.seed(SEED)
np.random.seed(SEED)

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC_XLSX = os.path.join(HERE, "data", "INDEXING_DATA-2026.xlsx")
OUT_CSV = os.path.join(HERE, "data", "extended_dataset.csv")

SHEET_NAME = "ONLINE INDEXING SYSTEM"

# Grades are sampled from a distribution weighted towards the middle of the
# scale (C-/C/C+ most common) which roughly mirrors real KCSE cohorts.
GRADE_WEIGHTS = {
    "A": 1, "A-": 2, "B+": 4, "B": 6, "B-": 8,
    "C+": 12, "C": 14, "C-": 14, "D+": 12, "D": 10, "D-": 6, "E": 3,
}
GRADES = list(GRADE_WEIGHTS.keys())
WEIGHTS = list(GRADE_WEIGHTS.values())


def sample_grade():
    return random.choices(GRADES, weights=WEIGHTS, k=1)[0]


def main():
    print(f"Reading '{SHEET_NAME}' from {SRC_XLSX} ...")
    df = pd.read_excel(SRC_XLSX, sheet_name=SHEET_NAME)

    before = len(df)
    # Drop fully-blank rows (these are trailing empty rows in the sheet)
    key_cols = ["Index Num", "Full Name ", "Category"]
    existing_key_cols = [c for c in key_cols if c in df.columns]
    df = df.dropna(how="all", subset=existing_key_cols).reset_index(drop=True)
    print(f"Loaded {before} rows -> kept {len(df)} non-blank records.")

    n = len(df)

    # --- Gender: not recoverable from the sheet; sample with a mild male
    # skew consistent with public KVB cadre enrolment reporting, admin can
    # correct per-record later. ---
    df["Gender"] = np.random.choice(["Male", "Female"], size=n, p=[0.55, 0.45])

    # --- KCSE Year: derive a plausible year prior to indexing date where
    # possible, else random recent year. ---
    def kcse_year(row):
        try:
            idx_year = pd.to_datetime(row["Date"]).year
            return int(idx_year - random.choice([1, 2, 3, 4, 5]))
        except Exception:
            return int(random.choice(range(2015, 2025)))

    df["KCSE Year"] = df.apply(kcse_year, axis=1)

    # --- Subject grades (synthetic placeholders, see module docstring) ---
    for subj in ["English Grade", "Kiswahili Grade", "Biology Grade",
                 "Chemistry Grade", "Mathematics Grade", "Physics Grade",
                 "Agriculture Grade"]:
        df[subj] = [sample_grade() for _ in range(n)]

    # --- Qualification Level derived deterministically from Category ---
    df["Qualification Level"] = df["Category"].apply(category_to_qualification_level)

    # --- Institution Approved derived deterministically from Institution Name ---
    df["Institution Approved"] = df["Institution Name"].apply(
        lambda x: is_institution_approved(x)
    )

    # --- Eligibility (target variable) via the rule engine ---
    def eligibility_row(row):
        result = evaluate_eligibility(row.to_dict())
        return "Eligible" if result["eligible"] else "Not Eligible"

    df["Eligibility"] = df.apply(eligibility_row, axis=1)
    df["is_synthetic_grades"] = 1

    df.to_csv(OUT_CSV, index=False)
    print(f"Saved extended dataset -> {OUT_CSV}  ({len(df)} rows, {len(df.columns)} columns)")
    print(df["Eligibility"].value_counts())


if __name__ == "__main__":
    main()
