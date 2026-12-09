import json
import os
import re
import sqlite3
from datetime import date, datetime, timedelta
from typing import Any, Dict, List, Optional, Tuple

import pandas as pd
import streamlit as st
from groq import Groq

# ---------------------------------------------------------------------------
# Configuration & Constants
# ---------------------------------------------------------------------------
DB_PATH = "desi_calorie_tracker.db"

DEFAULT_PROFILE: Dict[str, Any] = {
    "age": 28,
    "sex": "Female",
    "height_unit": "cm",
    "height_cm": 165.0,
    "weight_kg": 65.0,
    "activity_level": "Lightly Active",
    "goal": "Maintain",
    "pregnant_or_breastfeeding": 0,
    "theme_mode": "Light",
}

ACTIVITY_LEVELS: Dict[str, Tuple[float, str]] = {
    "Sedentary": (1.2, "Desk job, little or no formal exercise"),
    "Lightly Active": (1.375, "Light walking or exercise 1–3 days/week"),
    "Moderately Active": (1.55, "Moderate exercise or active routine 3–5 days/week"),
    "Very Active": (1.725, "Hard exercise or physical work 6–7 days/week"),
    "Extra Active": (1.9, "Very heavy physical job or twice-daily training"),
}

GOALS: Dict[str, Tuple[int, str]] = {
    "Maintain": (0, "Keep current weight steady"),
    "Gradual Loss": (-350, "Gentle deficit (~0.3 kg/week)"),
    "Gradual Gain": (300, "Gentle surplus (~0.25 kg/week)"),
}

SAFE_MIN_CALORIES = {
    "Female": 1200,
    "Male": 1500,
}

MEAL_TYPES = ["Breakfast", "Lunch", "Dinner", "Snacks"]

GROQ_MODELS = [
    "llama-3.1-8b-instant",
    "openai/gpt-oss-20b",
    "llama-3.3-70b-versatile",
]

