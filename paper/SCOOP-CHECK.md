# Scoop check, Dec 21, 2026

Search for work that overlaps the paper's claims, weighted to June–December 2026. It adds to
`positioning.md` and does not repeat the papers already covered there unless something changed.
No paper section was edited; the text and BibTeX to paste are at the end.

## Bottom line

1. **No paper found does the whole study.** None combines content-parallel training in about 50
   languages, equivalence tests, and single-feature edits measured at several data sizes.
2. **H1b is less new than the draft says.** Xu et al. (TACL 2026), which we already cite, trained
   GPT-2 small on English with verb and object order swapped, on 100M words, and found a cost. Our
   related-work sentence on them leaves this out. A reviewer who knows the paper will raise it. Fix
   this before posting (text A below).
3. **One possible scoop could not be read.** Yang, Arnett & Wilcox, "Crosslingual language models",
   is now cited with an OSF address, <https://osf.io/qdw42/overview>. The page did not render for our
   tools. A person should open it in a browser.
4. **Seven more papers should be cited** (texts B–G). None removes a contribution.

## The two that matter

### Xu, Kuribayashi, Oseki, Cotterell & Warstadt (TACL 14:588–611, 2026): threat to H1b HIGH

[TACL](https://aclanthology.org/2026.tacl-1.27/) · [author PDF](https://alexwarstadt.github.io/assets/pdf/xu2025implausible.pdf)

What they did that overlaps:

- Swapped one head–dependent pair at a time in parsed English and Japanese, including `<V,O>` and
  `<Adp,NP>`. The English `<V,O>` swap moves direct and indirect objects, **obliques** and clausal
  complements before the verb. Subjects and `advmod` are not in the list of moved dependents. That is
  close to our primary variant `eng-cf-xov`, not to the S-O-V-X secondary.
- GPT-2 small and LTG-BERT, 100M training words of Wiki-40B, 12 epochs, 3 seeds. At 5.5–6 bytes per
  word (our estimate) that is roughly 550–600 MB, about our largest tier.

What they found:

- **Final perplexity:** of the five pairs in two languages, only English `<V,O>` differed from the
  baseline (paired Wilcoxon, six pairs, p = 0.03; the unswapped English was easier). If the test is
  two-sided and exact, 0.03 is the smallest p-value six pairs can give (2/64), so all six pairs
  went the same way. We saw no mention of a multiple-comparison correction.
- **Over the learning trajectory:** real English was easier for all five pairs (p < 0.05); Japanese
  showed no significant difference.
- Exact perplexities appear only in a figure, so the size of the cost cannot be quoted.

What H1b still adds: three data sizes instead of one, so a slope; an effect size with a registered
5% margin; an identity control passed through the same parser and relinearizer; a graded shuffle
control; a consistently head-final variant (they flip one pair at a time); and models of about 10M
parameters. What they have that we do not: three seeds at the large size (our 500 MB tier starts
with one), a second base language and a second architecture.

Consequences for the write-up:

- Do not call H1b the first causal test of verb-final order. Call it the first we know of that
  measures the cost **across data sizes** and against an equivalence margin.
- Their result is evidence against H1b being "supported" at the large tier. If we find a cost, we
  extend them. If we find none, the discussion must explain the difference (register, model size,
  margin versus null test).
- The pre-registration is tagged and stays as it is. This affects interpretation only.

### Yang, Arnett & Wilcox, "Crosslingual language models" (2026, OSF): threat to RQ1 UNKNOWN

- The EMNLP version of [Apples to Apples](https://aclanthology.org/2026.emnlp-main.1724.pdf) cites it
  with no venue; [arXiv v2](https://arxiv.org/html/2608.25089v2) gives the OSF address.
- It is the source of PARALLEL-10: English, Arabic, Chinese, Turkish, German, Korean, Polish, French,
  Finnish and Russian; 2,338,286 training sentences per language, about 19.5M words, from
  OpenSubtitles, the Bible, TED and others. There are 50 GPT-2 small models (10 languages × 5
  vocabulary sizes).
- If it ranks languages by difficulty or tests typology, it is the nearest scoop of RQ1. With 10
  languages it cannot support the typological tests, and *Apples to Apples* describes no grammar edits
  in it, so H1b, H2b and H4 look safe.

## Other overlapping work

| Work | Overlap | Threat | What it leaves open |
|---|---|---|---|
| [Clark et al.](https://arxiv.org/html/2306.03734), TACL 2023 (cited) | Reordered 10 natural languages, including optimized **OV and VO** grammars, at 3.3M, 6.6M and 20M words, 2 seeds. Nearly all variants had higher surprisal than the real order | Medium for H1b | Reports uniformity of information, not the OV–VO surprisal cost, and uses whole optimized grammars, not one feature |
| [Deng, Xu & Steinert-Threlkeld](https://aclanthology.org/2026.conll-main.16.pdf), CoNLL 2026 (**not cited**) | Inserted case-like markers into 184M tokens of English subtitles; 18 differential-marking systems, GPT-2 small, one seed | Medium for H4 case edits | Scores minimal pairs; reports no perplexity cost or learning speed, and no crossing with word order |
| [Jia et al.](https://arxiv.org/abs/2611.02015), arXiv Nov 2026 (**not cited**) | How the cost of impossible English changes with **model** size (GPT-2 to 14B) | Low–medium for the scale framing | One corpus (BabyLM, about 10M words); pretrained large models fine-tuned; shuffles, reversals and hops only, no attested orders |
| [Popadich & Steinert-Threlkeld](https://arxiv.org/abs/2608.05028), arXiv Aug 2026, v2 Dec 10 (**not cited**) | Edited English Wikipedia (about 100M tokens), 52M–350M models, 5 seeds; noun-phrase modifier order | Low | Noun phrase only; tests generalization from withheld data, not the cost of an order |
| [Ebing, Keller & Glavaš](https://aclanthology.org/2026.findings-acl.1909/), Findings of ACL 2026 (**not cited**) | Encoders pretrained on original versus romanized text, six languages. Negligible loss for segmental scripts, a loss for Chinese and Japanese | Medium for the Hindi romanization edit and H3 | Encoders and downstream tasks; not bits on the same content |
| [Kunz](https://arxiv.org/abs/2602.16469), arXiv Feb 2026, v3 Oct 9 (**not cited**) | 125M English models on text machine-translated from 24 languages, up to 1 GB. Source language changes what is learned | Low as a scoop; relevant to our translation caveat | One target language; not content-parallel |
| [El-Naggar et al.](https://aclanthology.org/2025.emnlp-main.1803), EMNLP 2025, plus [arXiv Apr 2026](https://arxiv.org/abs/2604.26844) and [EMNLP 2026](https://arxiv.org/html/2610.02040) (**not cited**) | Word-order preferences on artificial categorial-grammar languages; the preference depends on length generalization, curriculum and memory limits | Low | Artificial languages only |
| [Koplenig et al.](https://doi.org/10.1371/journal.pcsy.0000032), PLOS Complex Systems 2025 (**not cited**) | Models including transformers on over 2,000 languages; languages that are harder per symbol need fewer symbols | Low; supports bits per verse as the metric | No grammar intervention |

Checked and not a threat: [language-specific scaling laws](https://aclanthology.org/2026.mrl-1.23.pdf)
(seven languages, multilingual web data), [parallel data for pretraining](https://arxiv.org/html/2610.28838v1)
(bilingual), [crosslinguistic influence](https://arxiv.org/html/2601.21587) (bilingual),
[romanized and IPA pretraining](https://arxiv.org/html/2608.25904v1) (multilingual transfer),
[MorphBPE](https://pdfs.semanticscholar.org/0952/676e40d6e03222f3f6bb6d07225ba89e247a.pdf) (tokenizer),
[word-pair asymmetry](https://www.opentrain.ai/papers/measuring-word-order-flexibility-without-syntactic-annotations--arxiv-2611.37256/)
(a word-order flexibility metric that could serve as a covariate),
[Wang & Ma](https://arxiv.org/html/2602.08437v4) (reversed English).

## Claim by claim

| Claim | Status after this search |
|---|---|
| H1b: cost of verb-final order at 5, 50 and 500 MB | The single-size version exists (Xu et al.). The slope over data, the margin and the graded control were not found elsewhere |
| H2b: Turkish suffixes fused into portmanteaus | No competitor found |
| H4: single-feature edits, speed versus endpoint | Xu et al. already contrast slower learning with similar final scores. New here: registered margins, crossing order with case, and Hindi as a base |
| H3: writing-system share | Ebing et al. is the nearest causal evidence; no competitor found for the variance split on parallel text |
| RQ1, H1, H2: about 50 content-parallel languages, transformers | No competitor found, pending the OSF page |

## Our own exposure

This repository is public and already comes up in web searches for the topic, so others can see the
design, the registration and the results as they land. The commit history also dates our work.
Posting to arXiv soon is the best protection.

## Text to paste (`sections/02_related_work.tex`)

**A. Replace the Xu et al. sentence** in "Impossible and edited languages":

```latex
\citet{xu2026typologically} moved the edits closer to attested variation, and theirs is the closest
precedent for our word-order test. They swapped one head--dependent pair at a time in parsed English
and Japanese and trained GPT-2 small and a masked model on 100M words with three seeds. Their English
verb--object swap moves objects, obliques and clausal complements before the verb, much like our
verb-final variant. It was the only one of ten swaps whose final perplexity differed significantly
from the unswapped baseline ($p=0.03$), while over the whole learning trajectory all five English swaps, and
none of the Japanese ones, were harder to learn. We extend that comparison in four ways: three data
sizes, so that growth with data can be estimated; an effect size tested against a registered 5\%
margin; an identity control that passes through the same parser and relinearizer; and a graded
shuffle control that shows what the design can detect.
```

**B. Replace the Clark et al. sentence** in "Word order":

```latex
\citet{clark2023crosslinguistic} trained transformers on counterfactual reorderings of natural text
in 10 languages, including grammars optimized for object--verb and for verb--object order. Nearly all
reorderings had higher surprisal than the real order, and real orders spread information more
uniformly than their reversals; the surprisal cost of object--verb against verb--object order was not
their question.
```

**C. Case marking**, after text A:

```latex
\citet{deng2026differential} inserted overt argument markers into English subtitles under 18
differential-marking rules and trained GPT-2 small on each. Rules that mark atypical arguments, as
natural systems do, were learned better than their inverses. They score minimal pairs; we measure
what case marking costs or saves in surprisal and learning speed, alone and crossed with word order.
```

**D. Model scale and withheld orders**, after text C:

```latex
\citet{jia2026scaling} report that billion-parameter pretrained models fine-tuned on several kinds of
impossible English do about as well as on English, whereas GPT-2 does not, although unrestricted
shuffles stay costly at every size. They vary the model at a fixed corpus; we vary the corpus at a
fixed model. \citet{popadich2026language} removed noun phrases with several modifiers from English
Wikipedia and found that models still prefer the typologically common modifier order.
```

**E. Artificial languages**, after the Kuribayashi et al. sentence in "Word order":

```latex
On artificial categorial-grammar languages, typologically common orders were easier to generalize to
longer sentences \citep{elnaggar2025which}, and the apparent preference changed under curriculum
learning \citep{elnaggar2026what}.
```

**F. Script and translated training text**, at the end of "Morphology and tokenization":

```latex
\citet{ebing2026one} pretrained encoders on original and romanized text in six languages and found
negligible loss for segmental scripts but a loss for Chinese and Japanese; our Hindi romanization
edit asks the same question of a generative model scored on identical content. Translated training
text carries its own signal: \citet{kunz2026dialects} trained English models on text machine-translated
from 24 languages and found that the source language shapes both perplexity and grammatical accuracy.
```

**G. Complexity and efficiency**, after the Koplenig sentences in "Cross-lingual difficulty":

```latex
Languages that such models find harder per symbol also tend to need fewer symbols for the same
content \citep{koplenig2025human}, which is why we compare total bits per verse and not bits per
character.
```

**H. Contribution 1** in `01_introduction.tex` (owner: paper thread). After "at 5, 50 and 500\,MB," add
"extending the single-size comparison of \citet{xu2026typologically},".

**I. The author note on PARALLEL-10** at the end of the section should give the OSF address above.

## BibTeX

```bibtex
@inproceedings{deng2026differential,
  title     = {Differences in Typological Alignment in Language Models' Treatment of Differential Argument Marking},
  author    = {Deng, Iskar and Xu, Nathalia and Steinert-Threlkeld, Shane},
  booktitle = {Proceedings of the 30th Conference on Computational Natural Language Learning},
  pages     = {268--283},
  year      = {2026},
  url       = {https://aclanthology.org/2026.conll-main.16/}
}
@misc{jia2026scaling,
  title         = {Scaling Makes It Possible: How Large Models Master Impossible Languages},
  author        = {Jia, Yaning and Zhang, Chunhui and Ma, Chiyu and Ouyang, Zhongyu and Yang, Ivory and Vosoughi, Soroush},
  year          = {2026},
  eprint        = {2611.02015},
  archivePrefix = {arXiv},
  url           = {https://arxiv.org/abs/2611.02015}
}
@misc{popadich2026language,
  title         = {Language Models Generalize to Human-like Word Order Preferences},
  author        = {Popadich, Amanda and Steinert-Threlkeld, Shane},
  year          = {2026},
  eprint        = {2608.05028},
  archivePrefix = {arXiv},
  url           = {https://arxiv.org/abs/2608.05028}
}
@inproceedings{elnaggar2025which,
  title     = {Which Word Orders Facilitate Length Generalization in {LM}s? An Investigation with {GCG}-Based Artificial Languages},
  author    = {El-Naggar, Nadine and Kuribayashi, Tatsuki and Briscoe, Ted},
  booktitle = {Proceedings of the 2025 Conference on Empirical Methods in Natural Language Processing},
  pages     = {35599--35613},
  year      = {2025},
  doi       = {10.18653/v1/2025.emnlp-main.1803},
  url       = {https://aclanthology.org/2025.emnlp-main.1803/}
}
@misc{elnaggar2026what,
  title         = {What Kind of Language is Easy to Language-Model Under Curriculum Learning?},
  author        = {El-Naggar, Nadine and Kuribayashi, Tatsuki and Briscoe, Ted},
  year          = {2026},
  eprint        = {2604.26844},
  archivePrefix = {arXiv},
  url           = {https://arxiv.org/abs/2604.26844}
}
@inproceedings{ebing2026one,
  title     = {One Script Instead of Hundreds? On Pretraining Romanized Encoder Language Models},
  author    = {Ebing, Benedikt and Keller, Lennart and Glava{\v{s}}, Goran},
  booktitle = {Findings of the Association for Computational Linguistics: ACL 2026},
  pages     = {38291--38307},
  year      = {2026},
  doi       = {10.18653/v1/2026.findings-acl.1909},
  url       = {https://aclanthology.org/2026.findings-acl.1909/}
}
@misc{kunz2026dialects,
  title         = {Dialects of Translationese Shape Language Model Learning},
  author        = {Kunz, Jenny},
  year          = {2026},
  eprint        = {2602.16469},
  archivePrefix = {arXiv},
  url           = {https://arxiv.org/abs/2602.16469}
}
@article{koplenig2025human,
  title   = {Human languages trade off complexity against efficiency},
  author  = {Koplenig, Alexander and Wolfer, Sascha and R{\"u}diger, Jan-Oliver and Meyer, Peter},
  journal = {PLOS Complex Systems},
  volume  = {2},
  number  = {1},
  pages   = {e0000032},
  year    = {2025},
  doi     = {10.1371/journal.pcsy.0000032}
}
```

## How far to trust this

- About 35 web searches, then the paper or abstract page for each work above. Pages were read through
  a tool that extracts answers from the text, not line by line. Compare the numbers in texts A–G with
  the PDFs before posting, the Xu et al. ones first.
- **Koplenig et al. 2025** was checked through the institute's press release, and the
  **word-pair asymmetry** paper through a listing site; neither paper was opened.
- **Not readable:** the OSF page above; the follow-up status of the Arzt et al. code repository;
  arXiv 2612.28351 (rate limit today, already read in the citation audit); an OpenReview PDF titled
  "Mission Accomplished?" that came up in an impossible-languages search.
- **Not fully screened:** the EMNLP 2026 main and Findings lists and the BlackboxNLP list were cut off
  before the end. ICLR 2027 submissions were covered only by one web search.
- Repeat the search just before the arXiv post, starting with the OSF page.
