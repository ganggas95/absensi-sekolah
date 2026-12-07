from app.services.number_words import (
    decimal_to_words_id,
    format_number_id,
    integer_to_words_id,
    score_to_words,
)


def test_integer_number_words():
    assert integer_to_words_id(0) == "Nol"
    assert integer_to_words_id(1) == "Satu"
    assert integer_to_words_id(10) == "Sepuluh"
    assert integer_to_words_id(11) == "Sebelas"
    assert integer_to_words_id(20) == "Dua Puluh"
    assert integer_to_words_id(65) == "Enam Puluh Lima"
    assert integer_to_words_id(100) == "Seratus"
    assert integer_to_words_id(101) == "Seratus Satu"
    assert integer_to_words_id(897) == "Delapan Ratus Sembilan Puluh Tujuh"
    assert integer_to_words_id(1000) == "Seribu"


def test_decimal_number_words_and_format():
    assert decimal_to_words_id(74.75) == "Tujuh Puluh Empat Koma Tujuh Lima"
    assert score_to_words(80) == "Delapan Puluh"
    assert score_to_words(None) == "-"
    assert format_number_id(74.75) == "74,75"
    assert format_number_id(80.0) == "80"
    assert format_number_id(None) == "-"
