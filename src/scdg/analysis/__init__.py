"""Analysis pipeline for the Same Content, Different Grammar study.

Everything here reads per-checkpoint result files from
``results/<arm>/<lang>/<tokenizer>/seed<k>.jsonl`` plus a language table, and
writes tables, gate checks, regression summaries and figures. The whole build
runs from one command::

    python scripts/analyze.py --results results --languages typology/languages.csv --out build/analysis

Until real runs exist, ``python scripts/make_fake_results.py`` writes a synthetic
results tree with known effects so every step can be exercised and tested.

Modules
-------
- :mod:`scdg.analysis.schema`        record format and validation
- :mod:`scdg.analysis.load`          read results trees into tidy tables
- :mod:`scdg.analysis.metrics`       verse surprisal aggregation, learning-curve area, seed CIs, rankings
- :mod:`scdg.analysis.regression`    mixed-effects regression (controls first, then typology layers)
- :mod:`scdg.analysis.gates`         decision-gate checks G1-G3
- :mod:`scdg.analysis.counterfactual` single-feature counterfactual effects (H4)
- :mod:`scdg.analysis.figures`       headline and supporting figures
- :mod:`scdg.analysis.report`        writes the Markdown report and JSON summary
- :mod:`scdg.analysis.fake`          synthetic results generator for testing
"""

__all__ = [
    "schema",
    "load",
    "metrics",
    "regression",
    "gates",
    "counterfactual",
    "figures",
    "report",
    "fake",
    "pipeline",
]
