"""RQ4 (exploratory): engineered language variants and the content-spec "51st language".

Modules
-------
- ``types``: the parsed-sentence types shared with ``scdg.counterfactual`` (with a fallback until it lands).
- ``morph``: extra tree-level transforms used only by RQ4 (English regularization, French "creolization" ladder).
- ``compose``: the pre-registered rule for choosing which counterfactual features go into the engineered
  English variant, and the canonical order in which they are stacked.
- ``spec_language``: serializing content specs (synthetic arm) or parse-derived predicate-argument frames
  (Bible fallback) as plain-text training data.

Everything here is labelled *exploratory* in the paper (brief section 12).
"""
