Hand-written Universal Dependencies (UD) style trees used by `tests/counterfactual/`. The sentences
were written for these tests (no treebank or Bible text), so they carry no third-party license.

`tur.conllu` (Turkish, for the H2b fusionalize transform) follows UD Turkish IMST feature
conventions; sentence 3 splits the past copula off the verb as UD Turkish BOUN does
(`geliyor` + `du`).

`eng_nonproj.conllu` is a non-projective English tree ("on the issue" attached to "hearing" across
"is scheduled", as UD parsers often attach extraposed modifiers) for the reorder tests.
