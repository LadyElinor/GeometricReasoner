# Evaluation of the first model

**The graph model solved 128 of 128 fresh pairs. The released Sophontic Phase 4b checkpoint solved 44.** Both answers had to be correct for the pair to count. The graph model gained 84 pairs and lost none, a difference of 65.625 percentage points on this set. All three predictors returned determinate labels on all 256 questions.

The [plan](https://github.com/LadyElinor/GeometricReasoner/commit/3df488917ee4fb5a79bd3dbefa3f667c4db1de4d) came before implementation. The [frozen revision](https://github.com/LadyElinor/GeometricReasoner/commit/1097cca9a09a620106576762cba1a210e64300f6) contains the model, weights, tests, generator and scorer published before the seed was opened. The reported run used that revision with no tuning on these results. The generator families were known in advance. This was a self-administered synthetic test of a specialized system.

## Primary comparison

| What changes between the prompts | Expected behavior | Pairs | Graph | Phase 4b | Text shortcut |
| --- | --- | ---: | ---: | ---: | ---: |
| Two class links switch branches | Flip | 32 | 32 | 0 | 0 |
| One membership word changes | Flip | 32 | 32 | 0 | 0 |
| Two interior positions swap in an order | Flip | 32 | 32 | 12 | 0 |
| An unrelated property changes | Hold | 32 | 32 | 32 | 32 |
| **All strict pairs** | | **128** | **128** | **44** | **32** |
| **Correct individual answers** | | **256** | **256** | **166** | **160** |

The [generator](../bench/fresh.py) draws synthetic nouns, shuffles sentences and varies chain length, queries and signs. Every condition has 32 true and 32 false answers. All 256 prompts were distinct with zero exact overlap against the known regressions or the MiniBench archive. Template overlap is deliberate. Labels came from the chosen branch or interior positions. A [separate translation to QSD](../verification/crosscheck.py) agreed on all 256 fresh answers and all 544 regression answer events. QSD served as a label check after model construction.

The graph predictor sees one prompt with the open policy. The shortcut matches the queried property and sign, preferring a two-class conclusion, or checks for an outgoing comparison. Phase 4b used the upstream PyTorch inference code on CPU in batches of eight independent prompt rows. The longest input including overhead was 124 tokens within a context of 1,024. No answer, condition, pair relation or other side is supplied as a feature.

### One concrete failure

In fresh membership pair 0, the question asks if Rowan is red. Both worlds have identical rules. Only Rowan's starting class changes.

| Starting class | Reachable classes | Property | Graph | Phase 4b |
| --- | --- | --- | --- | --- |
| bark | zarp, then nerk | red | True | True |
| zinl | gort, then derl | not red | False | True |

Phase 4b returned an unchanged answer on all 32 membership pairs and all 32 branch rewires. This is a behavioral finding. The measurements do not identify its internal algorithm. Inspect the inputs, proof steps and individual deletions with `python -m verification.replay --show membership --index 0`.

## Known cases and policy sensitivity

[The earlier probes](../bench/regression.jsonl) informed the design. Their Phase 4b answers are saved observations from the earlier CPU inspection, using seeds `20261211` and `804621` and vocabulary from the upstream release. They are excluded from the primary comparison and from training. The first five rows are the 240 targeted pairs. The last condition was a 32-pair follow-up.

| Exposed condition | Pairs | Graph | Phase 4b | Shortcut |
| --- | ---: | ---: | ---: | ---: |
| One occurrence of the property | 48 | 48 | 48 | 48 |
| Same property on competing branches | 48 | 48 | 24 | 25 |
| Branch rewiring | 48 | 48 | 0 | 0 |
| Order endpoints | 48 | 48 | 48 | 48 |
| Interior order | 48 | 48 | 22 | 0 |
| One-word change | 32 | 32 | 0 | 0 |
| **Total** | **272** | **272** | **142** | **121** |

The frozen archive requires a choice about specific rules. The graph model's default `open` policy scores **2,500/3,000**. Every D2 pair includes competing ordinary and joint property evidence, yielding 1,000 `Conflict` responses. The other 5,000 answers were correct. With the archive's priority convention enabled by `--policy minibench` the graph model scores **3,000/3,000**, confirmed by the upstream scorer. The text shortcut and the upstream [published Phase 4b result](https://github.com/SophonticAI/Geometric-Reasoner-124M/blob/df9caf53b5a0f43f6fa61e9fd96b1a74fd497b60/demo/models/manifest.json) also score 3,000. Phase 4b's full archive score comes from the release. The live comparison in this run was on the 256 fresh prompts.

## Geometry and verification

| Separate test | Correct | Required result |
| --- | ---: | --- |
| Consistent displacement | 32/32 | Direction, exact vector and squared distance |
| Inconsistent paths | 32/32 | Conflict |
| Disconnected query | 32/32 | Unknown |
| Constant velocity | 32/32 | Direction, exact vector and squared distance |

For these 128 cases the generator chooses latent coordinates first and derives constraints with random edge orientations, mixed units and redundant paths. Contradictions add a one-metre discrepancy. Disconnected graphs drop a link. Required abstentions count as correct here. No Phase 4b comparison was made for this structured input format. Geometry scoring checks the displayed quantities or status. Unit tests separately check signed witness paths.

The [structural tests](../tests/test_logic.py) cover 512 directed three-node graphs, eight fact sets and two choices for a binary rule. All 8,192 closures agree with the intersection of all closed supersets. The tests also exercise a chain of 1,600 implications, permutations, unsupported inputs, conflicting evidence, physical dimensions and checkpoint tampering.

## What the result supports

The measured gain concerns exact reasoning in the stated grammar. The model is specialized, with supplied parsing and inference structure. The learned gate and transport reproduce known operations. The experiment does not isolate a benefit of learning over a handwritten solver. Neither arbitrary language, noisy measurements, broad physical reasoning nor performance on independently designed tasks has been established. The published seed is now exposed, so future changes should treat these examples as regression cases.

## Reproduce the run

The exact seed is `4f05f29f9a69276a14a06f82c576535d`. Its SHA-256 digest over the 32 ASCII characters is `25e4051d72cba5270ce35416b7c606902aebcbfe01c2282c62461b856e80308d`. The fitted checkpoint has SHA-256 `da91ab1805a21484ed85dc62001e247e19cc5eb3a167830b13a91f84a92451b9`. The [summary](../reports/evaluation.json) includes generated-set digests, all denominators, abstentions and paired differences. See [case records](../reports/evaluation.cases.json), [Phase 4b outputs by prompt hash](../reports/phase4b.json), [policy comparison](../reports/policy.json) and [QSD and official scorer checks](../reports/crosscheck.json).

Run these commands from the repository root. Python 3.12.16 was used for the recorded run.

```sh
python -m unittest discover
python -m geometric_reasoner.train /tmp/fit.json
cmp /tmp/fit.json geometric_reasoner/checkpoint.json
python -m verification.replay
python -m verification.replay --show conflict --index 3
```

The replay recomputes the graph and shortcut predictions and scores the saved Phase 4b outputs. To include the external frozen archive and independent label checks, use these exact source revisions.

```sh
git clone https://github.com/SophonticAI/Geometric-Reasoner-124M.git ../gr
git -C ../gr checkout --detach df9caf53b5a0f43f6fa61e9fd96b1a74fd497b60
git clone https://github.com/SophonticAI/Quantitative-Symbolic-Dynamics.git ../qsdrepo
git -C ../qsdrepo checkout --detach 97bbd423779f41859f4a05fd47658cad5cb86269
seed=4f05f29f9a69276a14a06f82c576535d
archive=../gr/demo/data/curriculum/test-curriculum.jsonl
python -m verification.replay --minibench "$archive"
python -m verification.crosscheck ../gr ../qsdrepo "$seed" > /tmp/labels.json
cmp /tmp/labels.json reports/crosscheck.json
```

To rerun Phase 4b inference, use the same shell with the two variables above. The optional CPU baseline requires PyTorch, the tokenizer, the upstream runtime and a separate 652 MB checkpoint. The tokenizer may download encoding data on first use. The adapter checks the checkpoint digest before inference. The following package versions match this run on Linux.

```sh
python -m pip install numpy==2.3.5 tiktoken==0.12.0 safetensors==0.7.0
python -m pip install torch==2.12.0 --index-url https://download.pytorch.org/whl/cpu
python ../gr/demo/models/download.py sophontic
weights=../gr/demo/models/weights/sophontic-reasoner-phase4b-step1000.safetensors
python -m bench.phase4b ../gr "$weights" "$seed" /tmp/phase4b.json
python -m bench.evaluate --committed --seed "$seed" --baseline /tmp/phase4b.json \
    --minibench "$archive" --out /tmp/evaluation
cmp /tmp/evaluation.json reports/evaluation.json
cmp /tmp/evaluation.cases.json reports/evaluation.cases.json
```

Check the formal statements with Lean 4.32.2 and its standard library.

```sh
(cd formal && lean Local.lean)
```

The two reference projects are J. D. Michels's [Sophontic Geometric Reasoner, v1.0.0](https://github.com/SophonticAI/Geometric-Reasoner-124M/releases/tag/v1.0.0) and [Quantitative Symbolic Dynamics](https://github.com/SophonticAI/Quantitative-Symbolic-Dynamics/tree/97bbd423779f41859f4a05fd47658cad5cb86269). Their source, weights and frozen evaluation packets remain upstream.
