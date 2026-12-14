"""Recompute the exposed historical retrieval pilot and source withdrawal controls."""

import argparse
import gc
import json
import random
from collections import Counter
from pathlib import Path

from ..induce import digest, parse_text
from ..similarity.benchmark import packets
from ..similarity.geometry import vectors
from ..similarity.reader import candidates, role_key, witness
from .rank import ARMS, fingerprint, rank, snapshot, top

HERE = Path(__file__).parent
REPORT = HERE.parents[1] / "reports" / "review.json"
REMOVE = {"challenger": ["d1", "d2", "d3"], "pentagon": ["d6"], "nixon": ["d3"]}
WORKSHEET = "2cb5344df2fe441be10df382607f8fe6a551f5ae4b8d63ed0d28ef83074eb106"


def frozen():
    hashes = {}
    for line in (HERE / "freeze.sha256").read_text().splitlines():
        expected, name = line.split()
        if digest((HERE / name).read_text()) != expected:
            raise ValueError(f"frozen input changed: {name}")
        hashes[name] = expected
    return hashes


def sample(case, graph, texts, order):
    """Regenerate the opaque worksheet in the packet's original traversal order."""
    def excerpt(e):
        x, y = e["span"]
        s, t = e["verb"]
        v = texts[e["source"]]
        return v[x:s] + "[[" + v[s:t] + "]]" + v[t:y]

    events = sorted(graph["events"], key=lambda e: order.index(e["source"]))
    clear, opaque = [], []
    # The worksheet formed two separate buckets before enumerating pairs.
    # A mixed bucket can move the first occurrence and change shuffle order.
    for flag, group in ((False, clear), (True, opaque)):
        subset = [e for e in events if e["proposition"]["opaque"] == flag
                  and all(len(x) == 1 for x in role_key(e))]
        for pair in candidates({"events": subset}):
            key = [case, *(e["id"] for e in pair)]
            group.append((key, [excerpt(e) for e in pair]))
    return clear, sorted(opaque, key=lambda item: digest("|".join(item[0])))[:10]


def worksheet(clear, opaque):
    items = clear + opaque
    random.Random(719).shuffle(items)
    keys = {f"p{i:02}": k for i, (k, _) in enumerate(items)}
    shown = {f"p{i:02}": s for i, (_, s) in enumerate(items)}
    if (keys != json.loads((HERE / "pairs.json").read_text())
            or digest(json.dumps(shown, ensure_ascii=False, indent=2) + "\n") != WORKSHEET):
        raise ValueError("blinded worksheet differs from source spans")
    return keys


def overlap(first, second):
    return {method: len(set(top(first, method)) & set(top(second, method))) for method in ARMS}


def evidence(graph):
    return {"signed": dict(Counter(f["status"] for f in graph["findings"].values())),
            "modal": dict(Counter(f["status"] for f in graph["paths"].values())),
            "conflicts": [v["paths"] for v in graph["findings"].values()
                          if v["status"] == "Conflict"]}


def exercise(case, names, records, lookup):
    graph, texts = snapshot(records)
    receipt, scores = rank(graph, texts, lookup)
    order = [r["id"] for r in records]
    chosen = sample(case, graph, texts, order)
    report = {"source_files": dict(zip(order, names, strict=True)), "full": receipt,
              "evidence": evidence(graph), "seed_overlap": {}, "withdraw": REMOVE[case]}
    for seed in (7, 99):
        _, other = rank(graph, texts, lookup, seed)
        report["seed_overlap"][str(seed)] = overlap(scores, other)
    reduced, kept = snapshot(records, withdraw=REMOVE[case])
    control = [r for r in records if r["id"] not in REMOVE[case]]
    after, remaining = rank(reduced, kept, lookup)
    if (after, remaining) != rank(*snapshot(control), lookup):
        raise ValueError("source withdrawal differs from retained-only reconstruction")
    common = scores.keys() & remaining.keys()
    report.update(reduced=after, reduced_evidence=evidence(reduced),
                  common=len(common), changed_context=sum(
                      scores[k]["context"] != remaining[k]["context"] for k in common),
                  retained_overlap=overlap({k: scores[k] for k in common},
                                           {k: remaining[k] for k in common}),
                  withdrawal_verified=True)
    if (receipt, scores) != rank(*snapshot(records[::-1]), lookup):
        raise ValueError("reversed restoration did not match original")
    report["reversed_restoration_verified"] = True
    events = {e["id"]: e for e in graph["events"]}
    report["top"] = {m: top(scores, m) for m in ARMS}
    used = {i for pairs in report["top"].values() for pair in pairs for i in pair}
    used.update(i for group in chosen for (_, a, b), _ in group for i in (a, b))
    report["witnesses"] = {k: witness(graph, events[k]) for k in sorted(used)}
    report["scores_sha256"] = fingerprint([[k, scores[k]] for k in sorted(scores)])
    return report, scores, chosen


