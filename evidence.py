"""Measure support at sentence, passage and answer-group level."""
from collections import defaultdict
from dataclasses import dataclass
import re
from statistics import mean
from sklearn.feature_extraction.text import ENGLISH_STOP_WORDS

TOKEN = re.compile(r"\d+(?:[.,]\d+)*%?|[^\W\d_]+", re.UNICODE)
STOP = ENGLISH_STOP_WORDS - {"no", "nor", "not", "never", "without", "cannot"}
REFUSAL = re.compile(r"\b(?:cannot|can't|not (?:mentioned|provided|specified)|insufficient|unable)\b", re.I)


@dataclass(frozen=True)
class Answer:
    id: str
    source: str
    question: str
    passages: tuple[str, ...]
    answer: str


def words(text):
    return [term for term in TOKEN.findall(text.casefold()) if term not in STOP]


def coverage(tokens, reference):
    return len(tokens & reference) / len(tokens) if tokens else 0.0


def inspect_answer(row, peers):
    """Return numeric features and a reviewer hint. No label or model identity required."""
    parts = [p.strip() for p in re.split(r"(?<=[.!?])\s+|\n+", row.answer) if p.strip()]
    evidence = [set(words(p)) for p in row.passages]
    union = set.union(*evidence)
    tokens = words(row.answer)
    unique = set(tokens)
    question = set(words(row.question))
    numeric = {t for t in unique if t[0].isdigit()}
    pairs = set(zip(tokens, tokens[1:]))
    supported = set()
    for passage in row.passages:
        seq = words(passage)
        supported.update(zip(seq, seq[1:]))
    alignments = []
    for sentence in parts:
        terms = set(words(sentence))
        scores = [coverage(terms, passage) for passage in evidence]
        best = max(range(len(scores)), key=scores.__getitem__)
        alignments.append((scores[best], best, sentence, sorted(terms - union)))
    worst = min(alignments, key=lambda item: item[0])
    peer_sets = [p for other, p in peers if other != row.id]
    peer_scores = [len(unique & p) / max(1, len(unique | p)) for p in peer_sets]
    passage_scores = sorted((coverage(unique, p) for p in evidence), reverse=True)
    features = [
        len(tokens), len(unique), len(parts), len(union), len(question),
        coverage(unique, union), coverage(pairs, supported),
        coverage(question, unique), coverage(question, union),
        len(unique - union - question), len(numeric), len(numeric - union),
        passage_scores[0], passage_scores[0] - (passage_scores + [0])[1],
        worst[0], mean(hit[0] for hit in alignments),
        len(set(hit[1] for hit in alignments)),
        mean(peer_scores) if peer_scores else -1, max(peer_scores, default=-1),
        len(unique - set().union(*peer_sets)) if peer_sets else -1,
        int(bool(REFUSAL.search(row.answer))),
    ]
    hint = dict(sentence=worst[2], passage=row.passages[worst[1]],
                missing=worst[3], unsupported_numbers=sorted(numeric - union),
                overlap=round(worst[0], 3))
    return features, hint


def vectorize(rows):
    groups = defaultdict(list)
    context = {}
    seen = set()
    for row in rows:
        if row.id in seen or not row.id or not row.source or not row.answer.strip():
            raise ValueError("Supply unique IDs, source IDs and nonempty answers")
        seen.add(row.id)
        if not row.passages or not row.question.strip() or any(not p.strip() for p in row.passages):
            raise ValueError("A question and nonempty passages are required")
        key = (row.question, row.passages)
        if context.setdefault(row.source, key) != key:
            raise ValueError(f"Conflicting evidence for source {row.source}")
        groups[row.source].append((row.id, set(words(row.answer))))
    if not rows:
        raise ValueError("Empty input")
    return zip(*(inspect_answer(row, groups[row.source]) for row in rows))
