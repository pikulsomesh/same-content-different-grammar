# Anonymous mirror plan (NeurIPS 2027 double-blind review)

NeurIPS asks that code and data submitted for review be anonymized, supplied as one zip under 100 MB with
the supplementary material, with larger data behind an anonymous URL, and de-anonymized for the camera-ready
version ([code submission policy](https://neurips.cc/public/guides/CodeSubmissionPolicy)). Check the 2027
call for papers when it is posted: dates, size limit and track names (the 2026 Datasets and Benchmarks track
was renamed Evaluations & Datasets) may change.

## What reviewers get

| Item | How | Built by |
| --- | --- | --- |
| Code | Zip in the supplementary material, plus a browsable mirror at `https://anonymous.4open.science/r/scdg` | `python scripts/release/anonymize.py --out /tmp/scdg-anon` |
| Results (metrics) | Inside the zip (`results/`; a few MB) | the same |
| Model weights | Not needed to check the claims. If wanted, a separate Hugging Face account with no link to the author (e.g. `scdg-anon`), private repos shared by link, or public | `hf_push.py --namespace scdg-anon` after building the staging tree from the anonymized checkout |
| Paper | `paper/neurips.pdf` (`make neurips`: anonymous authors, mirror URL); `paper/` itself is left out of the mirror | `cd paper && make neurips`, then `--check-pdf` |

## Steps (about a week before the deadline)

1. Freeze `main`, tag `neurips2027-submission`.
2. `python scripts/release/anonymize.py --out /tmp/scdg-anon` — copies only git-tracked files (no history,
   no commit authors); leaves out `paper/`, `.github/`, the project page, these notes, `CITATION.cff` and the
   terms file; drops `<!-- anon:remove -->` blocks; applies `release/anon_terms.txt`; swaps this repository's
   commit hashes for pseudonyms; then scans every file name and byte and refuses to zip if anything survives.
   Then `cd paper && make neurips && cd .. && python scripts/release/anonymize.py --check-pdf paper/neurips.pdf`
   (needs poppler-utils) checks the PDF's text, metadata and links.
3. Read the zip once by hand: `grep -ri` for the name, first-person phrases such as "my Mac Mini", and the
   Hugging Face namespace. Check notebooks and figures' embedded metadata if any were added.
4. Upload the zip as supplementary material. For the browsable mirror, push `/tmp/scdg-anon` to a new
   private GitHub repository created for this (no history) and register it on anonymous.4open.science
   (which also hides the owner and can expire the link after the decision).
5. In the paper, cite code as "anonymous.4open.science/r/scdg" and the arXiv preprint as a third-party work
   if it must be cited at all.

## Known risks

- **Named public repository and arXiv preprint.** NeurIPS has allowed non-anonymous preprints; reviewers are
  asked not to search for authors. The mirror renames the repository slug so the code link does not lead
  to the named repository. Do not advertise the preprint on social media during review if the 2027 policy
  restricts it (check the call for papers).
- **Hugging Face namespace in released cards.** The named `scdg-*` repositories carry the author's name; the
  anonymous mirror never links them.
- **Self-identifying text.** The pre-registration and notes mention "Somesh" and the Mac Mini; the terms file
  replaces the name, and "Mac Mini" alone is not identifying.
- **Pre-registration timestamp.** If the pre-registration is frozen on OSF or AsPredicted under the author's
  name, cite it in the anonymous version as an anonymized link (OSF offers view-only anonymized links).
