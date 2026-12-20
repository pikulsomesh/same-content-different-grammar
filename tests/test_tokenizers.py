from scdg.tokenizers import ByteTokenizer, BPETokenizer, load_tokenizer

HINDI = ["किसान खेत में रोटी देखता है।", "बच्चा नदी के पास पानी ढूँढता है।"] * 20
ENGLISH = ["The farmer sees the bread in the field.", "A child finds the water by the river."] * 20


def test_byte_roundtrip(tmp_path):
    tok = ByteTokenizer()
    s = "Mañana 東京 किसान"
    assert tok.decode(tok.encode(s)) == s
    assert tok.vocab_size == 257 and tok.eos_id == 256
    tok.save(tmp_path / "t.json")
    assert isinstance(load_tokenizer(tmp_path / "t.json"), ByteTokenizer)


def test_bpe_roundtrip_and_eos(tmp_path):
    tok = BPETokenizer.train(ENGLISH + HINDI, vocab_size=300)
    assert tok.vocab_size <= 300
    assert tok.eos_id == 0
    for s in ENGLISH[:2] + HINDI[:2] + ["unseen: Ελληνικά ქართული"]:
        ids = tok.encode(s)
        assert tok.eos_id not in ids
        assert tok.decode(ids) == s
    tok.save(tmp_path / "t.json")
    tok2 = load_tokenizer(tmp_path / "t.json")
    assert tok2.encode(HINDI[0]) == tok.encode(HINDI[0])


def test_bpe_keeps_combining_marks_inside_words():
    # GPT-2's regex would split Devanagari words at vowel signs (category Mc/Mn).
    tok = BPETokenizer.train(HINDI, vocab_size=400)
    pieces = [tok.decode([i]) for i in tok.encode("किसान")]
    assert all(p[0] not in "ािीुूेैोौं्" for p in pieces if p), pieces
