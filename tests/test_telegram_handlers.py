import pytest


def _button_callback_data(message) -> str:
    """Read callback data from either raw Telegram dictionaries or aiogram models."""
    markup = message.reply_markup
    if isinstance(markup, dict):
        return markup["inline_keyboard"][0][0]["callback_data"]
    return markup.inline_keyboard[0][0].callback_data


@pytest.mark.asyncio
async def test_start_command_shows_welcome_and_begin_button(bot_client):
    user = bot_client.create_user(user_id=101, first_name="Alice")

    await user.send_command("start")

    assert user.has_received_message_containing("Добро пожаловать в superJourney")
    message = user.get_last_message()
    assert _button_callback_data(message) == "begin"


@pytest.mark.asyncio
async def test_begin_opens_first_riddle_and_wrong_answer_keeps_player_on_level(bot_client):
    user = bot_client.create_user(user_id=102, first_name="Bob")
    await user.send_command("start")
    await user.click_button("begin")

    assert user.has_received_message_containing("Сколько будет два плюс два?")
    await user.send_message("неверный ответ")

    assert user.has_received_message_containing("Попробуй ещё раз")
    assert user.has_received_message_containing("Уровень 1/2")


@pytest.mark.asyncio
async def test_correct_text_answers_advance_and_complete_the_journey(bot_client):
    user = bot_client.create_user(user_id=103, first_name="Carol")
    await user.send_command("start")
    await user.click_button("begin")

    await user.send_message(" 4 ")
    assert user.has_received_message_containing("Столица Франции?")

    await user.send_message("Париж")
    assert user.has_received_message_containing("ФИНАЛЬНАЯ КАРТА ПУТЕШЕСТВИЯ")


@pytest.mark.asyncio
async def test_answer_callback_advances_level(bot_client, repository):
    user = bot_client.create_user(user_id=104, first_name="Drew")

    await user.send_command("start")
    await user.click_button("begin")

    await user.click_button("answer:1:1")

    # Correct callback answers edit the existing riddle card instead of sending
    # a new message, so assert against the latest message's updated text.
    assert "Столица Франции?" in user.get_last_message().text


@pytest.mark.asyncio
async def test_stats_and_empty_leaderboard_commands(bot_client):
    user = bot_client.create_user(user_id=105, first_name="Eve")

    await user.send_command("stats")
    assert user.has_received_message_containing("Статистика игрока Eve")
    assert user.has_received_message_containing("Всего ответов: 0")

    await user.send_command("leaderboard")
    assert user.has_received_message_containing("Пока нет завершённых путешествий")
