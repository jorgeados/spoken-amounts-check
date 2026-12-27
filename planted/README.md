# 150 planted transcript pairs

`invented_pairs.jsonl` holds 150 invented texts with known labels. No person said them, and no speech system wrote them. The scorer must label at least 148 of them right, and it must not call a single silent error "kept".

Each line has these keys:

| Key | Meaning |
|---|---|
| `said` | What the invented speaker says. The true quantity stands in square brackets |
| `true` | The written form of the true quantity |
| `transcript` | What an invented speech system wrote |
| `label` | `kept` (75 pairs), `silent` (47) or `visible` (28) |
| `factor` | For a silent error: the written size divided by the true size |
| `reason` | For a visible error: why a simple program notices it |
| `every_digit` | Another label for this pair under the size rule `every_digit` |
| `trap` | What makes the pair hard |

## What changed after they were written

All 150 pairs were written on 25 Dec 2026 from the rules in `SCORING.md`, before any code of the reader. On its earliest run the scorer labelled 149 of 150 right and hid no silent error. The miss was the factor of `s45`, and it led to one more sentence in rule C1. Later changes:

- `k72` got a second label, when the size rule `every_digit` was added.
- `s04`, `s05` and `s07` now write the wrong number in words ("sixteen volts") and not in digits. A broken copy of the reader that takes "sixteen" for 60 had passed all pairs. Now the pairs reject it.
