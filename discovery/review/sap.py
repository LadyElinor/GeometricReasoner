"""Optional SAP CASE inference over a local checkpoint. Separate from the pilot."""

import random
from pathlib import Path

from ..induce import digest
from ..similarity.geometry import normalized
from ..similarity.reader import candidates, exclusion
from .rank import explicit, fields, fingerprint

BUDGET = 16_000


def encode(rows, directory, seed, context):
    import pandas as pd
    from case import CaseTransformer, SerializationConfig
    from case.core import serialize_table
    from transformers import AutoTokenizer

    name = str(Path(directory).resolve(strict=True))
    tokenizer = AutoTokenizer.from_pretrained(name, local_files_only=True)
    # Normalize whitespace so CASE's cell cleaning cannot join adjacent words.
    frame = pd.DataFrame([{k: " ".join(v.split()) for k, v in row.items()} for row in rows])
    config = SerializationConfig(max_length=BUDGET, max_cell_tokens=BUDGET)
    # A query must fit without truncation. Reserve space for the longest query
    # before allocating context. For unlabeled context each target is EOS + LF.
    longest = max(len(serialize_table("target", tokenizer, row=r, config=config)["input_ids"])
                  for _, r in frame.iterrows())
    extra = len(tokenizer((tokenizer.eos_token or "") + "\n")["input_ids"])
    count = min(128, len(rows), (BUDGET - longest) // (longest + extra)) if context else 0
    if context and count == 0:
        raise ValueError("no context room, use shorter passages or header-only mode")
    model = CaseTransformer(model_name=name, num_context_rows=count, random_state=seed,
                            max_length=BUDGET, max_cell_tokens=BUDGET, batch_size=1)
    raw = model.fit_embed(frame, y=None)
    # The pinned serializer reverses the sampled rows when building context.
    return raw, random.Random(seed).sample(range(len(rows)), count)[::-1]


def rank_case(graph, texts, directory, seed=42, context=True):
    if graph["sources"] != {k: digest(v) for k, v in texts.items()}:
        raise ValueError("snapshot mismatch")
    before = fingerprint(graph)
    pairs = list(candidates(graph))
    events = {e["id"]: e for pair in pairs for e in pair}
    ids = sorted(events)
    receipt = {"backend": "SAP/CASE", "seed": seed, "sources": graph["sources"],
               "origins": graph["origins"], "graph_sha256": before,
               "anchors": [], "pool": len(pairs), "use_context": context}
    if not ids:
        return receipt, {}
    matrix, indices = encode([fields(events[k], texts) for k in ids], directory, seed, context)
    receipt["anchors"] = [ids[i] for i in indices]
    vectors = {k: normalized(v) for k, v in zip(ids, matrix, strict=True)}
    scores = {}
    for pair in pairs:
        i, j = sorted(e["id"] for e in pair)
        scores[i, j] = {"context": round(float(vectors[i] @ vectors[j]), 8),
                        "explicit": explicit(pair), "veto": exclusion(*pair)}
    if fingerprint(graph) != before:
        raise ValueError("graph mutated during retrieval")
    return receipt, scores
