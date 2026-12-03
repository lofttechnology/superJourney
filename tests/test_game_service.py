import pytest

from app.services.game_service import GameService


@pytest.fixture
def game_service(levels):
    class RepositoryStub:
        def get_elapsed_seconds(self, user_id):
            return 61

        def get_level_elapsed_seconds(self, user_id):
            return 9

    return GameService(RepositoryStub(), levels)


def test_answer_comparison_is_case_and_whitespace_insensitive(game_service):
    # The configured answer is Cyrillic "Париж", so use the same alphabet
    # while checking case- and whitespace-insensitive matching.
    result = game_service.resolve_answer(2, "  пАрИж  ")

    assert result == {
        "is_correct": True,
        "message": "Второй уровень пройден!",
        "next_level": 3,
        "finished": True,
    }


def test_incorrect_answer_does_not_advance(game_service):
    result = game_service.resolve_answer(1, "London")

    assert result["is_correct"] is False
    assert result["next_level"] == 1
    assert result["finished"] is False
    assert "Попробуй ещё раз" in result["message"]


@pytest.mark.parametrize("level", [0, 3, -1])
def test_get_level_rejects_numbers_outside_configured_range(game_service, level):
    with pytest.raises(ValueError):
        game_service.get_level(level)


def test_stage_intro_contains_riddle_and_both_elapsed_times(game_service):
    text = game_service.get_stage_intro(1, user_id=42)

    assert "Уровень 1/2" in text
    assert "Сколько будет два плюс два?" in text
    assert "Общее время: 1м 1с" in text
    assert "На эту загадку: 0м 9с" in text


def test_keyboard_has_answer_callbacks_and_navigation(game_service):
    keyboard = game_service.build_inline_keyboard(1)
    callback_data = [button.callback_data for row in keyboard.inline_keyboard for button in row]

    assert callback_data[:2] == ["answer:1:0", "answer:1:1"]
    assert "retry" in callback_data
    assert "map" in callback_data
    assert "restart" in callback_data


def test_map_marks_passed_current_and_locked_levels(game_service):
    text = game_service.map_text(current_level=2)

    assert "✅ Точка 1" in text
    assert "📍 Точка 2" in text
    assert "Текущая цель: уровень 2/2" in text


def test_final_card_includes_route_and_duration(game_service):
    text = game_service.final_card(3661)

    assert "Точка 1 → Точка 2" in text
    assert "1ч 1м 1с" in text
    assert "2/2" in text


@pytest.mark.parametrize("seconds,expected", [(0, "0м 0с"), (125, "2м 5с"), (3600, "1ч 0м 0с"), (None, "—")])
def test_format_duration(seconds, expected):
    assert GameService.format_duration(seconds) == expected


def test_welcome_keyboard_has_begin_callback(game_service):
    keyboard = game_service.build_inline_keyboard(1, "welcome")

    assert keyboard.inline_keyboard[0][0].callback_data == "begin"


def test_finished_map_marks_all_levels_completed(game_service):
    text = game_service.map_text(current_level=2, completed=True)

    assert text.count("✅") == 2
    assert "Путешествие завершено" in text
