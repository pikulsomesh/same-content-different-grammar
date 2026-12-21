"""Phase 2 (conditional) synthetic, content-identical corpus tooling.

Modules
-------
spec       content-spec JSON Schema validation plus cross-reference checks
concepts   Concepticon concept pool (language-neutral concept IDs + definitions)
seeds      deterministic seed sampler (topic x genre x event template x concepts)
dedup      near-duplicate removal for specs (MinHash over concept/role features)
prompts    versioned prompt templates (spec filling, realization, round-trip, judging)
providers  OpenAI-compatible chat clients (NVIDIA build, Bedrock mantle) + a mock
ratelimit  token-bucket limiter for requests and tokens per minute
runner     resumable, rate-limited, budget-capped job runner (JSONL in, JSONL out)
roundtrip  compare a spec extracted back from text with the original
checks     script, language-ID (GlotLID), length and leakage checks
bakeoff    the December generator bake-off: build jobs, run, aggregate
phase2     the corpus itself if the gate calls for it: language plan, generation, assembly, cost estimate
languages  the 50-language table with ISO 15924 scripts and GlotLID labels

Nothing here calls a paid or rate-limited API unless ``--live`` is passed and the
provider's API key is set in the environment.
"""

__all__ = [
    "bakeoff",
    "checks",
    "concepts",
    "dedup",
    "languages",
    "phase2",
    "prompts",
    "providers",
    "ratelimit",
    "roundtrip",
    "runner",
    "seeds",
    "spec",
]
