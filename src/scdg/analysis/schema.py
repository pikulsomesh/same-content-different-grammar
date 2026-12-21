"""Result formats the analysis reads.

Runs live at ``results/<arm>/<lang>/<tokenizer>/seed<k>`` in one of two forms.

1. **Run directory** (what ``python -m scdg.train --out results/<arm>/<lang>/<tok>/seed<k>`` writes):

   - ``meta.json``       must hold ``total_steps``; ``params`` and ``train_tokens`` are used when present.
   - ``curve.jsonl``     one record per evaluation: ``step`` and ``test_bits_total`` required;
                         ``verse_bits`` (bits per held-out verse, in ``verse_bits.tsv`` order) at every
                         checkpoint is needed for verse-level learning-speed tests (H4).
   - ``verse_bits.tsv``  final checkpoint: ``verse_id, bits, tokens, bytes`` per held-out verse.

2. **Single JSON-lines file** ``seed<k>.jsonl``, one record per checkpoint, with ``step``, ``frac``
   (fraction of training done, 0-1) and ``item_bits`` (bits per held-out item); optional
   ``item_ids``, ``item_tokens``, ``n_params``, ``flops``. Used by external tools and fake data.

Conventions (see ``prereg/PREREGISTRATION.md``)

- Arms: ``bible``; counterfactual runs are recognized by their language name,
  ``<base>-cf-<variant>`` (the data directories ``scdg.counterfactual.build`` writes, e.g.
  ``eng-cf-sov``) or ``<base>__<variant>``, in ``bible`` or ``bible-cf``; each base needs its
  ``<base>-cf-identity`` parse-and-relinearize control. ``bible-xt``: extra translations for G3
  (``lang = <base>__<translation id>``). Scale arms: ``un-5mb`` / ``un-50mb`` / ``un-500mb`` (G2 gate)
  and ``os-5mb`` / ``os-smax`` (OpenSubtitles multi-way set, reported beside G2).
- Tokenizers: ``bpe`` (tokenizer A, primary) and ``byte`` (tokenizer B).
- Bits, never nats; total bits per verse, never per token. Checkpoint 0 (untrained model) may
  be present; it is used for the failed-run rule but not for learning-curve area, which uses the
  20 checkpoints at 5%, 10%, ..., 100% of training.
"""

from __future__ import annotations

import math
import re
from dataclasses import dataclass
from pathlib import Path

SEED_RE = re.compile(r"^seed(\d+)(\.jsonl)?$")
CF_SEP = "__"
_VARIANT_RE = re.compile(r"^(?P<base>[^_]+?)(?:-cf-|__)(?P<variant>.+)$")


def split_lang(lang: str) -> tuple[str, str | None]:
    """``eng-cf-sov`` or ``eng__sov`` -> (``eng``, ``sov``); a natural language -> (``eng``, None)."""
    m = _VARIANT_RE.match(lang)
    return (m["base"], m["variant"]) if m else (lang, None)


class SchemaError(ValueError):
    """A result file does not follow the expected format."""


@dataclass(frozen=True)
class RunKey:
    arm: str
    lang: str
    tokenizer: str
    seed: int

    @classmethod
    def from_path(cls, path: Path, root: Path) -> "RunKey":
        rel = path.relative_to(root)
        if len(rel.parts) != 4:
            raise SchemaError(f"{path}: expected <arm>/<lang>/<tokenizer>/seed<k> under {root}")
        arm, lang, tok, name = rel.parts
        m = SEED_RE.match(name)
        if not m:
            raise SchemaError(f"{path}: run must be named seed<k> or seed<k>.jsonl")
        return cls(arm, lang, tok, int(m.group(1)))



def check_bits(bits, where: str, allow_nonfinite: bool = False) -> None:
    """Per-item bits: a non-empty list of non-negative numbers. With ``allow_nonfinite``, NaN and inf are
    accepted: the loader marks such a run as failed (prereg section 8) instead of refusing the whole tree."""
    if not isinstance(bits, list) or not bits:
        raise SchemaError(f"{where}: per-item bits must be a non-empty list")
    for b in bits:
        if b is None and allow_nonfinite:
            continue
        if not isinstance(b, (int, float)) or b < 0 or (not math.isfinite(b) and not allow_nonfinite):
            raise SchemaError(f"{where}: per-item bits must be finite and non-negative")


def validate_jsonl_record(rec: dict, key: RunKey, where: str) -> None:
    for f in ("step", "frac", "item_bits"):
        if f not in rec:
            raise SchemaError(f"{where}: missing required field {f!r}")
    for f, want in (("arm", key.arm), ("lang", key.lang), ("tokenizer", key.tokenizer), ("seed", key.seed)):
        if f in rec and rec[f] != want:
            raise SchemaError(f"{where}: field {f}={rec[f]!r} does not match path ({want!r})")
    frac = rec["frac"]
    if not (isinstance(frac, (int, float)) and -1e-9 <= frac <= 1.0 + 1e-9):
        raise SchemaError(f"{where}: frac must be in [0, 1], got {frac!r}")
    check_bits(rec["item_bits"], where, allow_nonfinite=True)
    for f in ("item_ids", "item_tokens"):
        if f in rec and len(rec[f]) != len(rec["item_bits"]):
            raise SchemaError(f"{where}: {f} has {len(rec[f])} entries, item_bits has {len(rec['item_bits'])}")
