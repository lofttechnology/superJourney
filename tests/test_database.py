from datetime import datetime, timedelta, timezone

from app.infrastructure.database import UserProgressRepository


def test_repository_creates_database_parent_and_initializes_player(tmp_path):
    repository = UserProgressRepository(tmp_path / "nested" / "state.db")

    progress = repository.ensure_player(10, "alice", "Alice Smith")

    assert (tmp_path / "nested" / "state.db").exists()
    assert progress["user_id"] == 10
    assert progress["level"] == 1
    assert progress["completed"] == 0
    assert repository.get_progress(999) is None


def test_start_game_resets_progress_and_increments_lifetime_starts(tmp_path):
    repository = UserProgressRepository(tmp_path / "state.db")
    repository.start_game(10, "alice", "Alice")
    repository.record_attempt(10, correct=False)
    repository.start_game(10, "alice", "Alice")

    progress = repository.get_progress(10)
    stats = repository.get_player_stats(10)

    assert progress["level"] == 1
    assert progress["attempts"] == 0
    assert progress["completed"] == 0
    assert stats["games_started"] == 2
    assert stats["total_attempts"] == 1


def test_attempts_and_timeouts_are_recorded_in_progress_and_stats(tmp_path):
    repository = UserProgressRepository(tmp_path / "state.db")
    repository.start_game(10, "alice", "Alice")

    repository.record_attempt(10, correct=True)
    repository.record_attempt(10, correct=False)
    repository.record_timeout(10)

    assert repository.get_progress(10)["attempts"] == 2
    assert repository.get_progress(10)["timeouts"] == 1
    assert repository.get_player_stats(10)["total_attempts"] == 2
    assert repository.get_player_stats(10)["timeouts"] == 1


def test_level_transitions_update_current_level_and_remaining_adapter(tmp_path):
    repository = UserProgressRepository(tmp_path / "state.db")
    repository.start_game(10, "alice", "Alice")

    repository.move_to_level(10, 2)

    assert repository.get_progress(10)["level"] == 2
    assert repository.get_remaining_seconds(10, 0) == 1
    assert repository.get_remaining_seconds_for_progress({}, 15) == 15


def test_completion_updates_best_time_and_leaderboard(tmp_path):
    repository = UserProgressRepository(tmp_path / "state.db")
    repository.start_game(10, "alice", "Alice")

    elapsed = repository.mark_completed(10)
    leaderboard = repository.get_leaderboard()

    assert elapsed >= 0
    assert repository.get_progress(10)["completed"] == 1
    assert repository.get_player_stats(10)["games_completed"] == 1
    assert repository.get_player_stats(10)["best_time_seconds"] == elapsed
    assert [row["display_name"] for row in leaderboard] == ["Alice"]


def test_completion_keeps_the_fastest_result_across_replays(tmp_path):
    repository = UserProgressRepository(tmp_path / "state.db")
    repository.start_game(10, "alice", "Alice")
    with repository._connect() as connection:
        slower = (datetime.now(timezone.utc) - timedelta(seconds=120)).isoformat()
        connection.execute("UPDATE user_progress SET started_at=? WHERE user_id=?", (slower, 10))
    repository.mark_completed(10)
    first_best = repository.get_player_stats(10)["best_time_seconds"]

    repository.start_game(10, "alice", "Alice")
    repository.mark_completed(10)

    stats = repository.get_player_stats(10)
    assert stats["games_completed"] == 2
    assert stats["best_time_seconds"] <= first_best


def test_leaderboard_respects_limit(tmp_path):
    repository = UserProgressRepository(tmp_path / "state.db")
    for user_id in (1, 2, 3):
        repository.start_game(user_id, None, f"Player {user_id}")
        repository.mark_completed(user_id)

    assert len(repository.get_leaderboard(limit=2)) == 2
