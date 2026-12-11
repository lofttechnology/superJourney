"""Install per-player route selection around the existing Telegram handlers."""

from contextvars import ContextVar
import sqlite3

from aiogram import Router
from aiogram.types import CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup, Message

from app.handlers.telegram_handlers import JourneyBot
from app.infrastructure.database import UserProgressRepository
from app.services.game_service import GameService
from app.services.room_exploration import RoomExploration


def install_route_selection() -> None:
    """Add route selection and per-user service isolation to ``JourneyBot``."""
    if getattr(JourneyBot, "_route_selection_installed", False):
        return

    original_init = JourneyBot.__init__
    original_callback = JourneyBot.handle_callback
    original_text = JourneyBot.handle_text
    original_start_game = UserProgressRepository.start_game

    def init(self, repository, routes):
        if not isinstance(routes, list) or not routes or not hasattr(routes[0], "route_id"):
            return original_init(self, repository, routes)
        self.repository = repository
        self.routes = {route.route_id: route for route in routes}
        self.route_ids = list(self.routes)
        self.default_route = self.route_ids[0]
        self._route_context = ContextVar(f"journey_route_{id(self)}", default=self.default_route)
        self._game_services = {
            route_id: GameService(repository, route.levels)
            for route_id, route in self.routes.items()
        }
        self.game_service = _RouteAwareGameService(
            self._game_services, self._route_context, self.default_route
        )
        self._exploration_sessions: dict[int, tuple[str, RoomExploration]] = {}
        self._ensure_route_column(repository)
        self.router = Router(name="journey")
        self._timer_tasks = {}
        self._register_handlers()

    def ensure_route_column(repository) -> None:
        with sqlite3.connect(str(repository.db_path)) as connection:
            existing = {row[1] for row in connection.execute("PRAGMA table_info(user_progress)")}
            if "route_id" not in existing:
                connection.execute("ALTER TABLE user_progress ADD COLUMN route_id TEXT")

    def start_game(self, user_id, username, display_name, route_id=None):
        original_start_game(self, user_id, username, display_name)
        with sqlite3.connect(str(self.db_path)) as connection:
            connection.execute(
                "UPDATE user_progress SET route_id=? WHERE user_id=?",
                (route_id, user_id),
            )

    async def start(self, message: Message) -> None:
        self._cancel_timer(message.from_user.id)
        if hasattr(self, "_exploration_sessions"):
            self._exploration_sessions.pop(message.from_user.id, None)
        await message.answer(
            "🗺️ Выбери маршрут загадок, который хочешь пройти:",
            reply_markup=self._route_keyboard(),
        )

    def route_keyboard(self) -> InlineKeyboardMarkup:
        rows = [
            [InlineKeyboardButton(text=route.title, callback_data=f"route:{index}")]
            for index, route in enumerate(self.routes.values())
        ]
        return InlineKeyboardMarkup(inline_keyboard=rows)

    async def handle_callback(self, query: CallbackQuery, bot) -> None:
        data = query.data or ""
        user = query.from_user
        if data == "restart":
            self._cancel_timer(user.id)
            if hasattr(self, "_exploration_sessions"):
                self._exploration_sessions.pop(user.id, None)
            await query.answer()
            if query.message:
                await query.message.edit_text(
                    "🗺️ Выбери маршрут загадок, который хочешь пройти:",
                    reply_markup=self._route_keyboard(),
                )
            return
        if data.startswith("route:"):
            await query.answer()
            try:
                route_index = int(data.partition(":")[2])
                route_id = self.route_ids[route_index]
            except (ValueError, IndexError):
                await query.answer("Не удалось определить маршрут. Запусти /start и выбери его снова.", show_alert=True)
                return
            self._cancel_timer(user.id)
            self._exploration_sessions.pop(user.id, None)
            username, display = self._identity(user)
            self.repository.start_game(user.id, username, display, route_id=route_id)
            token = self._route_context.set(route_id)
            try:
                if query.message:
                    route = self.routes[route_id]
                    await query.message.edit_text(
                        f"🗺️ Выбран маршрут: {route.title}\n\n"
                        f"{self.game_service.get_start_message()}",
                        reply_markup=self.game_service.build_inline_keyboard(1, "welcome"),
                    )
            finally:
                self._route_context.reset(token)
            return

        progress = self.repository.get_progress(user.id)
        route_id = progress.get("route_id") if progress else None
        token = self._route_context.set(route_id if route_id in self.routes else self.default_route)
        try:
            await original_callback(self, query, bot)
        finally:
            self._route_context.reset(token)

    async def handle_text(self, message: Message, bot) -> None:
        progress = self.repository.get_progress(message.from_user.id)
        route_id = progress.get("route_id") if progress else None
        token = self._route_context.set(route_id if route_id in self.routes else self.default_route)
        try:
            if progress and not progress["completed"]:
                level = int(progress["level"])
                if 1 <= level <= self.game_service.total_levels:
                    riddle = self.game_service.get_level(level)
                    if riddle.exploration:
                        session_entry = self._exploration_sessions.get(message.from_user.id)
                        if session_entry is None or session_entry[0] != riddle.title:
                            session = RoomExploration(riddle.exploration)
                            self._exploration_sessions[message.from_user.id] = (riddle.title, session)
                        else:
                            session = session_entry[1]
                        response = session.handle(message.text or "")
                        if response is not None:
                            await message.answer(response)
                            return
            await original_text(self, message, bot)
            new_progress = self.repository.get_progress(message.from_user.id)
            if new_progress and new_progress["completed"]:
                self._exploration_sessions.pop(message.from_user.id, None)
        finally:
            self._route_context.reset(token)

    JourneyBot.__init__ = init
    JourneyBot.start = start
    JourneyBot.handle_callback = handle_callback
    JourneyBot.handle_text = handle_text
    JourneyBot._route_keyboard = route_keyboard
    JourneyBot._ensure_route_column = staticmethod(ensure_route_column)
    UserProgressRepository.start_game = start_game
    JourneyBot._route_selection_installed = True


class _RouteAwareGameService:
    """Delegate game operations to the service selected in this task context."""

    def __init__(self, services: dict, route_context: ContextVar, default_route: str):
        self._services = services
        self._route_context = route_context
        self._default_route = default_route

    def __getattr__(self, name: str):
        route_id = self._route_context.get() or self._default_route
        return getattr(self._services[route_id], name)
