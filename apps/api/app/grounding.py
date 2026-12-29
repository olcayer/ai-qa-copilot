"""Conservative offline checks for the small synthetic catalog."""
import re

# Concept normalization captures paraphrases without embedding private drafts.
CONCEPTS = {
    "expiry": r"timeout|time out|expir|15 minutes|quarter of an hour",
    "recovery": r"unlock|restor|release lock|after timeout|login attempt exactly|access again",
    "minimum": r"minimum|too short|short password|below the limit",
    "length_error": r"length error|reject short|too short",
    "mismatch": r"mismatch|different value|do not match|does not match",
    "logout": r"log ?out|sign ?out|end session",
    "revoke": r"revok|rescind|withdraw|cancel invitation",
    "invite": r"invit|join request",
    "disable": r"deactivat|disable|suspend",
    "restore": r"reactivat|restore an inactive|re-enable",
    "profile": r"profile|user|member",
    "viewer": r"viewer|read.only",
    "editor": r"editor|write access",
    "edit": r"edit\b|rename|modif|update|write controls",
    "rejected": r"denied|reject|block|unavailable|forbidden|cannot|disappear",
    "email": r"email|mailbox|address",
    "alias": r"alias|plus.tag|plus addressing",
    "space": r"whitespace|outer spaces|trim|surrounding spaces",
    "malformed": r"malformed|invalid format|missing @",
    "isolation": r"other team|cross.team|blue|only red",
    "search": r"search|look up|find",
    "valid_login": r"\bvalid credentials|\bcorrect password|sign in correctly",
    "lockout": r"lockout|lock the|account locks|lock account|locked out",
    "bad_login": r"incorrect password|failed attempt|wrong password|bad guess",
}
NUMBERS = dict(zip("zero one two three four five six seven eight nine ten".split(), range(11)))
NUMBERS.update(first=1, second=2, fourth=4, fifth=5, fifteen=15, once=1)


def normalize(text):
    return re.sub(r"\b[a-z]+\b", lambda m: str(NUMBERS.get(m[0], m[0])), text.casefold())


def signature(item):
    title = item.get("scenario") or item["title"]
    text = normalize(" ".join([title, *item["steps"], item["expected"]]))
    tokens = set(re.findall(r"[a-z0-9]+", text)) - set("the and an a to in with is of after as for on".split())
    concepts = {name for name, pattern in CONCEPTS.items() if re.search(pattern, text)}
    return title.casefold(), tokens, concepts, set(re.findall(r"\d+", text))


def duplicate(a, b):
    title, tokens, concepts, numbers = a
    other, words, meanings, values = b
    if title == other:
        return "same title"
    if numbers and values and numbers.isdisjoint(values):
        return None
    if len(tokens & words) / max(1, len(tokens | words)) >= 0.65:
        return "keyword overlap"
    # Require matching intent, not just common topic words.
    shared = concepts & meanings
    if ({"expiry", "recovery"} <= shared or
            ({"minimum", "length_error"} <= shared and numbers & values) or
            (len(shared) >= 2 and concepts == meanings and numbers == values)):
        return "similar intent"
    return None


def conflict(expected, recommendation):
    def direction(text):
        if "otherwise" in text or " | " in text:
            return 0  # Conditional and paired outcomes have no single polarity.
        if re.search(r"do not allow|not accessible|deny|denied|reject|block|unavailable|prevent access|disappear", text):
            return -1
        if re.search(r"allow|accessible|accept|grant|access is restored|permit", text):
            return 1
        return 0

    expected, recommendation = expected.lower(), recommendation.lower()
    return (direction(expected) * direction(recommendation) == -1 or
            (re.search(r"until .*refresh|after .*refresh|delay", expected)
             and re.search(r"immediate|without .*refresh", recommendation)))


def assess(drafts, sources, catalog, approved=()):
    evidence = {c["id"]: c for c in sources}
    known = [(str(c["id"]), c, signature(c)) for c in [*catalog, *approved]]
    signatures = list(map(signature, drafts))
    for i, draft in enumerate(drafts):
        cited = [evidence[key] for key in draft["sources"]]
        reasons = []
        matches = []
        others = [(f"Draft {j+1}", drafts[j], sig) for j, sig in enumerate(signatures) if i != j]
        combined = len(cited) == 2 and draft["steps"] == [step for c in cited for step in c["steps"]]
        for key, candidate, sig in known + others:
            if combined and key in draft["sources"]:
                continue  # A component is expected to overlap its paired check.
            reason = duplicate(signatures[i], sig)
            if combined and set(candidate.get("sources", [])) == set(draft["sources"]) and (
                    sorted(candidate["steps"]) == sorted(draft["steps"])):
                reason = "same regression pair"
            if reason:
                matches.append(f"{key} ({reason})")
        prose = " ".join([draft["scenario"], *draft["steps"], draft["expected"], draft["recommendation"]])
        facts = " ".join(" ".join([s["title"], *s["steps"], s["expected"]]) for s in cited)
        numbers = lambda text: set(re.findall(r"\d+(?:\.\d+)?", normalize(text)))
        unknown = numbers(prose) - numbers(facts)
        if unknown:
            reasons.append("Unverified numeric values: " + ", ".join(sorted(unknown)))
        expected = " | ".join(c["expected"] for c in cited)
        # Do not compare polarity across independent outcomes in a paired check.
        reversed_outcome = len(cited) == 1 and conflict(expected, draft["expected"])
        if reversed_outcome or conflict(draft["expected"], draft["recommendation"]):
            reasons.append("Conflicting outcomes or timing in the evidence, expected result or recommendation.")
            status = "unsupported_or_contradictory"
        elif matches:
            status = "potential_duplicate"
        else:
            status = "evidence_supported"
        # Only independent, verbatim checks may be combined without inventing a transition.
        if draft["expected"] != expected:
            reasons.append("Confirm the proposed result against the cited outcomes.")
        if draft["steps"] != [step for c in cited for step in c["steps"]]:
            reasons.append("Confirm the proposed actions and preconditions.")
        if draft["scenario"] != " + ".join(c["title"] for c in cited):
            reasons.append("Confirm the proposed rule with a reviewer.")
        if draft["recommendation"] != "Verify each cited case independently.":
            reasons.append("Recommendation differs from the verified independent-check instruction.")
        if len(set(draft["sources"])) != len(cited) or len(cited) > 2:
            reasons.append("Use one or two distinct evidence sources.")
        if reasons and status == "evidence_supported":
            status = "requires_clarification"
        draft.update(classification=status, reasons=reasons, duplicates=matches, regression_pair=combined,
                     evidence=[{"id": c["id"], "expected": c["expected"], "steps": c["steps"]} for c in cited])
    return drafts
