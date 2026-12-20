"""Per-language tokenizers.

Two conditions, both with one special token, ``<|endoftext|>`` (EOS), used as the verse separator:

* **BPE** (byte-pair encoding), trained from scratch on each language's training split only.
  It works on UTF-8 bytes (byte-level BPE), so it never produces an unknown token. Never GPT-2's
  English tokenizer. Pre-tokenization is language-neutral: GPT-2's regex splits on ``\\p{L}``
  and would cut Indic and other abugida words at their combining vowel signs (Unicode category M),
  and it hard-codes English contractions. We split into runs of letters *with marks*, runs of
  digits, runs of other symbols, and whitespace, each optionally preceded by one space.
* **Byte**: raw UTF-8 bytes, ids 0-255, EOS = 256.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Iterable

from tokenizers import Regex, Tokenizer, decoders, models, pre_tokenizers, trainers

EOS = "<|endoftext|>"

# Letters together with combining marks, digits, other non-space symbols, then whitespace.
PRETOKENIZE_PATTERN = r" ?[\p{L}\p{M}]+| ?\p{N}+| ?[^\s\p{L}\p{M}\p{N}]+|\s+(?!\S)|\s+"


class ByteTokenizer:
    kind = "byte"

    def __init__(self):
        self.eos_id = 256
        self.vocab_size = 257

    def encode(self, text: str) -> list[int]:
        return list(text.encode("utf-8"))

    def decode(self, ids: Iterable[int]) -> str:
        return bytes(i for i in ids if i < 256).decode("utf-8", errors="replace")

    def save(self, path: str | Path) -> None:
        Path(path).write_text(json.dumps({"kind": "byte"}))


class BPETokenizer:
    kind = "bpe"

    def __init__(self, tok: Tokenizer):
        self.tok = tok
        self.eos_id = tok.token_to_id(EOS)
        self.vocab_size = tok.get_vocab_size()

    @classmethod
    def train(cls, texts: Iterable[str], vocab_size: int = 4096) -> "BPETokenizer":
        tok = Tokenizer(models.BPE())
        tok.pre_tokenizer = pre_tokenizers.Sequence(
            [
                pre_tokenizers.Split(Regex(PRETOKENIZE_PATTERN), behavior="isolated"),
                pre_tokenizers.ByteLevel(add_prefix_space=False, use_regex=False),
            ]
        )
        tok.decoder = decoders.ByteLevel()
        trainer = trainers.BpeTrainer(
            vocab_size=vocab_size,
            special_tokens=[EOS],
            initial_alphabet=pre_tokenizers.ByteLevel.alphabet(),
            show_progress=False,
        )
        tok.train_from_iterator(texts, trainer=trainer)
        return cls(tok)

    def encode(self, text: str) -> list[int]:
        return self.tok.encode(text, add_special_tokens=False).ids

    def encode_batch(self, texts: list[str]) -> list[list[int]]:
        return [e.ids for e in self.tok.encode_batch(texts, add_special_tokens=False)]

    def decode(self, ids: Iterable[int]) -> str:
        return self.tok.decode([i for i in ids if i != self.eos_id])

    def save(self, path: str | Path) -> None:
        self.tok.save(str(path))


def build_tokenizer(kind: str, train_texts: list[str] | None = None, vocab_size: int = 4096):
    if kind == "byte":
        return ByteTokenizer()
    if kind == "bpe":
        if train_texts is None:
            raise ValueError("BPE needs training text")
        return BPETokenizer.train(train_texts, vocab_size=vocab_size)
    raise ValueError(f"unknown tokenizer kind {kind!r}")


def load_tokenizer(path: str | Path):
    text = Path(path).read_text()
    if json.loads(text).get("kind") == "byte":
        return ByteTokenizer()
    return BPETokenizer(Tokenizer.from_str(text))