# 54 Common Pakistani / Desi Foods (household portions)
DEFAULT_DESI_FOODS: List[Dict[str, Any]] = [
    # Breads & Rice
    {"name": "Whole Wheat Roti / Chapati", "category": "Breads & Rice", "portion": "1 medium (6-inch)", "grams": 40, "calories": 115, "protein": 3.5, "carbs": 23.0, "fat": 0.8},
    {"name": "Tandoori Roti", "category": "Breads & Rice", "portion": "1 regular", "grams": 65, "calories": 180, "protein": 5.5, "carbs": 36.0, "fat": 1.2},
    {"name": "Tandoori Naan (Plain)", "category": "Breads & Rice", "portion": "1 regular", "grams": 90, "calories": 260, "protein": 7.5, "carbs": 48.0, "fat": 4.0},
    {"name": "Plain Paratha", "category": "Breads & Rice", "portion": "1 medium", "grams": 80, "calories": 260, "protein": 5.0, "carbs": 34.0, "fat": 11.5},
    {"name": "Aloo Paratha", "category": "Breads & Rice", "portion": "1 medium", "grams": 140, "calories": 330, "protein": 6.5, "carbs": 48.0, "fat": 12.0},
    {"name": "Puri", "category": "Breads & Rice", "portion": "1 medium", "grams": 45, "calories": 155, "protein": 3.0, "carbs": 18.0, "fat": 8.0},
    {"name": "Boiled Basmati Rice (Chawal)", "category": "Breads & Rice", "portion": "1 cup cooked", "grams": 160, "calories": 205, "protein": 4.2, "carbs": 44.5, "fat": 0.5},
    {"name": "Chicken Biryani", "category": "Breads & Rice", "portion": "1 standard plate", "grams": 300, "calories": 480, "protein": 22.0, "carbs": 58.0, "fat": 17.0},
    {"name": "Mutton Biryani", "category": "Breads & Rice", "portion": "1 standard plate", "grams": 300, "calories": 540, "protein": 21.0, "carbs": 56.0, "fat": 24.0},
    {"name": "Chicken Pulao", "category": "Breads & Rice", "portion": "1 standard plate", "grams": 280, "calories": 420, "protein": 19.0, "carbs": 52.0, "fat": 14.0},
    {"name": "Matar Pulao", "category": "Breads & Rice", "portion": "1 standard plate", "grams": 250, "calories": 340, "protein": 7.5, "carbs": 55.0, "fat": 9.5},

    # Daal & Vegetarian Curries
    {"name": "Masoor Daal (Tarka)", "category": "Daal & Curries", "portion": "1 katori / bowl", "grams": 200, "calories": 210, "protein": 11.0, "carbs": 28.0, "fat": 6.0},
    {"name": "Chana Daal", "category": "Daal & Curries", "portion": "1 katori / bowl", "grams": 200, "calories": 235, "protein": 12.0, "carbs": 31.0, "fat": 7.0},
    {"name": "Moong Daal", "category": "Daal & Curries", "portion": "1 katori / bowl", "grams": 200, "calories": 195, "protein": 11.5, "carbs": 26.0, "fat": 5.0},
    {"name": "Daal Makhani", "category": "Daal & Curries", "portion": "1 katori / bowl", "grams": 200, "calories": 310, "protein": 11.0, "carbs": 29.0, "fat": 16.5},
    {"name": "Chana Masala / Cholay", "category": "Daal & Curries", "portion": "1 katori / bowl", "grams": 200, "calories": 260, "protein": 10.5, "carbs": 35.0, "fat": 8.5},
    {"name": "Rajma (Red Kidney Beans)", "category": "Daal & Curries", "portion": "1 katori / bowl", "grams": 200, "calories": 240, "protein": 11.0, "carbs": 34.0, "fat": 6.5},
    {"name": "Palak Paneer", "category": "Daal & Curries", "portion": "1 katori / bowl", "grams": 200, "calories": 280, "protein": 13.0, "carbs": 11.0, "fat": 20.5},
    {"name": "Bhindi Masala (Okra)", "category": "Daal & Curries", "portion": "1 katori / bowl", "grams": 150, "calories": 165, "protein": 3.5, "carbs": 14.0, "fat": 10.5},
    {"name": "Aloo Gobhi", "category": "Daal & Curries", "portion": "1 katori / bowl", "grams": 160, "calories": 175, "protein": 4.0, "carbs": 22.0, "fat": 8.0},
    {"name": "Mixed Sabzi", "category": "Daal & Curries", "portion": "1 katori / bowl", "grams": 160, "calories": 160, "protein": 4.0, "carbs": 18.0, "fat": 8.0},
    {"name": "Baingan Bharta", "category": "Daal & Curries", "portion": "1 katori / bowl", "grams": 160, "calories": 155, "protein": 3.0, "carbs": 15.0, "fat": 9.0},

    # Meat Curries & BBQ
    {"name": "Chicken Salan (Home Curry)", "category": "Meat & BBQ", "portion": "1 bowl (2 pcs + gravy)", "grams": 200, "calories": 275, "protein": 24.0, "carbs": 8.0, "fat": 16.0},
    {"name": "Chicken Karahi", "category": "Meat & BBQ", "portion": "1 serving bowl", "grams": 220, "calories": 340, "protein": 26.0, "carbs": 7.5, "fat": 23.0},
    {"name": "Mutton Karahi", "category": "Meat & BBQ", "portion": "1 serving bowl", "grams": 220, "calories": 410, "protein": 24.0, "carbs": 7.0, "fat": 31.5},
    {"name": "Beef Nihari", "category": "Meat & BBQ", "portion": "1 bowl", "grams": 250, "calories": 430, "protein": 25.0, "carbs": 12.0, "fat": 31.0},
    {"name": "Chicken Haleem", "category": "Meat & BBQ", "portion": "1 bowl", "grams": 250, "calories": 330, "protein": 19.0, "carbs": 34.0, "fat": 13.0},
    {"name": "Aloo Gosht (Mutton/Beef)", "category": "Meat & BBQ", "portion": "1 bowl", "grams": 240, "calories": 360, "protein": 21.0, "carbs": 18.0, "fat": 22.5},
    {"name": "Chicken Tikka (Grilled)", "category": "Meat & BBQ", "portion": "1 piece (leg or breast)", "grams": 150, "calories": 240, "protein": 32.0, "carbs": 3.0, "fat": 10.5},
    {"name": "Beef Seekh Kabab", "category": "Meat & BBQ", "portion": "1 skewer piece", "grams": 70, "calories": 165, "protein": 13.0, "carbs": 2.5, "fat": 11.5},
    {"name": "Shami Kabab", "category": "Meat & BBQ", "portion": "1 patty", "grams": 60, "calories": 135, "protein": 9.5, "carbs": 8.0, "fat": 7.0},
    {"name": "Chapli Kabab", "category": "Meat & BBQ", "portion": "1 medium patty", "grams": 100, "calories": 250, "protein": 16.0, "carbs": 6.0, "fat": 18.0},

    # Breakfast & Snacks
    {"name": "Boiled Egg", "category": "Breakfast & Snacks", "portion": "1 large egg", "grams": 50, "calories": 75, "protein": 6.3, "carbs": 0.6, "fat": 5.0},
    {"name": "Desi Omelette (Onion/Tomato)", "category": "Breakfast & Snacks", "portion": "2 eggs", "grams": 110, "calories": 210, "protein": 13.0, "carbs": 3.5, "fat": 16.0},
    {"name": "Halwa Puri Nashta", "category": "Breakfast & Snacks", "portion": "2 puris + chana + halwa", "grams": 280, "calories": 680, "protein": 13.0, "carbs": 85.0, "fat": 32.0},
    {"name": "Aloo Samosa", "category": "Breakfast & Snacks", "portion": "1 piece", "grams": 85, "calories": 230, "protein": 4.0, "carbs": 28.0, "fat": 11.5},
    {"name": "Mixed Pakora", "category": "Breakfast & Snacks", "portion": "4 medium pieces", "grams": 100, "calories": 260, "protein": 5.5, "carbs": 26.0, "fat": 15.0},
    {"name": "Chana Chaat", "category": "Breakfast & Snacks", "portion": "1 bowl", "grams": 200, "calories": 240, "protein": 9.0, "carbs": 39.0, "fat": 5.5},
    {"name": "Dahi Bhalla", "category": "Breakfast & Snacks", "portion": "1 bowl", "grams": 220, "calories": 270, "protein": 9.5, "carbs": 34.0, "fat": 10.5},
    {"name": "Gol Gappay", "category": "Breakfast & Snacks", "portion": "6 pieces", "grams": 150, "calories": 210, "protein": 4.5, "carbs": 32.0, "fat": 7.0},
    {"name": "Roasted Chana", "category": "Breakfast & Snacks", "portion": "1 handful", "grams": 30, "calories": 110, "protein": 6.0, "carbs": 18.0, "fat": 1.5},

    # Dairy, Sides & Drinks
    {"name": "Plain Dahi (Yogurt)", "category": "Dairy & Sides", "portion": "1 katori", "grams": 150, "calories": 95, "protein": 5.2, "carbs": 7.0, "fat": 5.0},
    {"name": "Cucumber Mint Raita", "category": "Dairy & Sides", "portion": "1 katori", "grams": 100, "calories": 60, "protein": 3.2, "carbs": 4.5, "fat": 3.0},
    {"name": "Kachumber Salad", "category": "Dairy & Sides", "portion": "1 bowl", "grams": 120, "calories": 35, "protein": 1.5, "carbs": 7.0, "fat": 0.3},
    {"name": "Doodh Patti Chai (With Sugar)", "category": "Drinks & Sweets", "portion": "1 cup", "grams": 200, "calories": 135, "protein": 4.0, "carbs": 16.0, "fat": 6.0},
    {"name": "Doodh Patti Chai (Unsweetened)", "category": "Drinks & Sweets", "portion": "1 cup", "grams": 200, "calories": 95, "protein": 4.0, "carbs": 6.0, "fat": 6.0},
    {"name": "Green Tea / Peshawari Kahwa", "category": "Drinks & Sweets", "portion": "1 cup (1 tsp sugar)", "grams": 200, "calories": 25, "protein": 0.0, "carbs": 6.0, "fat": 0.0},
    {"name": "Sweet Lassi", "category": "Drinks & Sweets", "portion": "1 tall glass", "grams": 250, "calories": 210, "protein": 6.0, "carbs": 30.0, "fat": 7.0},
    {"name": "Namkeen (Salted) Lassi", "category": "Drinks & Sweets", "portion": "1 tall glass", "grams": 250, "calories": 115, "protein": 6.0, "carbs": 8.0, "fat": 6.5},
    {"name": "Mango Milkshake", "category": "Drinks & Sweets", "portion": "1 glass", "grams": 250, "calories": 230, "protein": 6.0, "carbs": 36.0, "fat": 7.0},
    {"name": "Kheer", "category": "Drinks & Sweets", "portion": "1 small bowl", "grams": 150, "calories": 240, "protein": 5.5, "carbs": 36.0, "fat": 8.0},
    {"name": "Gulab Jamun", "category": "Drinks & Sweets", "portion": "1 piece", "grams": 50, "calories": 175, "protein": 2.2, "carbs": 28.0, "fat": 6.5},
    {"name": "Sooji Halwa", "category": "Drinks & Sweets", "portion": "1 small bowl", "grams": 120, "calories": 290, "protein": 3.5, "carbs": 42.0, "fat": 12.0},
    {"name": "Dates (Khajoor)", "category": "Drinks & Sweets", "portion": "3 pieces", "grams": 25, "calories": 70, "protein": 0.6, "carbs": 18.5, "fat": 0.1},
]


