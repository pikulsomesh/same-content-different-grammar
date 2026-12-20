from types import SimpleNamespace as NS

from scdg.counterfactual import render
from scdg.counterfactual.parse import stanza_sentence_to_sentence


def _w(i, text, upos, head, rel, feats=None, lemma=None):
    return NS(id=i, text=text, lemma=lemma or text.lower(), upos=upos, xpos=None, feats=feats,
              head=head, deprel=rel)


def test_stanza_conversion_handles_spacing_and_multiword_tokens():
    # "He didn't go." with "didn't" as one token of two words (as some Stanza models produce)
    tokens = [
        NS(words=[_w(1, "He", "PRON", 4, "nsubj", "PronType=Prs")], spaces_after=" "),
        NS(words=[_w(2, "did", "AUX", 4, "aux"), _w(3, "n't", "PART", 4, "advmod", "Polarity=Neg")],
           spaces_after=" "),
        NS(words=[_w(4, "go", "VERB", 0, "root")], spaces_after=""),
        NS(words=[_w(5, ".", "PUNCT", 4, "punct")], spaces_after=""),
    ]
    s = stanza_sentence_to_sentence(NS(tokens=tokens), {"line": "0", "sent": "0"})
    assert render(s) == "He didn't go."
    assert s.word(1).feats == {"PronType": "Prs"}
    assert s.init_cap and s.word(1).misc.get("SentInit") == "Yes"
