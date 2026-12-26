# ClaimQueue

**Which answers should a reviewer read first?** ClaimQueue ranks answers to passage-based questions by the risk of an unsupported claim. A reviewer can choose between catching more errors and covering more distinct questions in a fixed number of reviews.

The local review page pairs the least-supported sentence with its closest passage, shows unmatched terms and lets reviewers export decisions as JSON. No LLM API, GPU or hosted dashboard is required.

## Reproduce the evaluation

Use Python 3.11–3.13 and a virtual environment. The first run downloads two public [RAGTruth](https://github.com/ParticleMedia/RAGTruth) files into `.cache/`, pinned by commit and checked against SHA-256 digests. Later runs work offline. Tested with Python 3.13, scikit-learn 1.10.0 and NumPy 2.5.5.

```sh
python -m venv .venv
# Activate with .venv\Scripts\Activate.ps1 on Windows or source .venv/bin/activate on Unix
python -m pip install -r requirements.txt
python -m unittest -v
python rank.py --fetch --budget 90
python rank.py --budget 90 --cap 1 --out reports/coverage
```

Open `reports/review.html` in a browser. Select **Supported**, **Unsupported** or **Unsure**. Export decisions before closing or refreshing. Each record contains an answer ID and a decision. The page deliberately hides ground truth. `queue.json` contains the ranked evidence and `metrics.json` contains the run summary. Choose a new output directory to keep a previous run.

## Results on held-out questions

The official QA split has 5,034 training answers and 900 test answers from six models. A positive answer has at least one annotated hallucination span. The evaluation retains all QA responses, including refusals and truncations. That target only measures annotation presence. It does not capture every possible defect in an answer.

| Policy | Review slots | Distinct questions | Annotated answers found | Precision |
|---|---:|---:|---:|---:|
| Uniform random, expectation | 90 | — | 16 | 17.8% |
| Highest risk first | 90 | 59 | 53 | 58.9% |
| At most one answer per question | 90 | 90 | 48 | 53.3% |

There were 160 positives. The random expectation is `90 × 160 / 900`. The uncapped queue found 33.1% of the positives with 10% of the review budget. The cap reached 31 more questions at a cost of five fewer positive answers. Average precision over all 900 scores was 0.549. See [the run summary](benchmark.json).

## Score a new batch

```sh
python rank.py --input example.jsonl --budget 2 --out reports/demo
```

Each JSON line needs a unique `id`, a `source` shared by answers to the same question, the `question`, a list of nonempty `passages` and an `answer`. Keep question and passages identical within each source. Multiple answers from different prompts or models are useful for estimating agreement. Singletons receive a missing-peer indicator. Training runs locally each time. Only the benchmark mode computes outcome metrics.

## How it works

1. [dataset.py](dataset.py) verifies the corpus. [rank.py](rank.py) joins QA contexts by source ID and checks that train and test sources are disjoint.
2. [evidence.py](evidence.py) computes 21 features including passage coverage, unsupported numbers, bigram support and pairwise agreement. Peers are scoped to the current source and split. The model never sees annotation text, model names, quality labels or source IDs as predictors.
3. A histogram gradient boosting classifier ranks answers. A greedy budget policy skips sources at the optional cap. The queue can be shorter than the requested budget when the cap is restrictive.
4. [report.py](report.py) embeds the selected evidence in a standalone HTML file. Keep generated reports private if your inputs are private.

## Limits and research context

A lexical match cannot prove entailment. Negation, paraphrases, wrong units and common errors across models can defeat these signals. The highlighted sentence explains a low-overlap heuristic, not the classifier's full decision. Validate on your own domain before setting a review budget. The results above apply to RAGTruth QA with peer answers available.

[UQLM](https://github.com/cvs-health/uqlm) motivated agreement-based uncertainty features. [OpenFactVerification](https://github.com/Libr-AI/OpenFactVerification) motivated sentence-level evidence checks. ClaimQueue combines these ideas with a review budget and a per-question limit. Both references were consulted for design only. The [RAGTruth authors](https://arxiv.org/abs/2401.00396) provide the annotations and source data, downloaded separately.