# ---------------------------------------------------------------------------
# Database Layer (SQLite for persistent storage + safe idempotent migration)
# ---------------------------------------------------------------------------
def get_conn() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH, check_same_thread=False, timeout=15)
    conn.row_factory = sqlite3.Row
    return conn


def _ensure_columns(cur: sqlite3.Cursor, table: str, cols: Dict[str, str]) -> None:
    existing = {row[1] for row in cur.execute(f"PRAGMA table_info({table})").fetchall()}
    for col_name, col_def in cols.items():
        if col_name not in existing:
            try:
                cur.execute(f"ALTER TABLE {table} ADD COLUMN {col_name} {col_def}")
            except sqlite3.OperationalError:
                pass


def init_db() -> None:
    conn = get_conn()
    cur = conn.cursor()
    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS profile (
            id INTEGER PRIMARY KEY CHECK (id = 1),
            age INTEGER NOT NULL DEFAULT 28,
            sex TEXT NOT NULL DEFAULT 'Female',
            height_unit TEXT NOT NULL DEFAULT 'cm',
            height_cm REAL NOT NULL DEFAULT 165.0,
            weight_kg REAL NOT NULL DEFAULT 65.0,
            activity_level TEXT NOT NULL DEFAULT 'Lightly Active',
            goal TEXT NOT NULL DEFAULT 'Maintain',
            pregnant_or_breastfeeding INTEGER NOT NULL DEFAULT 0,
            theme_mode TEXT NOT NULL DEFAULT 'Light'
        )
        """
    )
    _ensure_columns(
        cur,
        "profile",
        {
            "age": "INTEGER NOT NULL DEFAULT 28",
            "sex": "TEXT NOT NULL DEFAULT 'Female'",
            "height_unit": "TEXT NOT NULL DEFAULT 'cm'",
            "height_cm": "REAL NOT NULL DEFAULT 165.0",
            "weight_kg": "REAL NOT NULL DEFAULT 65.0",
            "activity_level": "TEXT NOT NULL DEFAULT 'Lightly Active'",
            "goal": "TEXT NOT NULL DEFAULT 'Maintain'",
            "pregnant_or_breastfeeding": "INTEGER NOT NULL DEFAULT 0",
            "theme_mode": "TEXT NOT NULL DEFAULT 'Light'",
        },
    )

    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS custom_foods (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            category TEXT NOT NULL DEFAULT 'Custom',
            portion TEXT NOT NULL,
            grams REAL NOT NULL,
            calories REAL NOT NULL,
            protein REAL NOT NULL,
            carbs REAL NOT NULL,
            fat REAL NOT NULL
        )
        """
    )
    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS food_log (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            log_date TEXT NOT NULL,
            meal_type TEXT NOT NULL,
            food_name TEXT NOT NULL,
            portion_label TEXT NOT NULL,
            servings REAL NOT NULL,
            grams REAL NOT NULL,
            calories REAL NOT NULL,
            protein REAL NOT NULL,
            carbs REAL NOT NULL,
            fat REAL NOT NULL,
            created_at TEXT NOT NULL
        )
        """
    )
    cur.execute("SELECT COUNT(*) FROM profile WHERE id = 1")
    if cur.fetchone()[0] == 0:
        cur.execute("INSERT INTO profile (id) VALUES (1)")
    conn.commit()
    conn.close()


def load_profile() -> Dict[str, Any]:
    conn = get_conn()
    row = conn.execute("SELECT * FROM profile WHERE id = 1").fetchone()
    conn.close()
    merged = dict(DEFAULT_PROFILE)
    if row is not None:
        for k, v in dict(row).items():
            if v is not None:
                merged[k] = v
    if merged.get("activity_level") not in ACTIVITY_LEVELS:
        merged["activity_level"] = DEFAULT_PROFILE["activity_level"]
    if merged.get("goal") not in GOALS:
        merged["goal"] = DEFAULT_PROFILE["goal"]
    if merged.get("theme_mode") not in ("Light", "Dark"):
        merged["theme_mode"] = "Light"
    return merged


def save_profile(data: Dict[str, Any]) -> None:
    conn = get_conn()
    conn.execute(
        """
        UPDATE profile SET
            age = ?,
            sex = ?,
            height_unit = ?,
            height_cm = ?,
            weight_kg = ?,
            activity_level = ?,
            goal = ?,
            pregnant_or_breastfeeding = ?,
            theme_mode = ?
        WHERE id = 1
        """,
        (
            int(data.get("age", 28)),
            data.get("sex", "Female"),
            data.get("height_unit", "cm"),
            float(data.get("height_cm", 165.0)),
            float(data.get("weight_kg", 65.0)),
            data.get("activity_level", "Lightly Active"),
            data.get("goal", "Maintain"),
            1 if data.get("pregnant_or_breastfeeding") else 0,
            data.get("theme_mode", "Light"),
        ),
    )
    conn.commit()
    conn.close()


def load_custom_foods() -> List[Dict[str, Any]]:
    conn = get_conn()
    rows = conn.execute("SELECT * FROM custom_foods ORDER BY name ASC").fetchall()
    conn.close()
    return [dict(r) for r in rows]


def add_custom_food(food: Dict[str, Any]) -> None:
    conn = get_conn()
    conn.execute(
        """
        INSERT INTO custom_foods (name, category, portion, grams, calories, protein, carbs, fat)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            food["name"].strip(),
            food.get("category", "Custom"),
            food["portion"].strip(),
            float(food["grams"]),
            float(food["calories"]),
            float(food["protein"]),
            float(food["carbs"]),
            float(food["fat"]),
        ),
    )
    conn.commit()
    conn.close()


def delete_custom_food(food_id: int) -> None:
    conn = get_conn()
    conn.execute("DELETE FROM custom_foods WHERE id = ?", (food_id,))
    conn.commit()
    conn.close()


