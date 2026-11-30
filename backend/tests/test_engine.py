from pathlib import Path
from pygrid.engine import aggregate, count_words, partition_file

def test_word_count_is_case_insensitive_and_ignores_punctuation():
    assert count_words("Hello, hello! PYTHON-3") == {"hello": 2, "python": 1, "3": 1}

def test_partitions_cover_each_line_once(tmp_path: Path):
    source = tmp_path / "input.txt"
    source.write_text("a\nb\nc\nd\ne\n")
    parts = partition_file(source, tmp_path / "parts", 3)
    assert "".join(p.read_text() for p in parts) == source.read_text()

def test_aggregate_matches_sequential_result():
    text = "red blue red\ngreen blue"
    expected = count_words(text)
    assert aggregate([count_words("red blue red\n"), count_words("green blue")]) == expected
