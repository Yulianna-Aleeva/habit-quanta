import json
import sqlite3
from dataclasses import asdict
from datetime import date, datetime, time
from pathlib import Path
from typing import Optional

from config import DB_PATH
from models import (
    Habit,
    HabitLog,
    QuietWindow,
    RecurrenceRule,
    RewardMilestone,
    UserProfile,
)

SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS habits (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    title TEXT NOT NULL,
    section TEXT NOT NULL,
    mode TEXT NOT NULL,
    recurrence_json TEXT NOT NULL,
    unit TEXT NOT NULL,
    target_value REAL NOT NULL,
    scheduled_time TEXT,
    created_at TEXT NOT NULL,
    is_core INTEGER NOT NULL,
    fluctuation_enabled INTEGER NOT NULL,
    inertia_enabled INTEGER NOT NULL,
    quantum_leap_enabled INTEGER NOT NULL,
    is_protected INTEGER NOT NULL,
    show_in_calendar INTEGER NOT NULL,
    chain_order_mode TEXT NOT NULL,
    chain_parent_id INTEGER,
    countdown_start_count INTEGER,
    countdown_target_date TEXT,
    reward_title TEXT NOT NULL,
    reward_images_json TEXT NOT NULL,
    milestones_json TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS habit_logs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    habit_id INTEGER NOT NULL,
    logged_at TEXT NOT NULL,
    status TEXT NOT NULL,
    value REAL NOT NULL,
    FOREIGN KEY (habit_id) REFERENCES habits(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS profile (
    id INTEGER PRIMARY KEY CHECK (id = 1),
    avatar_index INTEGER NOT NULL,
    impulse_gender TEXT NOT NULL,
    all_day_mode TEXT NOT NULL,
    all_day_limit INTEGER NOT NULL,
    app_pin_hash TEXT,
    impulse_pin_hash TEXT
);

CREATE INDEX IF NOT EXISTS idx_habits_section ON habits(section);
CREATE INDEX IF NOT EXISTS idx_logs_habit_time ON habit_logs(habit_id, logged_at);
"""


def _serialize_recurrence(rule: RecurrenceRule) -> str:
    payload = asdict(rule)
    payload["anchor_time"] = rule.anchor_time.isoformat() if rule.anchor_time else None
    if rule.quiet_window:
        payload["quiet_window"] = {
            "start": rule.quiet_window.start.isoformat(),
            "end": rule.quiet_window.end.isoformat(),
        }
    return json.dumps(payload, ensure_ascii=False)


def _deserialize_recurrence(raw: str) -> RecurrenceRule:
    data = json.loads(raw)
    anchor = time.fromisoformat(data["anchor_time"]) if data["anchor_time"] else None
    quiet_raw = data.get("quiet_window")
    quiet = (
        QuietWindow(
            start=time.fromisoformat(quiet_raw["start"]),
            end=time.fromisoformat(quiet_raw["end"]),
        )
        if quiet_raw
        else None
    )
    return RecurrenceRule(
        kind=data["kind"],
        interval_value=data["interval_value"],
        interval_unit=data["interval_unit"],
        active_days=data["active_days"],
        rest_days=data["rest_days"],
        weekdays=tuple(data["weekdays"]),
        month_days=tuple(data["month_days"]),
        target_count=data["target_count"],
        period_unit=data["period_unit"],
        anchor_time=anchor,
        quiet_window=quiet,
    )


def _row_to_habit(row: sqlite3.Row) -> Habit:
    milestones = tuple(
        RewardMilestone(
            numerator=item["numerator"],
            denominator=item["denominator"],
            title=item["title"],
            image_paths=tuple(item["image_paths"]),
        )
        for item in json.loads(row["milestones_json"])
    )
    return Habit(
        id=row["id"],
        title=row["title"],
        section=row["section"],
        mode=row["mode"],
        recurrence=_deserialize_recurrence(row["recurrence_json"]),
        unit=row["unit"],
        target_value=row["target_value"],
        scheduled_time=(
            time.fromisoformat(row["scheduled_time"])
            if row["scheduled_time"]
            else None
        ),
        created_at=datetime.fromisoformat(row["created_at"]),
        is_core=bool(row["is_core"]),
        fluctuation_enabled=bool(row["fluctuation_enabled"]),
        inertia_enabled=bool(row["inertia_enabled"]),
        quantum_leap_enabled=bool(row["quantum_leap_enabled"]),
        is_protected=bool(row["is_protected"]),
        show_in_calendar=bool(row["show_in_calendar"]),
        chain_order_mode=row["chain_order_mode"],
        chain_parent_id=row["chain_parent_id"],
        countdown_start_count=row["countdown_start_count"],
        countdown_target_date=(
            date.fromisoformat(row["countdown_target_date"])
            if row["countdown_target_date"]
            else None
        ),
        reward_title=row["reward_title"],
        reward_images=tuple(json.loads(row["reward_images_json"])),
        milestones=milestones,
    )


class Storage:
    def __init__(self, db_path: Path = DB_PATH) -> None:
        self.db_path = db_path
        self.conn = sqlite3.connect(self.db_path)
        self.conn.row_factory = sqlite3.Row
        self.conn.execute("PRAGMA foreign_keys = ON")
        self.conn.executescript(SCHEMA_SQL)
        self._ensure_profile()

    def _ensure_profile(self) -> None:
        self.conn.execute(
            """
            INSERT OR IGNORE INTO profile (
                id, avatar_index, impulse_gender, all_day_mode,
                all_day_limit, app_pin_hash, impulse_pin_hash
            )
            VALUES (1, 1, 'female', 'top_n', 3, NULL, NULL)
            """
        )
        self.conn.commit()

    def save_habit(self, habit: Habit) -> int:
        milestones_json = json.dumps(
            [asdict(item) for item in habit.milestones],
            ensure_ascii=False,
        )
        params = (
            habit.title,
            habit.section,
            habit.mode,
            _serialize_recurrence(habit.recurrence),
            habit.unit,
            habit.target_value,
            habit.scheduled_time.isoformat() if habit.scheduled_time else None,
            habit.created_at.isoformat(),
            int(habit.is_core),
            int(habit.fluctuation_enabled),
            int(habit.inertia_enabled),
            int(habit.quantum_leap_enabled),
            int(habit.is_protected),
            int(habit.show_in_calendar),
            habit.chain_order_mode,
            habit.chain_parent_id,
            habit.countdown_start_count,
            (
                habit.countdown_target_date.isoformat()
                if habit.countdown_target_date
                else None
            ),
            habit.reward_title,
            json.dumps(list(habit.reward_images), ensure_ascii=False),
            milestones_json,
        )
        if habit.id is None:
            cursor = self.conn.execute(
                """
                INSERT INTO habits (
                    title, section, mode, recurrence_json, unit, target_value,
                    scheduled_time, created_at, is_core, fluctuation_enabled,
                    inertia_enabled, quantum_leap_enabled, is_protected,
                    show_in_calendar, chain_order_mode, chain_parent_id,
                    countdown_start_count, countdown_target_date,
                    reward_title, reward_images_json, milestones_json
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                params,
            )
            self.conn.commit()
            return int(cursor.lastrowid)
        self.conn.execute(
            """
            UPDATE habits SET
                title = ?, section = ?, mode = ?, recurrence_json = ?,
                unit = ?, target_value = ?, scheduled_time = ?, created_at = ?,
                is_core = ?, fluctuation_enabled = ?, inertia_enabled = ?,
                quantum_leap_enabled = ?, is_protected = ?,
                show_in_calendar = ?, chain_order_mode = ?,
                chain_parent_id = ?, countdown_start_count = ?,
                countdown_target_date = ?, reward_title = ?,
                reward_images_json = ?, milestones_json = ?
            WHERE id = ?
            """,
            params + (habit.id,),
        )
        self.conn.commit()
        return habit.id

    def list_habits(self, section: Optional[str] = None) -> list[Habit]:
        if section is None:
            rows = self.conn.execute("SELECT * FROM habits").fetchall()
        else:
            rows = self.conn.execute(
                "SELECT * FROM habits WHERE section = ?",
                (section,),
            ).fetchall()
        return [_row_to_habit(row) for row in rows]

    def add_log(self, log: HabitLog) -> int:
        cursor = self.conn.execute(
            """
            INSERT INTO habit_logs (habit_id, logged_at, status, value)
            VALUES (?, ?, ?, ?)
            """,
            (log.habit_id, log.logged_at.isoformat(), log.status, log.value),
        )
        self.conn.commit()
        return int(cursor.lastrowid)

    def list_logs_for_habits(
            self, habit_ids: list[int]
    ) -> dict[int, list[HabitLog]]:
        grouped: dict[int, list[HabitLog]] = {hid: [] for hid in habit_ids}
        if not habit_ids:
            return grouped
        placeholders = ",".join("?" for _ in habit_ids)
        rows = self.conn.execute(
            f"""
            SELECT * FROM habit_logs
            WHERE habit_id IN ({placeholders})
            ORDER BY logged_at ASC
            """,
            habit_ids,
        ).fetchall()
        for row in rows:
            grouped[row["habit_id"]].append(
                HabitLog(
                    id=row["id"],
                    habit_id=row["habit_id"],
                    logged_at=datetime.fromisoformat(row["logged_at"]),
                    status=row["status"],
                    value=row["value"],
                )
            )
        return grouped


def load_profile(self) -> UserProfile:
    row = self.conn.execute("SELECT * FROM profile WHERE id = 1").fetchone()
    return UserProfile(
        avatar_index=row["avatar_index"],
        impulse_gender=row["impulse_gender"],
        all_day_mode=row["all_day_mode"],
        all_day_limit=row["all_day_limit"],
        app_pin_hash=row["app_pin_hash"],
        impulse_pin_hash=row["impulse_pin_hash"],
    )


def save_profile(self, profile: UserProfile) -> None:
    self.conn.execute(
        """
        UPDATE profile SET
            avatar_index = ?, impulse_gender = ?, all_day_mode = ?,
            all_day_limit = ?, app_pin_hash = ?, impulse_pin_hash = ?
        WHERE id = 1
        """,
        (
            profile.avatar_index,
            profile.impulse_gender,
            profile.all_day_mode,
            profile.all_day_limit,
            profile.app_pin_hash,
            profile.impulse_pin_hash,
        ),
    )
    self.conn.commit()


def close(self) -> None:
    self.conn.close()
