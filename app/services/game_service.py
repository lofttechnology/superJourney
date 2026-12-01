"""Сервис игровой логики и формирования пользовательских карточек."""

from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

from app.domain.journey import Riddle


class GameService:
    """Предоставляет уровни, проверяет ответы и готовит тексты игры."""

    def __init__(self, repository, levels: list[Riddle]):
        """Создать сервис для набора уровней и репозитория прогресса.

        Parameters
        ----------
        repository
            Хранилище прогресса, используемое для получения времени игрока.
        levels : list of Riddle
            Последовательность уровней путешествия.
        """
        self.repository = repository
        self.levels = levels

    @property
    def total_levels(self) -> int:
        """Вернуть число настроенных уровней."""
        return len(self.levels)

    def get_level(self, level: int) -> Riddle:
        """Получить уровень по его нумерации, начинающейся с единицы.

        Parameters
        ----------
        level : int
            Номер запрашиваемого уровня.

        Returns
        -------
        Riddle
            Данные указанного уровня.

        Raises
        ------
        ValueError
            Если номер уровня выходит за настроенный диапазон.
        """
        if level < 1 or level > self.total_levels:
            raise ValueError(f"Level {level} is outside the configured range.")
        return self.levels[level - 1]

    def get_start_message(self) -> str:
        """Сформировать приветственный текст перед началом путешествия."""
        return (
            "🌍 Добро пожаловать в superJourney!\n\n"
            "Тебя ждут загадки, уровни и путешествие по неизведанным местам.\n"
            "Твоё путешествие начинается сейчас. Тебе нужно доехать до м. Спортивная, не выходя из метро, прямо с платформы, перейти на трасолл, доехать до выхода на м. О.\n"
            "Ограничения по времени нет — общий таймер начнётся, когда ты отправишься в путь.\n\n"
            "Нажми кнопку, чтобы открыть карту и отправиться в путь!"
        )

    def get_stage_intro(self, level: int, user_id: int) -> str:
        """Сформировать карточку уровня с загадкой и временем игрока.

        Parameters
        ----------
        level : int
            Номер текущего уровня.
        user_id : int
            Идентификатор игрока в Telegram.

        Returns
        -------
        str
            Текст карточки уровня.
        """
        riddle = self.get_level(level)
        total_elapsed = self.repository.get_elapsed_seconds(user_id)
        level_elapsed = self.repository.get_level_elapsed_seconds(user_id)
        return (
            f"🎮 Уровень {level}/{self.total_levels}\n"
            f"📍 {riddle.title} — {riddle.map_label}\n"
            f"⏱ Общее время: {self.format_duration(total_elapsed)}\n"
            f"🧩 На эту загадку: {self.format_duration(level_elapsed)}\n\n"
            f"{riddle.question}\n\n"
            "Выбери вариант кнопкой ниже или отправь ответ сообщением."
        )

    def build_inline_keyboard(self, level: int, page: str = "stage") -> InlineKeyboardMarkup:
        """Построить клавиатуру для приветствия, уровня, карты или финала.

        Parameters
        ----------
        level : int
            Текущий уровень, используемый для кнопок вариантов ответа.
        page : str, optional
            Вид страницы: ``stage``, ``welcome``, ``finished`` или ``map``.

        Returns
        -------
        aiogram.types.InlineKeyboardMarkup
            Клавиатура для отправки вместе с сообщением.
        """
        if page == "welcome":
            return InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="🚀 Начать путешествие", callback_data="begin")]])
        if page == "finished":
            return InlineKeyboardMarkup(inline_keyboard=[
                [InlineKeyboardButton(text="🗺️ Финальная карта", callback_data="map")],
                [InlineKeyboardButton(text="🔁 Новое путешествие", callback_data="restart")],
                [InlineKeyboardButton(text="📊 Моя статистика", callback_data="stats")],
            ])
        if page == "map":
            return InlineKeyboardMarkup(inline_keyboard=[
                [InlineKeyboardButton(text="⬅️ К загадке", callback_data="back")],
                [InlineKeyboardButton(text="🔁 Начать заново", callback_data="restart")],
            ])
        riddle = self.get_level(level)
        rows = [[InlineKeyboardButton(text=option, callback_data=f"answer:{level}:{index}")] for index, option in enumerate(riddle.options)]
        rows.extend([
            [InlineKeyboardButton(text="🔄 Обновить карточку", callback_data="retry"), InlineKeyboardButton(text="🗺️ Карта", callback_data="map")],
            [InlineKeyboardButton(text="📊 Статистика", callback_data="stats"), InlineKeyboardButton(text="🏳️ Начать заново", callback_data="restart")],
        ])
        return InlineKeyboardMarkup(inline_keyboard=rows)

    def map_text(self, current_level: int, completed: bool = False) -> str:
        """Сформировать карту маршрута и обозначить прогресс игрока.

        Parameters
        ----------
        current_level : int
            Номер активного уровня.
        completed : bool, optional
            Пройдено ли путешествие целиком.

        Returns
        -------
        str
            Текст карты с маркерами пройденных и будущих точек.
        """
        passed = self.total_levels if completed else max(0, current_level - 1)
        route = []
        for index, level in enumerate(self.levels, start=1):
            marker = "✅" if index <= passed else ("📍" if index == current_level and not completed else "🔒")
            route.append(f"{marker} {level.map_label}")
        text = "🗺️ Карта superJourney\n\n" + "\n⬇️\n".join(route)
        return text + ("\n\n🏆 Финиш — Путешествие завершено!" if completed else f"\n\n🎯 Текущая цель: уровень {current_level}/{self.total_levels}")

    def resolve_answer(self, level: int, raw_answer: str) -> dict:
        """Сравнить ответ игрока с правильным ответом уровня.

        Parameters
        ----------
        level : int
            Номер уровня, ответ на который проверяется.
        raw_answer : str
            Ответ игрока до нормализации.

        Returns
        -------
        dict
            Результат с ключами ``is_correct``, ``message``, ``next_level`` и ``finished``.
        """
        riddle = self.get_level(level)
        if str(raw_answer).strip().casefold() == riddle.answer.strip().casefold():
            next_level = level + 1
            return {"is_correct": True, "message": riddle.success_message, "next_level": next_level, "finished": next_level > self.total_levels}
        return {"is_correct": False, "message": "❌ Не совсем! Попробуй ещё раз — таймер продолжает идти.", "next_level": level, "finished": False}

    def final_card(self, elapsed_seconds: int) -> str:
        """Сформировать итоговую карточку завершённого путешествия.

        Parameters
        ----------
        elapsed_seconds : int
            Полное время прохождения в секундах.

        Returns
        -------
        str
            Финальный текст с маршрутом и длительностью.
        """
        route = " → ".join(level.map_label for level in self.levels)
        return (
            "🏆 ФИНАЛЬНАЯ КАРТА ПУТЕШЕСТВИЯ\n\n"
            "🎉 Все уровни пройдены! Ты настоящий мастер загадок.\n\n"
            f"🗺️ Маршрут:\n{route}\n\n"
            f"⏱ Общее время прохождения: {self.format_duration(elapsed_seconds)}\n"
            f"⭐ Уровней пройдено: {self.total_levels}/{self.total_levels}\n\n"
            "Сохрани этот маршрут в памяти и отправляйся в новое приключение!\n"
            "Теперь иди в кафе британские пекарни большой проспект петроградской стороны дом 80"
        )

    @staticmethod
    def format_duration(seconds: int | None) -> str:
        """Преобразовать длительность в читаемую строку.

        Parameters
        ----------
        seconds : int or None
            Длительность в секундах или ``None``, если время неизвестно.

        Returns
        -------
        str
            Длительность в формате часов, минут и секунд либо тире.
        """
        if seconds is None:
            return "—"
        minutes, remainder = divmod(seconds, 60)
        hours, minutes = divmod(minutes, 60)
        if hours:
            return f"{hours}ч {minutes}м {remainder}с"
        return f"{minutes}м {remainder}с"
