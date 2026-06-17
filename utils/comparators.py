"""Expected-vs-actual helpers.

Two modes:
  - Structured data (DB rows, API fields): exact / subset matching.
  - AI free-text replies: keyword / intent matching (never exact string match).
"""


def assert_keywords_present(text: str, keywords: list[str], any_of: bool = False):
    """Check that an AI reply mentions the expected things.

    any_of=False -> ALL keywords must be present (case-insensitive).
    any_of=True  -> at least ONE keyword must be present.
    """
    haystack = (text or "").lower()
    found = [kw for kw in keywords if kw.lower() in haystack]
    if any_of:
        assert found, f"Expected at least one of {keywords} in reply: {text!r}"
    else:
        missing = [kw for kw in keywords if kw.lower() not in haystack]
        assert not missing, f"Reply missing keywords {missing}. Reply: {text!r}"
    return found


def asks_for_details(text: str, details: list[str]) -> bool:
    """True if the AI reply appears to ask for the given detail fields."""
    haystack = (text or "").lower()
    return any(d.lower() in haystack for d in details)


def match_subset(expected: dict, actual: dict, path: str = "") -> list[str]:
    """Return a list of mismatches where actual does not contain expected.

    Every key in `expected` must exist in `actual` with an equal value.
    Extra keys in `actual` are ignored. Empty list == match.
    """
    mismatches = []
    for key, exp_val in expected.items():
        loc = f"{path}.{key}" if path else key
        if key not in actual:
            mismatches.append(f"missing key: {loc}")
            continue
        act_val = actual[key]
        if isinstance(exp_val, dict) and isinstance(act_val, dict):
            mismatches.extend(match_subset(exp_val, act_val, loc))
        elif str(exp_val) != str(act_val):
            mismatches.append(f"{loc}: expected {exp_val!r}, got {act_val!r}")
    return mismatches


def assert_matches(expected: dict, actual: dict) -> None:
    mismatches = match_subset(expected, actual)
    assert not mismatches, "Record mismatch:\n  " + "\n  ".join(mismatches)