def add_log_entry(
    log_date: str,
    meal_type: str,
    food: Dict[str, Any],
    servings: float,
) -> None:
    conn = get_conn()
    conn.execute(
        """
        INSERT INTO food_log (
            log_date, meal_type, food_name, portion_label, servings,
            grams, calories, protein, carbs, fat, created_at
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            log_date,
            meal_type,
            food["name"],
            food["portion"],
            float(servings),
            round(float(food["grams"]) * servings, 1),
            round(float(food["calories"]) * servings, 1),
            round(float(food["protein"]) * servings, 1),
            round(float(food["carbs"]) * servings, 1),
            round(float(food["fat"]) * servings, 1),
            datetime.now().isoformat(timespec="seconds"),
        ),
    )
    conn.commit()
    conn.close()


def load_logs_for_date(log_date: str) -> List[Dict[str, Any]]:
    conn = get_conn()
    rows = conn.execute(
        "SELECT * FROM food_log WHERE log_date = ? ORDER BY id ASC",
        (log_date,),
    ).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def update_log_entry(entry_id: int, meal_type: str, new_servings: float) -> None:
    conn = get_conn()
    row = conn.execute("SELECT * FROM food_log WHERE id = ?", (entry_id,)).fetchone()
    if row and row["servings"] > 0:
        ratio = float(new_servings) / float(row["servings"])
        conn.execute(
            """
            UPDATE food_log SET
                meal_type = ?,
                servings = ?,
                grams = ?,
                calories = ?,
                protein = ?,
                carbs = ?,
                fat = ?
            WHERE id = ?
            """,
            (
                meal_type,
                float(new_servings),
                round(row["grams"] * ratio, 1),
                round(row["calories"] * ratio, 1),
                round(row["protein"] * ratio, 1),
                round(row["carbs"] * ratio, 1),
                round(row["fat"] * ratio, 1),
                entry_id,
            ),
        )
        conn.commit()
    conn.close()


def delete_log_entry(entry_id: int) -> None:
    conn = get_conn()
    conn.execute("DELETE FROM food_log WHERE id = ?", (entry_id,))
    conn.commit()
    conn.close()


def load_7_day_trend(end_date: date) -> pd.DataFrame:
    start_date = end_date - timedelta(days=6)
    conn = get_conn()
    rows = conn.execute(
        """
        SELECT log_date, SUM(calories) AS total_calories
        FROM food_log
        WHERE log_date BETWEEN ? AND ?
        GROUP BY log_date
        """,
        (start_date.isoformat(), end_date.isoformat()),
    ).fetchall()
    conn.close()

    totals = {r["log_date"]: float(r["total_calories"] or 0) for r in rows}
    data = []
    for i in range(7):
        d = start_date + timedelta(days=i)
        d_str = d.isoformat()
        data.append({"Date": d.strftime("%b %d"), "Calories": round(totals.get(d_str, 0.0))})
    return pd.DataFrame(data)


def export_all_data_json() -> str:
    conn = get_conn()
    profile = load_profile()
    custom_foods = [dict(r) for r in conn.execute("SELECT * FROM custom_foods").fetchall()]
    food_log = [dict(r) for r in conn.execute("SELECT * FROM food_log").fetchall()]
    conn.close()
    return json.dumps(
        {"profile": profile, "custom_foods": custom_foods, "food_log": food_log},
        indent=2,
    )


def import_all_data_json(raw_json: str) -> None:
    payload = json.loads(raw_json)
    conn = get_conn()
    cur = conn.cursor()
    if "profile" in payload:
        p = payload["profile"]
        cur.execute(
            """
            UPDATE profile SET
                age = ?, sex = ?, height_unit = ?, height_cm = ?,
                weight_kg = ?, activity_level = ?, goal = ?,
                pregnant_or_breastfeeding = ?, theme_mode = ?
            WHERE id = 1
            """,
            (
                int(p.get("age", 28)),
                p.get("sex", "Female"),
                p.get("height_unit", "cm"),
                float(p.get("height_cm", 165.0)),
                float(p.get("weight_kg", 65.0)),
                p.get("activity_level", "Lightly Active"),
                p.get("goal", "Maintain"),
                int(p.get("pregnant_or_breastfeeding", 0)),
                p.get("theme_mode", "Light"),
            ),
        )
    if "custom_foods" in payload:
        cur.execute("DELETE FROM custom_foods")
        for f in payload["custom_foods"]:
            cur.execute(
                """
                INSERT INTO custom_foods (name, category, portion, grams, calories, protein, carbs, fat)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    f["name"], f.get("category", "Custom"), f["portion"],
                    float(f["grams"]), float(f["calories"]),
                    float(f["protein"]), float(f["carbs"]), float(f["fat"]),
                ),
            )
    if "food_log" in payload:
        cur.execute("DELETE FROM food_log")
        for item in payload["food_log"]:
            cur.execute(
                """
                INSERT INTO food_log (
                    log_date, meal_type, food_name, portion_label, servings,
                    grams, calories, protein, carbs, fat, created_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    item["log_date"], item["meal_type"], item["food_name"],
                    item["portion_label"], float(item["servings"]),
                    float(item["grams"]), float(item["calories"]),
                    float(item["protein"]), float(item["carbs"]),
                    float(item["fat"]), item.get("created_at", ""),
                ),
            )
    conn.commit()
    conn.close()


# ---------------------------------------------------------------------------
# Mifflin-St Jeor & Safety Calculations
# ---------------------------------------------------------------------------
def calculate_daily_target(profile: Dict[str, Any]) -> Dict[str, Any]:
    age = int(profile.get("age", 28))
    sex = profile.get("sex", "Female")
    weight_kg = float(profile.get("weight_kg", 65.0))
    height_cm = float(profile.get("height_cm", 165.0))
    activity_name = profile.get("activity_level", "Lightly Active")
    goal_name = profile.get("goal", "Maintain")
    pregnant_or_bf = bool(profile.get("pregnant_or_breastfeeding", 0))

    if age < 18:
        return {
            "eligible": False,
            "reason": (
                "Calorie targets are not calculated for individuals under 18. "
                "Growing bodies have changing nutritional needs—please consult a "
                "registered dietitian or healthcare provider for personalized guidance."
            ),
        }
    if pregnant_or_bf:
        return {
            "eligible": False,
            "reason": (
                "Calorie targets are paused during pregnancy or breastfeeding. "
                "Your energy and nutrient needs are unique—please consult a "
                "registered dietitian or doctor for tailored guidance."
            ),
        }

    base = (10.0 * weight_kg) + (6.25 * height_cm) - (5.0 * age)
    sex_constant = 5.0 if sex == "Male" else -161.0
    bmr = base + sex_constant

    activity_factor, activity_desc = ACTIVITY_LEVELS[activity_name]
    tdee = bmr * activity_factor

    goal_adj, goal_desc = GOALS[goal_name]
    raw_target = tdee + goal_adj

    safe_min = SAFE_MIN_CALORIES.get(sex, 1200)
    floor_applied = raw_target < safe_min
    final_target = max(round(raw_target), safe_min)

    return {
        "eligible": True,
        "bmr": round(bmr),
        "sex_constant": int(sex_constant),
        "activity_factor": activity_factor,
        "activity_desc": activity_desc,
        "tdee": round(tdee),
        "goal_adj": goal_adj,
        "goal_desc": goal_desc,
        "raw_target": round(raw_target),
        "safe_min": safe_min,
        "floor_applied": floor_applied,
        "final_target": int(final_target),
    }


# ---------------------------------------------------------------------------
# Groq AI Helper
# ---------------------------------------------------------------------------
def get_groq_api_key() -> Optional[str]:
    try:
        if "GROQ_API_KEY" in st.secrets and st.secrets["GROQ_API_KEY"]:
            return st.secrets["GROQ_API_KEY"]
    except Exception:
        pass
    if os.environ.get("GROQ_API_KEY"):
        return os.environ["GROQ_API_KEY"]
    return st.session_state.get("user_groq_key") or None


def ask_groq_estimate_meal(api_key: str, model: str, meal_description: str) -> Dict[str, Any]:
    client = Groq(api_key=api_key)
    prompt = (
        "You are a nutrition assistant specializing in Pakistani / South Asian home-cooked meals.\n"
        f"Estimate the nutrition for this single meal/item: \"{meal_description}\"\n"
        "Respond ONLY with a valid JSON object using these exact keys:\n"
        '{"name": "short food name", "portion": "household portion description", '
        '"grams": 150, "calories": 250, "protein": 10.0, "carbs": 30.0, "fat": 9.0, '
        '"note": "brief 1-sentence explanation of the estimate"}'
    )
    resp = client.chat.completions.create(
        model=model,
        messages=[{"role": "user", "content": prompt}],
        temperature=0.2,
        max_tokens=300,
    )
    text = resp.choices[0].message.content.strip()
    match = re.search(r"\{.*\}", text, re.DOTALL)
    if not match:
        raise ValueError("Could not parse a JSON estimate from Groq response.")
    return json.loads(match.group(0))


def ask_groq_meal_ideas(
    api_key: str,
    model: str,
    remaining_kcal: int,
    protein_g: float,
    carbs_g: float,
    fat_g: float,
    goal_name: str,
) -> str:
    client = Groq(api_key=api_key)
    prompt = (
        "You are a supportive, practical Pakistani nutrition helper. "
        "Never use shaming or judgmental language.\n"
        f"The user's goal is '{goal_name}'. Today they have about {remaining_kcal} kcal remaining "
        f"(logged so far: {protein_g:.0f}g protein, {carbs_g:.0f}g carbs, {fat_g:.0f}g fat).\n"
        "Suggest 3 simple, realistic Pakistani meal or snack ideas using household portions "
        "(like roti, daal, dahi, chana, eggs, fruit, chai) that fit comfortably. "
        "Keep it brief, warm, and bulleted."
    )
    resp = client.chat.completions.create(
        model=model,
        messages=[{"role": "user", "content": prompt}],
        temperature=0.5,
        max_tokens=350,
    )
    return resp.choices[0].message.content.strip()


# ---------------------------------------------------------------------------
# Theme & Styling (Light / Dark Mode + Large Buttons)
# ---------------------------------------------------------------------------
def apply_theme(theme_mode: str) -> None:
    if theme_mode == "Dark":
        bg = "#0F172A"
        sidebar_bg = "#1E293B"
        card_bg = "#1E293B"
        text = "#F8FAFC"
        muted = "#94A3B8"
        border = "#334155"
        accent = "#10B981"
        accent_hover = "#059669"
    else:
        bg = "#F8FAFC"
        sidebar_bg = "#FFFFFF"
        card_bg = "#FFFFFF"
        text = "#0F172A"
        muted = "#475569"
        border = "#E2E8F0"
        accent = "#0D9488"
        accent_hover = "#0F766E"

    st.markdown(
        f"""
        <style>
        .stApp {{
            background-color: {bg};
            color: {text};
        }}
        section[data-testid="stSidebar"] {{
            background-color: {sidebar_bg};
            border-right: 1px solid {border};
        }}
        .stMarkdown, .stText, p, label, span, h1, h2, h3, h4 {{
            color: {text};
        }}
        .metric-card {{
            background-color: {card_bg};
            border: 1px solid {border};
            border-radius: 14px;
            padding: 18px 20px;
            margin-bottom: 12px;
        }}
        .metric-label {{
            font-size: 0.9rem;
            color: {muted};
            margin-bottom: 4px;
        }}
        .metric-value {{
            font-size: 1.75rem;
            font-weight: 700;
            color: {text};
        }}
        .metric-sub {{
            font-size: 0.85rem;
            color: {muted};
            margin-top: 4px;
        }}
        div.stButton > button {{
            min-height: 48px;
            font-size: 1.02rem;
            font-weight: 600;
            border-radius: 10px;
            padding: 0.6rem 1.2rem;
            border: 1px solid {border};
        }}
        div.stButton > button[kind="primary"] {{
            background-color: {accent};
            color: #FFFFFF;
            border: none;
        }}
        div.stButton > button[kind="primary"]:hover {{
            background-color: {accent_hover};
        }}
        </style>
        """,
        unsafe_allow_html=True,
    )


# ---------------------------------------------------------------------------
# Main App UI
# ---------------------------------------------------------------------------
def main() -> None:
    st.set_page_config(
        page_title="Desi Calorie Tracker",
        page_icon="🍲",
        layout="wide",
    )
    init_db()
    profile = load_profile()

    with st.sidebar:
        st.title("⚙️ Settings")
        current_theme = profile.get("theme_mode", "Light")
        theme_choice = st.radio(
            "Appearance",
            ["Light", "Dark"],
            index=0 if current_theme == "Light" else 1,
            horizontal=True,
        )
        if theme_choice != current_theme:
            profile["theme_mode"] = theme_choice
            save_profile(profile)
            st.rerun()

        selected_date = st.date_input("Tracking Date", value=date.today())
        selected_date_str = selected_date.isoformat()

        st.divider()
        st.subheader("🤖 Groq API Key (Optional)")
        if get_groq_api_key():
            st.success("Groq key active")
        else:
            key_input = st.text_input(
                "Enter Groq API Key",
                type="password",
                help="Free key from console.groq.com (or set in Streamlit Secrets).",
            )
            if key_input:
                st.session_state["user_groq_key"] = key_input
                st.rerun()

        st.divider()
        st.subheader("💾 Backup & Restore")
        st.download_button(
            "⬇️ Download Backup (JSON)",
            data=export_all_data_json(),
            file_name=f"calorie_backup_{date.today().isoformat()}.json",
            mime="application/json",
            width="stretch",
        )
        uploaded = st.file_uploader("Restore Backup (JSON)", type=["json"])
        if uploaded is not None:
            if st.button("Restore Uploaded Data", width="stretch"):
                try:
                    import_all_data_json(uploaded.read().decode("utf-8"))
                    st.success("Backup restored!")
                    st.rerun()
                except Exception as exc:
                    st.error(f"Could not restore file: {exc}")

    apply_theme(profile.get("theme_mode", "Light"))

    st.title("🍲 Desi Calorie & Meal Tracker")
    st.caption("Track everyday Pakistani meals in household portions with clear, transparent math.")

    target_info = calculate_daily_target(profile)
    day_logs = load_logs_for_date(selected_date_str)

    tab_dash, tab_log, tab_foods, tab_profile, tab_ai = st.tabs(
        ["📊 Dashboard", "🍽️ Food Log", "🥘 Desi Food List & Custom", "👤 Profile & Target", "✨ AI Meal Helper"]
    )

    with tab_dash:
        st.subheader(f"Summary for {selected_date.strftime('%A, %b %d, %Y')}")

        eaten_kcal = sum(item["calories"] for item in day_logs)
        eaten_p = sum(item["protein"] for item in day_logs)
        eaten_c = sum(item["carbs"] for item in day_logs)
        eaten_f = sum(item["fat"] for item in day_logs)

        if not target_info["eligible"]:
            st.warning(target_info["reason"])
            c1, c2, c3, c4 = st.columns(4)
            c1.markdown(f'<div class="metric-card"><div class="metric-label">Calories Logged</div><div class="metric-value">{eaten_kcal:.0f} kcal</div></div>', unsafe_allow_html=True)
            c2.markdown(f'<div class="metric-card"><div class="metric-label">Protein</div><div class="metric-value">{eaten_p:.1f} g</div></div>', unsafe_allow_html=True)
            c3.markdown(f'<div class="metric-card"><div class="metric-label">Carbs</div><div class="metric-value">{eaten_c:.1f} g</div></div>', unsafe_allow_html=True)
            c4.markdown(f'<div class="metric-card"><div class="metric-label">Fats</div><div class="metric-value">{eaten_f:.1f} g</div></div>', unsafe_allow_html=True)
        else:
            daily_target = target_info["final_target"]
            remaining = daily_target - eaten_kcal
            progress_ratio = min(eaten_kcal / daily_target, 1.0) if daily_target > 0 else 0.0

            if remaining >= 0:
                rem_label = "Remaining Today"
                rem_display = f"{remaining:.0f} kcal"
                rem_sub = "Room left for today's meals"
            else:
                rem_label = "Above Target"
                rem_display = f"+{abs(remaining):.0f} kcal"
                rem_sub = "Logged above daily estimate—every day is just helpful data"

            c1, c2, c3 = st.columns(3)
            c1.markdown(
                f'<div class="metric-card"><div class="metric-label">Calories Eaten</div>'
                f'<div class="metric-value">{eaten_kcal:.0f} kcal</div>'
                f'<div class="metric-sub">of {daily_target:,} kcal target</div></div>',
                unsafe_allow_html=True,
            )
            c2.markdown(
                f'<div class="metric-card"><div class="metric-label">{rem_label}</div>'
                f'<div class="metric-value">{rem_display}</div>'
                f'<div class="metric-sub">{rem_sub}</div></div>',
                unsafe_allow_html=True,
            )
            c3.markdown(
                f'<div class="metric-card"><div class="metric-label">Goal</div>'
                f'<div class="metric-value">{profile.get("goal", "Maintain")}</div>'
                f'<div class="metric-sub">{target_info["goal_desc"]}</div></div>',
                unsafe_allow_html=True,
            )

            st.progress(progress_ratio)

            st.subheader("Macros Breakdown")
            m1, m2, m3 = st.columns(3)
            m1.markdown(f'<div class="metric-card"><div class="metric-label">Protein</div><div class="metric-value">{eaten_p:.1f} g</div><div class="metric-sub">{eaten_p * 4:.0f} kcal</div></div>', unsafe_allow_html=True)
            m2.markdown(f'<div class="metric-card"><div class="metric-label">Carbohydrates</div><div class="metric-value">{eaten_c:.1f} g</div><div class="metric-sub">{eaten_c * 4:.0f} kcal</div></div>', unsafe_allow_html=True)
            m3.markdown(f'<div class="metric-card"><div class="metric-label">Fats</div><div class="metric-value">{eaten_f:.1f} g</div><div class="metric-sub">{eaten_f * 9:.0f} kcal</div></div>', unsafe_allow_html=True)

        st.subheader("📈 7-Day Calorie Trend")
        trend_df = load_7_day_trend(selected_date)
        st.bar_chart(trend_df.set_index("Date")["Calories"])

    with tab_log:
        st.subheader(f"Add Food for {selected_date.strftime('%b %d, %Y')}")
        custom_foods = load_custom_foods()
        all_foods = DEFAULT_DESI_FOODS + [dict(f, is_custom=True) for f in custom_foods]

        categories = ["All"] + sorted(list({f["category"] for f in all_foods}))
        col_cat, col_meal = st.columns(2)
        with col_cat:
            chosen_cat = st.selectbox("Filter by Category", categories)
        with col_meal:
            chosen_meal = st.selectbox("Meal", MEAL_TYPES)

        filtered_foods = [
            f for f in all_foods if chosen_cat == "All" or f["category"] == chosen_cat
        ]
        food_labels = [
            f"{f['name']} — {f['portion']} ({f['calories']:.0f} kcal)" for f in filtered_foods
        ]

        col_food, col_srv = st.columns([3, 1])
        with col_food:
            selected_idx = st.selectbox(
                "Choose Food",
                range(len(filtered_foods)),
                format_func=lambda i: food_labels[i],
            )
        with col_srv:
            servings = st.number_input("Portions", min_value=0.25, max_value=20.0, value=1.0, step=0.25)

        chosen_food = filtered_foods[selected_idx]
        st.caption(
            f"Preview for {servings:g} × {chosen_food['portion']}: "
            f"**{chosen_food['calories'] * servings:.0f} kcal** | "
            f"Protein: {chosen_food['protein'] * servings:.1f}g | "
            f"Carbs: {chosen_food['carbs'] * servings:.1f}g | "
            f"Fat: {chosen_food['fat'] * servings:.1f}g | "
            f"Weight: {chosen_food['grams'] * servings:.0f}g"
        )

        if st.button("➕ Add to Food Log", type="primary", width="stretch"):
            add_log_entry(selected_date_str, chosen_meal, chosen_food, servings)
            st.success(f"Added {chosen_food['name']} to {chosen_meal}.")
            st.rerun()

        st.divider()
        st.subheader("Logged Meals")
        if not day_logs:
            st.info("No meals logged for this date yet. Add your first item above!")
        else:
            for meal in MEAL_TYPES:
                meal_items = [x for x in day_logs if x["meal_type"] == meal]
                meal_kcal = sum(x["calories"] for x in meal_items)
                with st.expander(f"{meal} — {meal_kcal:.0f} kcal ({len(meal_items)} items)", expanded=True):
                    if not meal_items:
                        st.caption("Nothing logged here yet.")
                    for entry in meal_items:
                        c_info, c_edit_meal, c_edit_srv, c_save, c_del = st.columns([3, 1.4, 1.1, 1, 1])
                        with c_info:
                            st.markdown(
                                f"**{entry['food_name']}** ({entry['servings']:g} × {entry['portion_label']})\n\n"
                                f"{entry['calories']:.0f} kcal · P {entry['protein']:.1f}g · "
                                f"C {entry['carbs']:.1f}g · F {entry['fat']:.1f}g"
                            )
                        with c_edit_meal:
                            new_meal = st.selectbox(
                                "Meal",
                                MEAL_TYPES,
                                index=MEAL_TYPES.index(entry["meal_type"]),
                                key=f"meal_{entry['id']}",
                                label_visibility="collapsed",
                            )
                        with c_edit_srv:
                            new_srv = st.number_input(
                                "Qty",
                                min_value=0.25,
                                max_value=20.0,
                                value=float(entry["servings"]),
                                step=0.25,
                                key=f"srv_{entry['id']}",
                                label_visibility="collapsed",
                            )
                        with c_save:
                            if st.button("Save", key=f"save_{entry['id']}", width="stretch"):
                                update_log_entry(entry["id"], new_meal, new_srv)
                                st.rerun()
                        with c_del:
                            if st.button("Delete", key=f"del_{entry['id']}", width="stretch"):
                                delete_log_entry(entry["id"])
                                st.rerun()

    with tab_foods:
        st.subheader("➕ Add a Custom Food")
        with st.form("custom_food_form", clear_on_submit=True):
            cf1, cf2 = st.columns(2)
            c_name = cf1.text_input("Food Name (e.g., Homemade Daal Chawal)")
            c_portion = cf2.text_input("Household Portion (e.g., 1 medium bowl)")

            cf3, cf4, cf5, cf6, cf7 = st.columns(5)
            c_grams = cf3.number_input("Grams", min_value=1.0, value=150.0, step=10.0)
            c_kcal = cf4.number_input("Calories", min_value=0.0, value=220.0, step=10.0)
            c_prot = cf5.number_input("Protein (g)", min_value=0.0, value=8.0, step=0.5)
            c_carbs = cf6.number_input("Carbs (g)", min_value=0.0, value=30.0, step=0.5)
            c_fat = cf7.number_input("Fat (g)", min_value=0.0, value=7.0, step=0.5)

            submitted = st.form_submit_button("Save Custom Food", type="primary", width="stretch")
            if submitted:
                if not c_name.strip() or not c_portion.strip():
                    st.error("Please enter both a food name and a portion label.")
                else:
                    add_custom_food(
                        {
                            "name": c_name,
                            "category": "Custom",
                            "portion": c_portion,
                            "grams": c_grams,
                            "calories": c_kcal,
                            "protein": c_prot,
                            "carbs": c_carbs,
                            "fat": c_fat,
                        }
                    )
                    st.success(f"Saved '{c_name}' to your food list!")
                    st.rerun()

        custom_foods = load_custom_foods()
        if custom_foods:
            st.subheader("Your Custom Foods")
            for cf in custom_foods:
                col_a, col_b = st.columns([5, 1])
                col_a.write(
                    f"**{cf['name']}** — {cf['portion']} ({cf['grams']:.0f}g) · "
                    f"{cf['calories']:.0f} kcal (P {cf['protein']}g / C {cf['carbs']}g / F {cf['fat']}g)"
                )
                if col_b.button("Remove", key=f"rm_cf_{cf['id']}", width="stretch"):
                    delete_custom_food(cf["id"])
                    st.rerun()

        st.divider()
        st.subheader(f"Built-in Desi Food Database ({len(DEFAULT_DESI_FOODS)} items)")
        search_q = st.text_input("Search foods (e.g., roti, daal, biryani, chai)")
        db_df = pd.DataFrame(DEFAULT_DESI_FOODS)
        if search_q.strip():
            db_df = db_df[db_df["name"].str.contains(search_q.strip(), case=False, na=False)]
        st.dataframe(db_df, width="stretch", hide_index=True)

    with tab_profile:
        st.subheader("Your Profile")
        p_col1, p_col2 = st.columns(2)

        with p_col1:
            age_val = st.number_input("Age (years)", min_value=10, max_value=110, value=int(profile.get("age", 28)))
            sex_val = st.radio("Sex", ["Female", "Male"], index=0 if profile.get("sex", "Female") == "Female" else 1, horizontal=True)
            weight_val = st.number_input("Weight (kg)", min_value=25.0, max_value=250.0, value=float(profile.get("weight_kg", 65.0)), step=0.5)

        with p_col2:
            h_unit = st.radio("Height Unit", ["cm", "ft / in"], index=0 if profile.get("height_unit", "cm") == "cm" else 1, horizontal=True)
            if h_unit == "cm":
                height_cm_val = st.number_input("Height (cm)", min_value=100.0, max_value=240.0, value=float(profile.get("height_cm", 165.0)), step=0.5)
            else:
                total_inches = float(profile.get("height_cm", 165.0)) / 2.54
                default_ft = int(total_inches // 12)
                default_in = round(total_inches % 12, 1)
                if default_in >= 12:
                    default_ft += 1
                    default_in = 0.0
                ft_c, in_c = st.columns(2)
                ft_val = ft_c.number_input("Feet", min_value=3, max_value=7, value=max(3, min(7, default_ft)))
                in_val = in_c.number_input("Inches", min_value=0.0, max_value=11.9, value=float(default_in), step=0.5)
                height_cm_val = round(((ft_val * 12) + in_val) * 2.54, 1)
                st.caption(f"Converted height: **{height_cm_val} cm**")

            act_names = list(ACTIVITY_LEVELS.keys())
            act_val = st.selectbox(
                "Activity Level",
                act_names,
                index=act_names.index(profile.get("activity_level", "Lightly Active")),
                format_func=lambda x: f"{x} (×{ACTIVITY_LEVELS[x][0]}) — {ACTIVITY_LEVELS[x][1]}",
            )
            goal_names = list(GOALS.keys())
            goal_val = st.selectbox(
                "Goal",
                goal_names,
                index=goal_names.index(profile.get("goal", "Maintain")),
                format_func=lambda x: f"{x} — {GOALS[x][1]}",
            )

        preg_val = st.checkbox(
            "Currently pregnant or breastfeeding",
            value=bool(profile.get("pregnant_or_breastfeeding", 0)),
        )

        if st.button("💾 Save Profile & Update Target", type="primary", width="stretch"):
            updated = {
                "age": age_val,
                "sex": sex_val,
                "height_unit": h_unit,
                "height_cm": height_cm_val,
                "weight_kg": weight_val,
                "activity_level": act_val,
                "goal": goal_val,
                "pregnant_or_breastfeeding": preg_val,
                "theme_mode": profile.get("theme_mode", "Light"),
            }
            save_profile(updated)
            st.success("Profile saved!")
            st.rerun()

        st.divider()
        st.subheader("📐 How Your Daily Target Is Calculated")
        if not target_info["eligible"]:
            st.warning(target_info["reason"])
        else:
            sign = "+" if target_info["sex_constant"] >= 0 else "-"
            const_abs = abs(target_info["sex_constant"])
            adj = target_info["goal_adj"]
            adj_text = f"+ {adj}" if adj >= 0 else f"- {abs(adj)}"

            st.markdown(
                f"""
1. **Basal Metabolic Rate (Mifflin-St Jeor Equation)**
   - Formula: `(10 × weight_kg) + (6.25 × height_cm) - (5 × age) {sign} {const_abs}`
   - Your numbers: `(10 × {profile.get('weight_kg', 65.0):.1f}) + (6.25 × {profile.get('height_cm', 165.0):.1f}) - (5 × {profile.get('age', 28)}) {sign} {const_abs}` = **`{target_info['bmr']:,} kcal/day`**

2. **Total Daily Energy Expenditure (TDEE)**
   - Activity Factor ({profile.get('activity_level', 'Lightly Active')}): `× {target_info['activity_factor']}`
   - Calculation: `{target_info['bmr']:,} × {target_info['activity_factor']}` = **`{target_info['tdee']:,} kcal/day`**

3. **Goal Adjustment ({profile.get('goal', 'Maintain')})**
   - Calculation: `{target_info['tdee']:,} {adj_text}` = **`{target_info['raw_target']:,} kcal/day`**
                """
            )
            if target_info["floor_applied"]:
                st.info(
                    f"Safety minimum applied: To support basic nutritional needs, your daily target "
                    f"is set to the safe minimum of **{target_info['safe_min']:,} kcal/day** "
                    f"(rather than {target_info['raw_target']:,} kcal/day)."
                )
            else:
                st.success(f"**Final Daily Target: {target_info['final_target']:,} kcal/day**")

    with tab_ai:
        st.subheader("✨ AI Meal Helper (Powered by Free Groq Models)")
        api_key = get_groq_api_key()
        selected_model = st.selectbox("Groq Model", GROQ_MODELS, index=0)

        if not api_key:
            st.info(
                "Add your free Groq API key in the sidebar (or in Streamlit Secrets as `GROQ_API_KEY`) "
                "to estimate homemade Desi dishes and get gentle meal suggestions."
            )
        else:
            st.markdown("### 1. Estimate a Homemade Desi Meal")
            meal_desc = st.text_input(
                "Describe your meal in household portions",
                placeholder="e.g., 1 plate chicken karahi with 2 medium rotis and 1 katori raita",
            )
            ai_meal_slot = st.selectbox("Log to Meal", MEAL_TYPES, key="ai_meal_slot")

            if st.button("🔍 Estimate with Groq", type="primary", width="stretch"):
                if not meal_desc.strip():
                    st.warning("Please type a meal description first.")
                else:
                    with st.spinner("Estimating nutrition..."):
                        try:
                            est = ask_groq_estimate_meal(api_key, selected_model, meal_desc.strip())
                            st.session_state["last_groq_est"] = est
                        except Exception as exc:
                            st.error(f"Groq request failed: {exc}")

            if "last_groq_est" in st.session_state:
                est = st.session_state["last_groq_est"]
                st.markdown(
                    f"**{est['name']}** ({est['portion']}, ~{est['grams']}g)  \n"
                    f"**{est['calories']} kcal** · Protein: {est['protein']}g · "
                    f"Carbs: {est['carbs']}g · Fat: {est['fat']}g  \n"
                    f"*{est.get('note', '')}*"
                )
                b1, b2 = st.columns(2)
                if b1.button("➕ Add Estimate to Today's Log", width="stretch"):
                    add_log_entry(selected_date_str, ai_meal_slot, est, 1.0)
                    st.success(f"Added {est['name']} to {ai_meal_slot}!")
                    st.rerun()
                if b2.button("💾 Save Estimate to Custom Foods", width="stretch"):
                    add_custom_food(est)
                    st.success(f"Saved {est['name']} to Custom Foods!")

            st.divider()
            st.markdown("### 2. Gentle Meal & Snack Ideas")
            if not target_info["eligible"]:
                st.info("Meal target suggestions are paused when no calorie target is set.")
            else:
                eaten_kcal = sum(item["calories"] for item in day_logs)
                rem_kcal = max(0, round(target_info["final_target"] - eaten_kcal))
                p_g = sum(item["protein"] for item in day_logs)
                c_g = sum(item["carbs"] for item in day_logs)
                f_g = sum(item["fat"] for item in day_logs)

                if st.button("💡 Suggest Desi Meal Ideas", width="stretch"):
                    with st.spinner("Thinking of balanced options..."):
                        try:
                            ideas = ask_groq_meal_ideas(
                                api_key, selected_model, rem_kcal, p_g, c_g, f_g, profile.get("goal", "Maintain")
                            )
                            st.markdown(ideas)
                        except Exception as exc:
                            st.error(f"Groq request failed: {exc}")


if __name__ == "__main__":
    main()