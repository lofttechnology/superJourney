import pytest

from app.domain.journey import load_riddles


def test_load_riddles_adds_answer_and_deduplicates_options(tmp_path):
    path = tmp_path / "levels.yaml"
    path.write_text("""levels:
  - id: first
    title: Test location
    question: Test question?
    answer: correct
    options: [wrong, wrong, ' correct ']
""", encoding="utf-8")

    [riddle] = load_riddles(path)

    assert riddle.title == "Test location"
    assert riddle.answer == "correct"
    assert riddle.options == ("wrong", "correct")
    assert riddle.map_label == "📍 Test location"
    assert riddle.time_limit_seconds == 30


def test_load_riddles_adds_missing_correct_answer(tmp_path, sample_levels_yaml):
    path = tmp_path / "levels.yaml"
    path.write_text(sample_levels_yaml, encoding="utf-8")

    [riddle] = load_riddles(path)

    assert riddle.options == ("wrong", "correct")


@pytest.mark.parametrize(
    ("contents", "message"),
    [
        ("levels: []", "non-empty 'levels'"),
        ("levels: [not-a-mapping]", "must be a mapping"),
        ("levels:\n  - title: ''\n    question: q\n    answer: a", "non-empty 'title'"),
        ("levels:\n  - title: t\n    question: q\n    answer: '  '", "non-empty answer"),
        ("levels:\n  - title: t\n    question: q\n    answer: a\n    options: []", "non-empty list"),
        ("levels:\n  - title: t\n    question: q\n    answer: a\n    time_limit_seconds: 0", "positive integer"),
    ],
)
def test_load_riddles_rejects_invalid_configuration(tmp_path, contents, message):
    path = tmp_path / "invalid.yaml"
    path.write_text(contents, encoding="utf-8")

    with pytest.raises(RuntimeError, match=message):
        load_riddles(path)


def test_load_riddles_rejects_duplicate_ids(tmp_path):
    path = tmp_path / "duplicate.yaml"
    path.write_text("""levels:
  - id: same
    title: First
    question: Q1
    answer: A1
  - id: same
    title: Second
    question: Q2
    answer: A2
""", encoding="utf-8")

    with pytest.raises(RuntimeError, match="Duplicate level id"):
        load_riddles(path)


def test_load_riddles_reports_missing_file(tmp_path):
    with pytest.raises(RuntimeError, match="Levels configuration not found"):
        load_riddles(tmp_path / "missing.yaml")
