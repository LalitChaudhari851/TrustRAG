"""Retain a complementary passage from the already authorized candidate pool."""
import re

# A comparison needs evidence for both subjects. A relationship may name only
# the first entity, with the second entity discoverable in its documentation.
_RELATION = re.compile(
    r"\b(compare|contrast|versus|difference|both|and|who|whose|owns?|maintains?|"
    r"handles?|responsible|which (?:team|service|group)|how (?:long|many)|"
    r"depends? on|required for)\b", re.I
)
_WORD = re.compile(r"[\w-]+")
_COMMON = frozenset(
    "what which when where who whom whose why how there here do does will did would "
    "about for the with a an at of to can if from in or as this that and on its "
    "is are by it be was were before after has have had gives between both".split()
)


def _features(text):
    words = _WORD.findall(text.casefold())
    terms = {w for w in words if len(w) >= 3 and w not in _COMMON}
    pairs = {(a,b) for a,b in zip(words,words[1:]) if a in terms and b in terms}
    return terms, pairs


def complement(query, candidates, selected):
    """One extra source at most. Never bypass a whole-query refusal."""
    if len(selected) != 1 or not _RELATION.search(query):
        return None
    requested, _ = _features(query)
    covered, links = _features(selected[0]["content"][:4000])
    missing = requested - covered
    ownership = re.search(r"\b(who|whose|owns?|maintains?|responsible|which team)\b", query, re.I)
    best, best_score = None, 0
    for doc in candidates[:10]:
        if doc.get("source") == selected[0].get("source") or not doc.get("content"):
            continue
        terms, pairs = _features(doc["content"][:4000])
        # A named bridge is a shared adjacent term pair absent from the query.
        bridge = any(len({a, b} - requested) >= (1 if ownership else 2) for a, b in links & pairs)
        new_terms = missing & terms
        if not bridge and (not new_terms or len(terms & requested) < 2):
            continue
        score = 2 * int(bridge) + len(new_terms)
        if score > best_score:
            best, best_score = doc, score
    return best
