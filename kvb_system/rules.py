"""
rules.py
--------
Rule-based validation engine for Kenya Veterinary Board (KVB) qualification
requirements. This runs BEFORE the FFNN prediction, and its verdict is the
authoritative one shown to admins -- the neural network is used as a
supporting confidence score / secondary opinion, not as the final decision
maker (this mirrors the "rule-based validation before prediction" workflow
requested).

IMPORTANT / CONFIGURABLE:
The exact grade thresholds below are illustrative defaults modeled on typical
KVB-published minimum entry requirements for Animal Health / Veterinary
para-professional training (Certificate / Diploma / Bachelor's, and the
"Upgrading" pathways). Your data did not include official KVB threshold
documents, so these numbers are centralised in GRADE_REQUIREMENTS below and
should be reviewed/adjusted by an academic registrar or KVB liaison officer
before this is relied on for real admission decisions. Everything is driven
from this one config block, so updating requirements later is a one-line change.
"""

# ---------------------------------------------------------------------------
# Grade point mapping (standard 8-4-4 KCSE scale)
# ---------------------------------------------------------------------------
GRADE_POINTS = {
    "A": 12, "A-": 11, "B+": 10, "B": 9, "B-": 8,
    "C+": 7, "C": 6, "C-": 5, "D+": 4, "D": 3, "D-": 2, "E": 1,
}

VALID_GRADES = list(GRADE_POINTS.keys())

# ---------------------------------------------------------------------------
# Qualification levels recognised by the system, derived from "Category"
# ---------------------------------------------------------------------------
QUALIFICATION_LEVELS = [
    "Certificate",
    "Upgrading Certificate",
    "Diploma",
    "Upgrading Diploma",
    "Bachelor's Degree",
]

CATEGORY_TO_LEVEL = {
    "Certificate in Animal Health and Production": "Certificate",
    "Certificate in Animal Health and Range Managment": "Certificate",
    "Upgrading to Certificate in Animal Health and Production": "Upgrading Certificate",
    "Upgrading Certificate in Animal Health and Production": "Upgrading Certificate",
    "Diploma in Animal Health and Production": "Diploma",
    "Diploma in Animal Health and Range Managment": "Diploma",
    "Upgrading to Diploma in Animal Health and Production": "Upgrading Diploma",
    "Bachelor of Science in Animal Health and Production": "Bachelor's Degree",
}


_CATEGORY_TO_LEVEL_NORMALIZED = None


def category_to_qualification_level(category: str) -> str:
    global _CATEGORY_TO_LEVEL_NORMALIZED
    if _CATEGORY_TO_LEVEL_NORMALIZED is None:
        _CATEGORY_TO_LEVEL_NORMALIZED = {
            _normalize(k): v for k, v in CATEGORY_TO_LEVEL.items()
        }
    if not category:
        return "Certificate"
    return _CATEGORY_TO_LEVEL_NORMALIZED.get(_normalize(category), "Certificate")


# ---------------------------------------------------------------------------
# Approved training institutions (extracted from the historical dataset).
# Anything not on this list is flagged for manual admin review rather than
# auto-rejected, since new/legitimate institutions may simply be missing here.
# ---------------------------------------------------------------------------
APPROVED_INSTITUTIONS = {
    "AHITI Kabete",
    "AHITI Nyahururu",
    "AHITI Ndomba",
    "Bukura Agricultural College",
    "Baraton College",
    "Livestock Training Institute - Wajir (GRIFTU)",
    "Kisii National Polytechnic",
    "Kenya YMCA College of Agriculture and Technology",
    "Eldoret Technical Training Institute",
    "Africa International Technical College (AITEC)",
    "Chuka University",
    "Egerton University",
    "University of Nairobi",
    "Mount Kenya University",
}


def _normalize(text: str) -> str:
    """Collapse non-breaking spaces / repeated whitespace so real-world messy
    spreadsheet text (e.g. 'AHITI\\xa0Kabete') still matches cleanly."""
    if not text:
        return ""
    return " ".join(str(text).replace("\xa0", " ").split())


_APPROVED_NORMALIZED = {_normalize(name) for name in APPROVED_INSTITUTIONS}


def is_institution_approved(institution: str) -> bool:
    if not institution:
        return False
    return _normalize(institution) in _APPROVED_NORMALIZED


