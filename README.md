# GeometricReasoner

A small graph model for controlled English deductions and 2D motion. It follows the links from the subject to a claim, checks every deduction and reports which premises matter. The default answers are **True**, **False**, **Unknown** and **Conflict**.

## Run it

Use Python 3.11 or newer from this checkout. The reasoner and its tests need only the standard library.

```sh
python -m geometric_reasoner ask --investigate \
  "Every fern is green. Every rose is not green. Fay is a rose. True or false: Fay is green."
python -m geometric_reasoner locate examples/motion.json
python -m unittest discover
```

The first answer is **False**. Removing either the rose rule or Fay's membership changes the result to **Unknown**. Removing the fern rule changes nothing. Changing just the word *rose* in Fay's membership to *fern* makes the answer **True**.

The motion example travels 100 metres east in two minutes at 3 km/h, then 4 metres north. A second route checks the displacement. The result is **NE** with a squared distance of 10,016 m².

```python
from geometric_reasoner import solve, locate

result = solve("Ira is a pilot. Every pilot is calm. True or false: Ira is calm.",
               investigate=True)
print(result["answer"], result["steps"], result["changes_on_removal"])

result = locate({"from": "pier", "to": "boat", "edges": [
    {"from": "boat", "to": "pier", "delta": ["-1/3", 2], "unit": "m"}
]})
print(result["answer"], result["delta_m"])  # SE ['1/3', '-2']
```

For an installed command, run `python -m pip install .` and then `geometric-reasoner ask "True or false: Ira is calm."`. That request has no evidence and returns **Unknown**. Each request starts with an empty graph.

## What is learned

The [trainer](geometric_reasoner/train.py) fits 11 integer coefficients using six binary input patterns and 81 synthetic coordinate examples. A recurrent threshold unit activates a rule when all its premises have arrived. A linear map updates a position from a displacement. The [checkpoint](geometric_reasoner/checkpoint.json) must pass all allowed gate counts and the four coordinate basis tests when loaded.

The grammar, graph construction, evidence checks, policy choices and unit conversions are handwritten. The training targets encode known logical and arithmetic operations. Equivalent explicit operations give the same predictions, so accuracy here measures the entire system. This project trains its own small model from scratch. It does not fine-tune the Sophontic language model.

```sh
python -m geometric_reasoner.train /tmp/fit.json
python -m geometric_reasoner --checkpoint /tmp/fit.json locate examples/motion.json
```

## Evaluation

The [evaluation plan](docs/protocol.md) distinguishes known regressions, the original MiniBench archive and new generated cases. Use `python -m bench.evaluate --seed development` for a local development run. The scoring code and examples are separate from the installable package.
