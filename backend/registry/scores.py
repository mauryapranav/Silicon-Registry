"""Scores derived from explicit, evaluated outcomes."""
from collections import Counter


OUTCOME_WEIGHTS = {'works': 100, 'workaround': 75, 'issues': 50, 'fails': 0}


def compatibility_score(counts):
    """Return weighted score and coverage without interpreting untested evidence."""
    tested = sum(counts.get(outcome, 0) for outcome in OUTCOME_WEIGHTS)
    score = sum(counts.get(outcome, 0) * weight for outcome, weight in OUTCOME_WEIGHTS.items())
    return {
        'score': round(score / tested, 1) if tested else None,
        'tested': tested,
        'not_tested': counts.get('not_tested', 0),
        'not_present': counts.get('not_present', 0),
    }


def report_compatibility(document):
    return compatibility_score(Counter(row['outcome'] for row in document.get('observations', [])))