def tally(ids, decisions):
    counts = Counter(decisions[k][0] for k in ids)
    return {"spent": len(ids), "useful": sum(counts[k] for k in "ECR"),
            "categories": {k: counts[k] for k in "ECRNU"}}


def evaluate(cases, pools, keys, reviews):
    for decisions in reviews.values():
        if set(decisions) != set(keys) or any(
                label not in set("ECRNU") or not reason for label, reason in decisions.values()):
            raise ValueError("incomplete review")
    disagreements = [k for k in keys if len({d[k][0] for d in reviews.values()}) > 1]
    for case, report in cases.items():
        subset = {tuple(sorted([a, b])): k for k, (c, a, b) in keys.items() if c == case}
        pool = {pair: pools[case][pair] for pair in subset if pair in pools[case]}
        report["labeled"] = {k: pool.get(pair) for pair, k in subset.items()}
        report["inspected"] = {m: [subset[p] for p in top(pool, m)] for m in ARMS}
    results = {}
    for judge, decisions in reviews.items():
        results[judge] = {"all": tally(keys, decisions)}
        for method in ARMS:
            inspected = {c: r["inspected"][method] for c, r in cases.items()}
            results[judge][method] = {
                "cases": {c: tally(ids, decisions) for c, ids in inspected.items()},
                "total": tally([k for ids in inspected.values() for k in ids], decisions)}
    def improves(arm, base):
        return (arm["total"]["useful"] > base["total"]["useful"] and
                all(v["spent"] == base["cases"][c]["spent"] and
                    v["useful"] >= base["cases"][c]["useful"] for c, v in arm["cases"].items()))
    return {"disagreements": disagreements, "exact_agreement": len(keys) - len(disagreements),
            "reviews": results, "further_evaluation": [
                m for m in ARMS[1:] if all(improves(r[m], r["predicate"]) for r in results.values())]}


def run(nasa, papers, nixon):
    hashes = frozen()
    cases, pools, clear, opaque = {}, {}, [], []
    previous = json.loads(REPORT.with_name("similarity.json").read_text())["cases"]
    for case, names, records in packets(nasa, papers, nixon):
        if {r["id"]: digest(r["text"]) for r in records} != previous[case]["sources"]:
            raise ValueError("normalized packet changed")
        cases[case], pools[case], (a, b) = exercise(case, names, records, vectors("lg"))
        clear.extend(a)
        opaque.extend(b)
        parse_text.cache_clear()
        gc.collect()
    keys = worksheet(clear, opaque)
    reviews = {k: json.loads((HERE / k).read_text()) for k in hashes if k.startswith("judge")}
    result = evaluate(cases, pools, keys, reviews)
    return {"frozen": hashes, "worksheet": WORKSHEET, "cases": cases, **result}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for param in ("nasa", "papers", "nixon"):
        parser.add_argument(param, type=Path)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    serialized = json.dumps(run(args.nasa, args.papers, args.nixon), indent=2)
    if args.check:
        if json.loads(serialized) != json.loads(REPORT.read_text()):
            raise ValueError("historical review report differs")
        print("Verified blinded worksheet, rankings, judgments, withdrawals and restoration.")
    else:
        print(serialized)
