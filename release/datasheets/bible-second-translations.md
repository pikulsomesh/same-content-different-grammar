# Datasheet: Bible second translations (gate G3)

Builder: `python data/bible/prepare_bible.py all` (built by default) · List: `data/bible/extra_translations.csv` · Arm: `bible-xt`

## Motivation

Gate G3 of the pre-registration asks how much a language's result depends on *which* translation was chosen.
Eight sample languages are trained a second time on an independent translation of the same New Testament
units; the spread between the two translations of one language is compared with the spread between languages.

## Composition

Same units and splits as the Bible arm (6,853 units: 5,909 train, 259 dev, 685 test); the main intersection
is unchanged by these texts. Codes are `<lang>__<translation id>`.

| Code | Translation | Year | License | Holder | Train MB | Main translation (license) |
| --- | --- | --- | --- | --- | --- | --- |
| `eng__engwebp` | World English Bible | 2000 | Public domain | Public Domain | 0.79 | Free Bible Version, `engfbv` (CC BY-SA 4.0) |
| `spa__spaRV1909` | Santa Biblia — Reina Valera 1909 | 1909 | Public domain | Public Domain | 0.78 | Palabra de Dios para ti, `spapddpt` (CC BY 4.0) |
| `hin__hin2017` | Indian Revised Version (IRV) Hindi | 2019 | CC BY-SA 4.0 | Bridge Connectivity Solutions | 1.89 | Biblica Hindi Contemporary Version, `hincv` (CC BY-SA 4.0) |
| `tam__tam2017` | Indian Revised Version (IRV) Tamil | 2019 | CC BY-SA 4.0 | Bridge Connectivity Solutions | 2.58 | Biblica Tamil Contemporary Version, `tamtcv` (CC BY-SA 4.0) |
| `vie__vie1934` | Kinh Thánh (Bản Truyền Thống) | 1934 | Public domain | Public Domain | 1.02 | Biblica Vietnamese Contemporary Bible, `vieovcb` (CC BY-SA 4.0) |
| `swh__swhulb` | Biblia Takatifu (Unlocked Literal Bible) | 2019 | CC BY-SA 4.0 | Door43 World Missions Community | 0.80 | Biblica Toleo Wazi Neno, `swhonen` (CC BY-SA 4.0) |
| `cmn__cmnfeb` | Free Easy-to-read Bible (免费的易读圣经) | 2022 | CC BY-SA 4.0 | Free Bible Ministry, Inc. | 0.71 | Chinese Union Version (simplified; new punctuation), `cmn-cu89s` (Public domain) |
| `ind__indags` | Alkitab Gratis untuk Semua | 2023 | CC BY-SA 4.0 | — | 1.02 | Terjemahan Sederhana Indonesia, `ind` (CC BY-SA 4.0) |

Translation style of both translations is recorded (`style`, `main_style` columns), because a literal and a
meaning-based translation of one language differ in length and vocabulary. Sensitive content is as for the Bible arm.

## Collection process

Pick rule (fixed before any G3 result): open license, not merely a script variant of the main pick, and text
for all 6,853 units. Reserves if a pick fails: `deu1912`, `hat`, `myajvb`, `benirv`, `porbrbsl`, `hauulb`.
Rejected because they miss units or are not in the pinned snapshot: `arb-vd`, `pesOPV`, `francl`, `mal2015`,
`quctt`. Source: BibleNLP eBible at commit `2bde52b`.

## Preprocessing

Identical to the Bible arm (NFC, invisible marks removed, whitespace collapsed), aligned to the same units.

## Uses

Intended for gate G3 and for reporting translation sensitivity. Not a second sample of languages: the eight are
chosen by availability, not typology, so they are not used for cross-language rankings.

## Distribution

Text not redistributed. All eight are public domain or CC BY-SA, so weights are released (CC BY 4.0 for public
domain, CC BY-SA 4.0 for CC BY-SA, with the holder credited). Metrics: CC BY 4.0. Runs: BPE, seeds 0–2 (24 runs).

## Maintenance

As for the Bible arm. Replacing a pick after the freeze needs an entry in `prereg/DEVIATIONS.md`.
