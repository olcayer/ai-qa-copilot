import re


def words(text):
    return set(re.findall(r"[a-z0-9]+", text.lower())) - {
        "a", "the", "and", "to", "as", "an", "after", "by", "in", "for", "on"
    }


def rank(requirement, cases, query="", limit=5):
    terms = words(requirement["title"] + " " + requirement["description"])
    filters = words(query)
    matches = []
    for case in cases:
        title = words(case["title"])
        tags = words(" ".join(case["tags"]))
        searchable = title | tags | words(" ".join([case["area"], *case["steps"], case["expected"]]))
        score = 2 * len(title & terms) + len(tags & terms)
        if score and filters <= searchable:
            matches.append({**case, "score": score})
    return sorted(matches, key=lambda item: (-item["score"], item["id"]))[:limit]
