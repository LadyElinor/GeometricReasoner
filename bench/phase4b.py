"""Optional evaluation adapter. Use a trusted upstream checkout and verified checkpoint."""

import argparse
import json
import sys
from hashlib import file_digest, sha256
from pathlib import Path

from .evaluate import PHASE4B, case_digest
from .fresh import logic_cases


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("upstream", type=Path)
    parser.add_argument("weights", type=Path)
    parser.add_argument("seed")
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    with args.weights.open("rb") as source:
        if file_digest(source, "sha256").hexdigest() != PHASE4B:
            parser.error("wrong checkpoint digest")
    import torch

    sys.path.insert(0, str(args.upstream.resolve() / "demo/models/pytorch"))
    import sophontic_geometric_reasoning as adapter

    torch.set_num_threads(6)
    cpu = torch.device("cpu")
    model, tok, context = adapter._load_model(args.weights, cpu)
    rows = list(logic_cases(args.seed))
    prompts = {p for row in rows for p in row["prompts"]}
    inputs = sorted(prompts, key=lambda p: (len(tok.encode_question(p)), p))
    longest = max(len(tok.encode_question(p)) + 8 for p in inputs)
    if longest > context:
        raise ValueError("prompt would be truncated")
    outputs = {}
    for n in range(0, len(inputs), 8):
        batch = inputs[n : n + 8]
        answers = adapter._predict_batch(model, tok, batch, context, cpu)
        for prompt, label in zip(batch, answers, strict=True):
            outputs[sha256(prompt.encode()).hexdigest()] = label
        if n % 32 == 0:
            print(len(outputs), "/", len(inputs), flush=True)
    record = {
        "checkpoint_sha256": PHASE4B,
        "logic_sha256": case_digest(rows),
        "outputs": outputs,
        "torch_version": str(torch.__version__),
        "device": "cpu",
        "max_tokens": longest,
        "context": context,
        "batch_size": 8,
    }
    args.output.write_text(json.dumps(record, indent=2, sort_keys=True) + "\n")


if __name__ == "__main__":
    main()
