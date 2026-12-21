"""Goldfish monolingual models as naturalness scorers.

Goldfish (Chang, Arnett, Tu & Bergen, LREC 2026) are GPT-2-style models trained per language on
natural web text, published on Hugging Face as ``goldfish-models/<iso639-3>_<script>_<size>`` with
sizes ``5mb``, ``10mb``, ``100mb``, ``1000mb`` (byte-premium-scaled training data) and, for some
languages, ``full``. Context is 512 tokens; models are trained with ``[CLS]`` (= BOS) prepended and
``[SEP]`` (= EOS) between sequences.

Which checkpoint each study language uses is fixed in ``configs/goldfish_models.csv`` (written by
``scripts/resolve_goldfish.py``), so every run scores a language with the same model. The rule is:
the largest of 1000mb > 100mb > 10mb > 5mb that exists for the first matching code candidate. The
``full`` models are skipped because their data size differs across languages.
"""

from __future__ import annotations

import csv
from dataclasses import dataclass
from pathlib import Path

ORG = "goldfish-models"
SIZES = ("1000mb", "100mb", "10mb", "5mb")
REPO_ROOT = Path(__file__).resolve().parents[3]
MODEL_TABLE = REPO_ROOT / "configs" / "goldfish_models.csv"
LANG_TABLE = REPO_ROOT / "typology" / "config" / "languages.csv"

# Study code -> Goldfish code candidates, tried in order before the byte-premium code. Goldfish
# names some languages by macrolanguage or by a different individual code than our sample does.
EXTRA_CANDIDATES: dict[str, list[str]] = {
    "cmn": ["zho_hans", "cmn_hans", "cmn_hani"],
    "arb": ["arb_arab", "ara_arab"],
    "pes": ["pes_arab", "fas_arab"],
    "swh": ["swh_latn", "swa_latn"],
    "plt": ["plt_latn", "mlg_latn"],
    "gug": ["gug_latn", "grn_latn"],
    "quy": ["quy_latn", "que_latn"],
    "azj": ["azj_latn", "aze_latn"],
    "ory": ["ory_orya", "ori_orya"],
    "ipk": ["ipk_latn", "esk_latn"],
    # No "syr_syrc" fallback: that model is Classical Syriac, a different language from Assyrian
    # Neo-Aramaic, so its score would measure language distance, not naturalness.
    "aii": ["aii_syrc"],
    "luo": ["luo_latn"],
    "uig": ["uig_arab"],
    "jpn": ["jpn_jpan"],
    "kor": ["kor_hang"],
}


def study_languages(path: Path = LANG_TABLE) -> list[dict]:
    with open(path, encoding="utf-8") as f:
        return list(csv.DictReader(f))


def code_candidates(row: dict) -> list[str]:
    """Goldfish ``<code>_<script>`` candidates for a row of ``typology/config/languages.csv``."""
    lang = row["lang"]
    cands = list(EXTRA_CANDIDATES.get(lang, []))
    bp = (row.get("byte_premium_code") or "").lower()
    if bp:
        cands.append(bp)
    script = (row.get("iso15924") or "").lower()
    if script:
        cands.append(f"{row['iso639_3']}_{script}")
    seen, out = set(), []
    for c in cands:
        if c and c not in seen:
            seen.add(c)
            out.append(c)
    return out


def pick_model(candidates: list[str], available: set[str]) -> str | None:
    """First candidate code with a model, at the largest fixed size."""
    for code in candidates:
        for size in SIZES:
            name = f"{code}_{size}"
            if name in available:
                return f"{ORG}/{name}"
    return None


def load_model_table(path: Path = MODEL_TABLE) -> dict[str, dict]:
    if not Path(path).exists():
        raise FileNotFoundError(f"{path} missing: run scripts/resolve_goldfish.py first")
    with open(path, encoding="utf-8") as f:
        return {r["lang"]: r for r in csv.DictReader(f)}


def _load_tokenizer(model_id: str, revision: str | None):
    """The repo's ``tokenizer.json`` via the ``tokenizers`` library.

    Goldfish tokenizers are declared as ``AlbertTokenizer``; recent ``transformers`` releases fail to
    rebuild their post-processor, and we never want special tokens added implicitly anyway.
    """
    from huggingface_hub import hf_hub_download
    from tokenizers import Tokenizer

    return Tokenizer.from_file(hf_hub_download(model_id, "tokenizer.json", revision=revision))


def _first_id(token_to_id, *tokens: str) -> int | None:
    for t in tokens:
        i = token_to_id(t)
        if i is not None:
            return i
    return None


@dataclass
class GoldfishScorer:
    """Wraps a Hugging Face causal LM in the interface :func:`scoring.score_texts` expects."""

    model_id: str
    revision: str | None = None
    device: str = "cpu"
    max_len: int = 512

    def __post_init__(self):
        import torch
        from transformers import AutoModelForCausalLM

        self.tokenizer = _load_tokenizer(self.model_id, self.revision)
        self.model = AutoModelForCausalLM.from_pretrained(self.model_id, revision=self.revision)
        self.model.to(self.device).eval()
        torch.set_grad_enabled(False)
        tid = self.tokenizer.token_to_id
        self.bos_id = _first_id(tid, "[CLS]", "<s>", "<|endoftext|>")
        self.eos_id = _first_id(tid, "[SEP]", "</s>", "<|endoftext|>")
        self.pad_id = _first_id(tid, "[PAD]", "<pad>") or 0
        if self.bos_id is None:
            raise ValueError(f"{self.model_id}: tokenizer has no [CLS]/BOS token")
        n_pos = getattr(self.model.config, "n_positions", None) or getattr(
            self.model.config, "max_position_embeddings", self.max_len
        )
        self.max_len = min(self.max_len, int(n_pos))

    def encode(self, text: str) -> list[int]:
        return self.tokenizer.encode(text, add_special_tokens=False).ids

    def logits(self, input_ids, attention_mask):
        return self.model(input_ids=input_ids, attention_mask=attention_mask).logits

    @classmethod
    def for_language(cls, lang: str, table: Path = MODEL_TABLE, **kw) -> "GoldfishScorer":
        row = load_model_table(table).get(lang)
        if not row or not row.get("model_id"):
            raise KeyError(f"no Goldfish model resolved for {lang!r}")
        return cls(row["model_id"], revision=row.get("revision") or None, **kw)
