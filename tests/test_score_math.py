import math

import pytest

from paattu import score as S
from paattu.audio import max_inner_silence
from tests.conftest import TAMIL_OK


def test_word_recall_exact_and_partial():
    heard_all = " ".join(l for l in TAMIL_OK.splitlines() if l and not l.startswith("["))
    assert S.word_recall(TAMIL_OK, heard_all) == pytest.approx(1.0)
    half = "கல்லூரி கேன்டீன் டீ நினைவு இரவு முழுக்க சிரிப்பு மழை"
    r = S.word_recall(TAMIL_OK, half)
    assert 0.3 < r < 0.7
    assert S.word_recall(TAMIL_OK, "") == 0.0
    assert S.word_recall("", "anything") == 0.0


def test_word_recall_is_fuzzy():
    # small spelling differences (vowel sign) still count
    assert S.word_recall("[verse]\nசிரிப்பு மழை", "சிரிப்பூ மழை") == 1.0


def test_name_heard():
    assert S.name_heard("இன்று பிரியா உன் நாள்", ["Priya", "பிரியா"])
    assert S.name_heard("happy birthday priyaa", ["Priya"])
    assert not S.name_heard("இன்று உன் நாள்", ["Priya", "பிரியா"])
    assert not S.name_heard("", ["Priya"])


def test_sub_scores():
    assert S.loudness_score(-14) == 1.0
    assert S.loudness_score(-20) == 0.0
    assert S.loudness_score(float("-inf")) == 0.0
    assert S.clipping_score(-1.5, 0.0) == 1.0
    assert S.clipping_score(0.3, 0.0) == 0.5
    assert S.clipping_score(0.0, 0.01) == 0.0
    assert S.silence_score(1.9) == 1.0
    assert S.silence_score(4.0) == pytest.approx(0.5)
    assert S.silence_score(10) == 0.0
    assert S.duration_score(60, 60) == 1.0
    assert S.duration_score(45, 60) == pytest.approx(0.5)
    assert S.duration_score(10, 60) == 0.0


def test_weighted_total():
    perfect = {k: 1.0 for k in S.WEIGHTS}
    assert S.weighted_total(perfect) == 100.0
    assert math.isclose(sum(S.WEIGHTS.values()), 1.0)
    # instrumentals ignore speech terms and renormalise
    no_speech = {**perfect, "recall": 0.0, "name": 0.0}
    assert S.weighted_total(no_speech, instrumental=True) == 100.0
    assert S.weighted_total(no_speech, instrumental=False) == pytest.approx(50.0)


def test_max_inner_silence_ignores_edges():
    sil = [(0.0, 1.5), (9.5, 12.5), (18.0, 20.0)]
    assert max_inner_silence(sil, 20.0) == pytest.approx(3.0)
    assert max_inner_silence([(0.0, 2.0)], 10.0) == 0.0
