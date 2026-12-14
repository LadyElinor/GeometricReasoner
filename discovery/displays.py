"""Read literal name fields without turning display strings into identity claims."""

import re
from collections import defaultdict
from difflib import SequenceMatcher

from .attribution import reference

HEADER = re.compile(r"(?im)^[ \t]*(from|to|cc|bcc|reply-to):([^\r\n]*)")
# Split at address boundaries before looking for inverted names. Double spaces
# often mark a removed address in plain text produced from a scanned page.
BREAK = re.compile(
    r"<[^>]*>|\[mailto:[^\]]*\]?|[^\s;<>]*@[^\s;<>]*|;|\t+| {2,}", re.IGNORECASE
)
WORD = r"[^\W\d_][\w’'\-]*\.?"
INVERTED = re.compile(rf"({WORD}),[ ]+({WORD}(?: [A-Z]\.?)?)$")
DIRECT = re.compile(rf"{WORD}(?: {WORD}){{1,5}}$")


def display(raw):
    """Return a comparison spelling only. Keep the original in the source."""
    value = raw.strip(" \t'\"<>")
    inverted = INVERTED.fullmatch(value)
    if inverted:
        value = inverted[2] + " " + inverted[1]
    elif not DIRECT.fullmatch(value):
        return None
    words = value.split()
    if not words[0][0].isupper() or not words[-1][0].isupper():
        return None
    if len(words[-1].rstrip(".")) < 2 or not all(
        w.rstrip(".").replace("-", "").replace("'", "").replace("’", "").isalpha()
        for w in words
    ):
        return None
    return " ".join(w.casefold().rstrip(".") for w in words)


def headers(texts):
    rows = {}
    ranges = defaultdict(list)
    for source, text in sorted(texts.items()):
        for match in HEADER.finditer(text):
            ranges[source].append(match.span())
            start = match.start(2)
            for stop, next_start in [
                *(m.span() for m in BREAK.finditer(text, start, match.end(2))),
                (match.end(2), match.end(2)),
            ]:
                raw = text[start:stop]
                label = raw.strip(", \t'\"<>")
                form = display(label)
                if form:
                    a = start + raw.index(label)
                    bounds = [a, a + len(label)]
                    rows[reference(source, bounds)] = {
                        "source": source,
                        "span": bounds,
                        "surface": " ".join(label.casefold().split()),
                        "header": match[1].casefold(),
                        "field_span": list(match.span(1)),
                        "spelling": form,
                    }
                start = next_start
    return rows, ranges


def near_spellings(rows):
    """Flag one-character variants for inspection, never merge on similarity."""
    by_word = defaultdict(set)
    by_form = {}
    for key, row in rows.items():
        form = row["spelling"]
        by_form.setdefault(form, key)
        for word in form.split():
            if len(word) >= 3:
                by_word[word].add(form)
    result = {}
    for form, key in by_form.items():
        options = set().union(*(by_word.get(w, set()) for w in form.split()))
        for other in sorted(options):
            if other <= form or abs(len(other) - len(form)) > 1:
                continue
            edits = [
                max(j - i, n - m)
                for op, i, j, m, n in SequenceMatcher(None, form, other).get_opcodes()
                if op != "equal"
            ]
            if edits == [1]:
                result.setdefault(form, []).append(by_form[other])
                result.setdefault(other, []).append(key)
    return result


def field_index(rows):
    """Index a supplied text column from (document, value) rows, without IDs for people."""
    groups = defaultdict(list)
    for number, (source, label) in enumerate(rows, 1):
        if (
            not isinstance(source, str)
            or not source.strip()
            or not isinstance(label, str)
        ):
            raise ValueError("expected a source and a text field")
        spelling = " ".join(label.casefold().split())
        if spelling:
            groups[spelling].append(
                {"source": source, "row": number, "span": [0, len(label)]}
            )
    return {"review_only": True, "basis": "spelling_only", "groups": dict(groups)}
