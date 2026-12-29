"""REQ-001 synthetic login panel. The model reads fields, the server decides."""
import re

# The demo models a fresh sequence of failures up to and including lockout.
EXPECTED = {0: "Active", 1: "Active", 2: "Active", 3: "Active", 4: "Active", 5: "Locked"}


def extract(data):
    if not isinstance(data, dict):
        return None, None
    if set(data) == {"observation", "concern", "next"}:
        # Compatibility with the recorded Phase 4 wording. Ignore all AI judgments.
        text = data["observation"]
        if not isinstance(text, str):
            return None, None
        match = re.fullmatch(
            r"(?:The )?failed sign-in attempts (?:count is|show) (\d),? (?:but the|but|and) "
            r"account status (?:shows as|is still shown as|is) (Active|Locked)"
            r"( without any lockout indication| with 'Sign-in blocked' button visible)?\.",
            text, re.I)
        if not match:
            return None, None
        count, status, detail = match.groups()
        if detail and ("blocked" in detail.lower()) != (status.lower() == "locked"):
            return None, None
        return int(count), status.title()
    if set(data) != {"attempts", "status"}:
        return None, None
    count, status = data["attempts"], data["status"]
    return (count if type(count) is int and count in EXPECTED else None,
            status if status in ("Active", "Locked") else None)


def evaluate(data, question="next"):
    attempts, status = extract(data)
    expected = EXPECTED.get(attempts)
    if not expected or status is None:
        verdict = "Insufficient evidence"
        reason = "The failure count or account status is missing, ambiguous or outside the demo range."
        step = "Show both the failed attempt count and account status clearly, then review a new image."
    else:
        verdict = "Expected behaviour" if status == expected else "Potential defect"
        reason = f"REQ-001 expects {expected} after {attempts} failed attempts."
        if attempts == 5:
            step = "Try valid credentials immediately. Verify access stays blocked (TC-003)."
            if status == "Active":
                step += " If access is denied, investigate a stale status label."
        elif status == "Locked":
            step = "Reset the demo and repeat with a fresh account. Check for an early lock before failure five."
        elif attempts == 4 and question != "boundary":
            step = "Sign in with valid credentials and verify the dashboard opens (TC-002)."
        else:
            step = "Verify the account stays active through four failures and locks on the fifth (TC-001)."
    return {"attempts": attempts, "status": status, "classification": verdict,
            "reason": reason, "next": step}