# ---------------------------------------------------------------------------
# Minimum requirements per qualification level.
#   mean_points        -> minimum overall mean grade (points)
#   required_subjects  -> dict of subject -> minimum points, applicant must
#                         meet ALL listed subjects at that level
#   any_of_subjects     -> list of subject-groups where at least one subject
#                         in each group must meet the given points
# ---------------------------------------------------------------------------
GRADE_REQUIREMENTS = {
    "Certificate": {
        "mean_points": GRADE_POINTS["D+"],
        "required_subjects": {
            "English Grade": GRADE_POINTS["D"],
            "Kiswahili Grade": GRADE_POINTS["D"],
        },
        "any_of_subjects": [
            {"Biology Grade": GRADE_POINTS["D+"], "Agriculture Grade": GRADE_POINTS["D+"]},
        ],
    },
    "Upgrading Certificate": {
        "mean_points": GRADE_POINTS["D+"],
        "required_subjects": {},
        "any_of_subjects": [],
    },
    "Diploma": {
        "mean_points": GRADE_POINTS["C-"],
        "required_subjects": {
            "English Grade": GRADE_POINTS["C-"],
        },
        "any_of_subjects": [
            {"Biology Grade": GRADE_POINTS["C-"], "Agriculture Grade": GRADE_POINTS["C-"]},
            {"Chemistry Grade": GRADE_POINTS["D+"], "Mathematics Grade": GRADE_POINTS["D+"], "Physics Grade": GRADE_POINTS["D+"]},
        ],
    },
    "Upgrading Diploma": {
        "mean_points": GRADE_POINTS["C-"],
        "required_subjects": {},
        "any_of_subjects": [],
    },
    "Bachelor's Degree": {
        "mean_points": GRADE_POINTS["C+"],
        "required_subjects": {
            "English Grade": GRADE_POINTS["C+"],
            "Biology Grade": GRADE_POINTS["C+"],
            "Chemistry Grade": GRADE_POINTS["C+"],
        },
        "any_of_subjects": [
            {"Mathematics Grade": GRADE_POINTS["C"], "Physics Grade": GRADE_POINTS["C"]},
        ],
    },
}

SUBJECT_FIELDS = [
    "English Grade", "Kiswahili Grade", "Biology Grade", "Chemistry Grade",
    "Mathematics Grade", "Physics Grade", "Agriculture Grade",
]


def _points(grade):
    if grade is None:
        return 0
    return GRADE_POINTS.get(str(grade).strip(), 0)


def mean_points(applicant: dict) -> float:
    vals = [_points(applicant.get(f)) for f in SUBJECT_FIELDS if applicant.get(f)]
    if not vals:
        return 0.0
    return sum(vals) / len(vals)


def evaluate_eligibility(applicant: dict) -> dict:
    """
    applicant: dict-like with keys matching column names, e.g.:
        {
          'Category': ..., 'Institution Name': ...,
          'English Grade': 'C+', 'Kiswahili Grade': 'C', ...
        }

    Returns:
        {
          'eligible': bool,
          'qualification_level': str,
          'institution_approved': bool,
          'mean_points': float,
          'reasons': [str, ...]   # failure reasons, empty if eligible
          'needs_manual_review': bool
        }
    """
    reasons = []
    level = applicant.get("Qualification Level") or category_to_qualification_level(
        applicant.get("Category", "")
    )
    institution = applicant.get("Institution Name", "")
    approved = is_institution_approved(institution)
    needs_review = not approved

    if not approved:
        reasons.append(
            f"Institution '{institution}' is not on the approved KVB institutions list "
            f"(flagged for manual review, not auto-rejected)."
        )

    req = GRADE_REQUIREMENTS.get(level, GRADE_REQUIREMENTS["Certificate"])
    mp = mean_points(applicant)

    if mp < req["mean_points"]:
        reasons.append(
            f"Overall mean grade points ({mp:.1f}) below the minimum required "
            f"for {level} ({req['mean_points']})."
        )

    for subj, min_pts in req["required_subjects"].items():
        if _points(applicant.get(subj)) < min_pts:
            reasons.append(f"{subj} does not meet the minimum requirement for {level}.")

    for group in req["any_of_subjects"]:
        if not any(_points(applicant.get(subj)) >= pts for subj, pts in group.items()):
            subj_list = ", ".join(group.keys())
            reasons.append(f"None of [{subj_list}] meet the minimum requirement for {level}.")

    eligible = len(reasons) == 0 and approved

    return {
        "eligible": eligible,
        "qualification_level": level,
        "institution_approved": approved,
        "mean_points": round(mp, 2),
        "reasons": reasons,
        "needs_manual_review": needs_review,
    }
