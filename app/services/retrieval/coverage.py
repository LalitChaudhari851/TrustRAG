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
_CURRENT = re.compile(r"\b(?:current(?:ly)?|latest|active|approved|in force)\b", re.I)
_RETIRED = re.compile(r"\b(?:archived|retired|obsolete|deprecated|discontinued)\b", re.I)
_COMPOUND = re.compile(r"\b(and|both|versus|compare|contrast|difference)\b", re.I)
_GENERIC = frozenset(
    "team service group system active current latest approved many long handles "
    "between supports support compare difference give return name only".split()
)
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
    current = bool(_CURRENT.search(query))
    compound = bool(_COMPOUND.search(query))
    if not selected or len(selected) >= 5 or not (current or _RELATION.search(query)):
        return None
    if len(selected) > 1 and not (compound or current):
        return None
    requested, _ = _features(query)
    primary = "\n".join(d["content"][:4000] for d in selected)
    covered, links = _features(primary)
    missing = requested - covered - _GENERIC
    revision_needed = current and not any(
        _CURRENT.search(d["content"][:4000]) and not _RETIRED.search(d["content"][:4000])
        for d in selected
    )
    ownership = re.search(r"\b(who|whose|owns?|maintains?|responsible|which team)\b", query, re.I)
    best, best_score = None, 0
    for doc in candidates[:10]:
        body = (doc.get("content") or "")[:4000]
        if not body.strip() or any(
            (doc.get("id") and doc["id"] == d.get("id")) or body == d["content"][:4000]
            for d in selected
        ):
            continue
        if current and _RETIRED.search(body):
            continue
        terms, pairs = _features(body)
        # A named bridge is a shared adjacent term pair absent from the query.
        bridge = len(selected) == 1 and any(
            len({a, b} - requested) >= (1 if ownership else 2) for a, b in links & pairs
        )
        new_terms = missing & terms
        overlap = len((terms & requested) - _GENERIC)
        same_source = any(doc.get("source") == d.get("source") for d in selected)
        if same_source and not compound:
            bridge = False
        revision = revision_needed and _CURRENT.search(body) and overlap >= 2
        facet = compound and new_terms and (overlap >= 2 or (same_source and terms & covered & requested))
        if not (bridge or facet or revision):
            continue
        score = 3 * bool(revision) + 2 * int(bridge) + len(new_terms)
        if score > best_score:
            best, best_score = doc, score
    return best
