"""Train on RAGTruth QA and build a queue for a fixed human review budget."""
import argparse
from collections import Counter
from dataclasses import asdict
import json
from pathlib import Path
import re

from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.metrics import average_precision_score
from threadpoolctl import threadpool_limits

from dataset import dataset
from evidence import Answer, vectorize
from report import render


def records(path):
    with path.open(encoding="utf-8-sig") as handle:
        for line in handle:
            if line.strip():
                yield json.loads(line)


def benchmark(root):
    contexts = {r["source_id"]: r["source_info"] for r in records(root / "source_info.jsonl")
                if r["task_type"] == "QA"}
    splits = {"train": [], "test": []}
    for r in records(root / "response.jsonl"):
        sid = r["source_id"]
        if sid not in contexts:
            continue
        info = contexts[sid]
        chunks = re.split(r"(?im)^\s*passage\s+\d+\s*:", info["passages"])
        passages = tuple(p.strip() for p in chunks if p.strip())
        row = Answer(r["id"], sid, info["question"], passages, r["response"])
        splits[r["split"]].append((row, int(bool(r["labels"]))))
    train, test = splits["train"], splits["test"]
    if {r.source for r, _ in train} & {r.source for r, _ in test}:
        raise ValueError("Shared sources across benchmark splits")
    return train, test


def load_batch(path):
    rows = []
    for item in records(path):
        if not isinstance(item["passages"], list):
            raise ValueError("passages must be a list")
        rows.append(Answer(str(item["id"]), str(item["source"]), item["question"],
                           tuple(item["passages"]), item["answer"]))
    return rows


def choose(rows, scores, budget, cap=None):
    if budget < 1 or (cap is not None and cap < 1):
        raise ValueError("Budget and per-question cap must be positive")
    count = Counter()
    order = []
    for i in sorted(range(len(rows)), key=lambda i: (-scores[i], rows[i].id)):
        source = rows[i].source
        if cap and count[source] >= cap:
            continue
        count[source] += 1
        order.append(i)
        if len(order) == budget:
            break
    return order


def evaluate(y, scores, rows, selected):
    hits = sum(y[i] for i in selected)
    expected = sum(y) * len(selected) / len(y)
    return dict(answers=len(y), annotated=sum(y), reviewed=len(selected), found=hits,
                distinct_questions=len({rows[i].source for i in selected}),
                random_expected=round(expected, 2), lift=round(hits / expected, 3),
                precision=round(hits / len(selected), 4), recall=round(hits / sum(y), 4),
                average_precision=round(float(average_precision_score(y, scores)), 4))


@threadpool_limits.wrap(limits=2)
def run(args):
    train, test = benchmark(dataset(args.data, args.fetch))
    train_rows, target = zip(*train)
    matrix, _ = vectorize(train_rows)
    model = HistGradientBoostingClassifier(max_iter=110, max_leaf_nodes=12,
                                           learning_rate=0.07, l2_regularization=2.0,
                                           early_stopping=False, random_state=42)
    model.fit(matrix, target)
    rows = load_batch(args.input) if args.input else [r for r, _ in test]
    features, hints = vectorize(rows)
    scores = model.predict_proba(features)[:, 1]
    selected = choose(rows, scores, args.budget, args.cap)
    summary = dict(training_answers=len(train), requested_budget=args.budget,
                   per_question_cap=args.cap, batch_size=len(rows), queued=len(selected))
    if not args.input:
        y = [label for _, label in test]
        summary["test"] = evaluate(y, scores, rows, selected)
        summary["baseline"] = "Uniform sampling without replacement, no cap"
    queue = [dict(**asdict(rows[i]), risk=round(float(scores[i]), 5), hint=hints[i])
             for i in selected]
    args.out.mkdir(parents=True, exist_ok=True)
    for name, data in [("metrics", summary), ("queue", queue)]:
        (args.out / f"{name}.json").write_text(json.dumps(data, indent=2), encoding="utf-8")
    (args.out / "review.html").write_text(render(queue), encoding="utf-8")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, default=Path(".cache"))
    parser.add_argument("--fetch", action="store_true", help="Fetch missing public benchmark files")
    parser.add_argument("--input", type=Path, help="Score your own unlabeled JSONL batch")
    parser.add_argument("--budget", type=int, default=90)
    parser.add_argument("--cap", type=int, help="Maximum answers per question")
    parser.add_argument("--out", type=Path, default=Path("reports"))
    run(parser.parse_args())
