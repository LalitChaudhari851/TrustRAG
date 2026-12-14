"""Bounded two-passage evidence paths over already authorized search hits."""
import re
from collections import defaultdict

_WORD = re.compile(r"[\w-]+")
_CODE = re.compile(r"(?=.*[a-z])(?=.*\d)[\w-]{4,}", re.I)
_HISTORY = re.compile(
    r"\b(previous|before|old|history|historical|obsolete|retired|legacy|archived|prior|"
    r"past|formerly|was|were|changed|replaced|version|revision|v\d+|r\d+)\b", re.I
)
_SUPERSEDED = re.compile(r"^\s*[#* ]*(retired|obsolete|deprecated|superseded|archived)\b", re.I)
_RELATION = re.compile(
    r"\b(who|whose|where|which (?:group|team|city|department)|maintain\w*|responsible|"
    r"owner\w*|depend\w*|required|behind|handles?|operates?|supports?|managed|operated)\b", re.I
)


def _keys(text):
    """Candidate-specific references, not a dictionary of domain entities."""
    words = list(_WORD.finditer(text))
    for i, match in enumerate(words):
        word = match.group()
        if _CODE.fullmatch(word):
            yield word.casefold()
        # Require a named phrase rather than a common word at a sentence start.
        if i + 1 < len(words) and word[0].isupper() and len(word) > 2:
            adjacent = words[i + 1].group()
            gap = text[match.end():words[i + 1].start()]
            if i and not text[words[i - 1].end():match.start()].isspace() and not adjacent[0].isupper():
                continue
            if (i or adjacent[0].isupper()) and gap.isspace() and len(adjacent) > 2 and adjacent.isalpha():
                yield word.casefold() + " " + adjacent.casefold()


def _path(query, pool, selected):
    terms = set(_WORD.findall(query.casefold()))
    index = defaultdict(list)
    for i, doc in enumerate(pool):
        for key in set(_keys(doc["content"][:4000])):
            if key.split()[0] not in terms:
                index[key].append(i)

    selected_sources = {d["source"] for d in selected}
    best, best_score = None, None
    for key in sorted(index):
        hits = index[key]
        # Common boilerplate, or a link with several possible destinations.
        if len({pool[i]["source"] for i in hits}) != 2:
            continue
        for i in hits:
            anchor = pool[i]
            if anchor["source"] not in selected_sources:
                continue
            # Constrain the first hop to the subject, including the linking span.
            text = anchor["content"][:4000]
            shared = {w for w in _WORD.findall(text.casefold()) if len(w) >= 4 and w in terms}
            if len(shared) < 2:
                continue
            for j in hits:
                target = pool[j]
                if target["source"] == anchor["source"]:
                    continue
                score = (len(shared), int(anchor in selected), -i-j)
                if best_score is None or score > best_score:
                    best_score, best = score, (anchor, target)
    return best


def select_context(query, raw, selected, supplement=None):
    """Keep relevance gates, cap five cards and reuse only the first 30 authorized hits."""
    if not selected:
        return []
    pool = [d for d in raw[:30] if d.get("source") and (d.get("content") or "").strip()]
    fallback = selected + ([supplement] if supplement else [])
    if not pool or not all(d.get("source") for d in selected):
        return fallback[:5]
    if not _HISTORY.search(query):
        # Restrict suppression to an explicit old-status heading, never a passing
        # mention of deprecation in a current document or the only evidence.
        current = [d for d in fallback if not _SUPERSEDED.match(d["content"])]
        if current:
            fallback = current
            selected = [d for d in selected if d in current]
            pool = [d for d in pool if not _SUPERSEDED.match(d["content"])]

    if selected and _RELATION.search(query):
        pair = _path(query, pool, selected)
        if pair:
            result = []
            seen = set()
            for doc in (selected[0], *pair, *selected[1:]):
                key = doc.get("id") or (doc["source"], doc["content"])
                if key not in seen:
                    seen.add(key)
                    result.append(doc)
            return result[:5]
    return fallback[:5]
