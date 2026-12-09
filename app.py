import os
import sqlite3
from datetime import date, timedelta

import pandas as pd
import streamlit as st

try:
    from groq import Groq
except ImportError:
    Groq = None


# -------------------- App setup --------------------
st.set_page_config(
    page_title="Pakistani Calorie Tracker",
    page_icon="🥗",
    layout="wide",
    initial_sidebar_state="expanded",
)

DB_PATH = os.getenv("CALORIE_DB_PATH", "calorie_tracker.db")


def get_connection():
    conn = sqlite3.connect(DB_PATH, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn


def initialize_database():
    with get_connection() as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS profile (
                id INTEGER PRIMARY KEY CHECK (id = 1),
                age INTEGER NOT NULL,
                sex TEXT NOT NULL,
                height_cm REAL NOT NULL,
                weight_kg REAL NOT NULL,
                activity TEXT NOT NULL,
                goal TEXT NOT NULL,
                pregnancy_or_breastfeeding INTEGER NOT NULL DEFAULT 0
            )
        """)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS foods (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL UNIQUE,
                portion TEXT NOT NULL,
                grams REAL NOT NULL,
                calories REAL NOT NULL,
                protein REAL NOT NULL,
                carbs REAL NOT NULL,
                fat REAL NOT NULL,
                is_custom INTEGER NOT NULL DEFAULT 0
            )
        """)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS food_log (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                log_date TEXT NOT NULL,
                meal TEXT NOT NULL,
                food_id INTEGER,
                food_name TEXT NOT NULL,
                portion TEXT NOT NULL,
                quantity REAL NOT NULL,
                grams REAL NOT NULL,
                calories REAL NOT NULL,
                protein REAL NOT NULL,
                carbs REAL NOT NULL,
                fat REAL NOT NULL
            )
        """)
        conn.commit()


# Values are approximate reference estimates per listed household portion.
# Actual nutrition varies with recipe, oil/ghee, size and ingredients.
FOOD_DATA = [
    ("Whole-wheat roti", "1 medium roti", 40, 110, 3.5, 22, 1.0),
    ("Chapati (small)", "1 small chapati", 30, 82, 2.6, 16.5, 0.7),
    ("Tandoori roti", "1 medium", 70, 190, 6.0, 38, 1.5),
    ("Plain paratha", "1 medium", 80, 260, 5.0, 34, 11.0),
    ("Aloo paratha", "1 medium", 150, 330, 7.0, 48, 12.0),
    ("Puri", "1 medium", 35, 120, 2.5, 15, 5.5),
    ("Naan", "1 medium", 100, 290, 8.0, 55, 4.0),
    ("Boiled white rice", "1 cup cooked", 158, 205, 4.3, 45, 0.4),
    ("Brown rice", "1 cup cooked", 195, 216, 5.0, 45, 1.8),
    ("Chicken biryani", "1 katori", 250, 390, 18, 48, 14),
    ("Beef biryani", "1 katori", 250, 430, 17, 50, 18),
    ("Chicken pulao", "1 katori", 230, 330, 15, 45, 9),
    ("Plain khichdi", "1 katori", 220, 230, 8, 42, 3),
    ("Daal chawal", "1 plate", 350, 390, 14, 68, 7),
    ("Masoor daal", "1 katori", 180, 190, 12, 30, 3),
    ("Moong daal", "1 katori", 180, 175, 12, 28, 2.5),
    ("Chana daal", "1 katori", 180, 220, 12, 32, 5),
    ("Daal mash", "1 katori", 180, 240, 13, 30, 7),
    ("Chicken salan", "1 katori", 180, 260, 22, 8, 15),
    ("Chicken karahi", "1 serving", 200, 340, 30, 8, 21),
    ("Chicken tikka", "1 piece", 100, 165, 25, 2, 6),
    ("Chicken seekh kebab", "1 kebab", 60, 130, 12, 3, 7),
    ("Beef seekh kebab", "1 kebab", 60, 165, 11, 2, 12),
    ("Beef qeema", "1 katori", 170, 300, 22, 8, 19),
    ("Aloo gosht", "1 katori", 220, 310, 19, 20, 16),
    ("Palak paneer", "1 katori", 180, 240, 11, 12, 16),
    ("Bhindi masala", "1 katori", 160, 150, 4, 14, 9),
    ("Aloo gobi", "1 katori", 180, 170, 4, 25, 6),
    ("Mixed vegetable salan", "1 katori", 180, 160, 4, 20, 7),
    ("Chana masala", "1 katori", 180, 260, 12, 38, 7),
    ("Rajma", "1 katori", 180, 230, 13, 35, 4),
    ("Haleem", "1 katori", 250, 320, 20, 35, 11),
    ("Nihari", "1 katori", 250, 360, 24, 12, 24),
    ("Payay", "1 bowl", 250, 300, 20, 8, 20),
    ("Plain dahi", "1/2 cup", 120, 73, 4.2, 5.6, 3.9),
    ("Raita", "1/2 cup", 120, 65, 3.5, 6, 2.5),
    ("Lassi (sweet)", "1 glass", 250, 210, 7, 32, 6),
    ("Milk (whole)", "1 glass", 250, 153, 8, 12, 8),
    ("Milk (low-fat)", "1 glass", 250, 110, 8.5, 12, 2.5),
    ("Chai with milk and sugar", "1 cup", 150, 90, 3, 12, 3),
    ("Black tea, no sugar", "1 cup", 150, 2, 0, 0.5, 0),
    ("Boiled egg", "1 large egg", 50, 78, 6.3, 0.6, 5.3),
    ("Omelette (1 egg)", "1 serving", 70, 120, 7, 1, 9),
    ("Chicken egg sandwich", "1 sandwich", 150, 300, 15, 32, 12),
    ("Samosa (vegetable)", "1 medium", 60, 160, 3, 18, 9),
    ("Pakora", "3 pieces", 75, 190, 5, 22, 10),
    ("Chicken roll", "1 roll", 180, 380, 20, 42, 15),
    ("Seekh kebab roll", "1 roll", 200, 420, 19, 45, 18),
    ("Fruit chaat", "1 bowl", 200, 130, 2, 32, 0.5),
    ("Banana", "1 medium", 118, 105, 1.3, 27, 0.4),
    ("Apple", "1 medium", 182, 95, 0.5, 25, 0.3),
    ("Mango", "1 medium", 200, 120, 1.6, 30, 0.8),
]
# Replace the final placeholder with a standard, usable portion.
FOOD_DATA[-1] = ("Dates", "2 medium dates", 48, 133, 1.1, 36, 0.1)
FOOD_DATA += [
    ("Almonds", "10 almonds", 12, 69, 2.5, 2.6, 6),
    ("Peanuts", "1 small handful", 30, 170, 7.5, 5, 14),
    ("Roasted chana", "1 small handful", 30, 120, 6, 18, 2),
    ("Gulab jamun", "1 piece", 50, 150, 3, 25, 5),
    ("Kheer", "1/2 cup", 120, 160, 4, 25, 5),
    ("Jalebi", "2 small pieces", 50, 190, 2, 32, 7),
    ("Suji halwa", "1/2 cup", 120, 260, 4, 38, 11),
    ("Paratha with egg", "1 serving", 150, 390, 13, 38, 21),
    ("Grilled fish", "1 fillet", 120, 160, 26, 0, 5),
    ("Fried fish", "1 piece", 100, 220, 20, 8, 12),
    ("Cucumber salad", "1 bowl", 150, 35, 1.5, 7, 0.3),
    ("Pakistani salad", "1 bowl", 180, 65, 2, 13, 1),
    ("Corn on the cob", "1 medium", 100, 96, 3.4, 21, 1.5),
    ("Boiled potato", "1 medium", 150, 130, 3, 30, 0.2),
    ("Chicken soup", "1 bowl", 250, 100, 10, 8, 3),
    ("Mutton karahi", "1 serving", 200, 390, 27, 7, 28),
    ("Beef stew", "1 katori", 200, 290, 22, 10, 17),
    ("Plain oats porridge", "1 bowl", 240, 160, 6, 27, 3),
]


def seed_foods():
    with get_connection() as conn:
        count = conn.execute("SELECT COUNT(*) FROM foods").fetchone()[0]
        if count == 0:
            conn.executemany("""
                INSERT INTO foods
                (name, portion, grams, calories, protein, carbs, fat, is_custom)
                VALUES (?, ?, ?, ?, ?, ?, ?, 0)
            """, FOOD_DATA)
            conn.commit()


def get_profile():
    with get_connection() as conn:
        return conn.execute("SELECT * FROM profile WHERE id=1").fetchone()


def save_profile(age, sex, height_cm, weight_kg, activity, goal, special):
    with get_connection() as conn:
        conn.execute("""
            INSERT INTO profile
            (id, age, sex, height_cm, weight_kg, activity, goal, pregnancy_or_breastfeeding)
            VALUES (1, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(id) DO UPDATE SET
            age=excluded.age, sex=excluded.sex, height_cm=excluded.height_cm,
            weight_kg=excluded.weight_kg, activity=excluded.activity,
            goal=excluded.goal,
            pregnancy_or_breastfeeding=excluded.pregnancy_or_breastfeeding
        """, (age, sex, height_cm, weight_kg, activity, goal, int(special)))
        conn.commit()


def get_foods():
    with get_connection() as conn:
        return pd.read_sql_query("SELECT * FROM foods ORDER BY is_custom, name", conn)


def get_food(food_id):
    with get_connection() as conn:
        return conn.execute("SELECT * FROM foods WHERE id=?", (food_id,)).fetchone()


def add_custom_food(name, portion, grams, calories, protein, carbs, fat):
    with get_connection() as conn:
        conn.execute("""
            INSERT INTO foods (name, portion, grams, calories, protein, carbs, fat, is_custom)
            VALUES (?, ?, ?, ?, ?, ?, ?, 1)
        """, (name.strip(), portion.strip(), grams, calories, protein, carbs, fat))
        conn.commit()


def add_log(log_date, meal, food, quantity):
    scale = float(quantity)
    with get_connection() as conn:
        conn.execute("""
            INSERT INTO food_log
            (log_date, meal, food_id, food_name, portion, quantity, grams,
             calories, protein, carbs, fat)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            log_date.isoformat(), meal, food["id"], food["name"], food["portion"],
            scale, food["grams"] * scale, food["calories"] * scale,
            food["protein"] * scale, food["carbs"] * scale, food["fat"] * scale
        ))
        conn.commit()


def update_log(log_id, log_date, meal, food, quantity):
    scale = float(quantity)
    with get_connection() as conn:
        conn.execute("""
            UPDATE food_log SET log_date=?, meal=?, food_id=?, food_name=?,
            portion=?, quantity=?, grams=?, calories=?, protein=?, carbs=?, fat=?
            WHERE id=?
        """, (
            log_date.isoformat(), meal, food["id"], food["name"], food["portion"],
            scale, food["grams"] * scale, food["calories"] * scale,
            food["protein"] * scale, food["carbs"] * scale, food["fat"] * scale,
            log_id
        ))
        conn.commit()


def delete_log(log_id):
    with get_connection() as conn:
        conn.execute("DELETE FROM food_log WHERE id=?", (log_id,))
        conn.commit()


def logs_for_day(day):
    with get_connection() as conn:
        return pd.read_sql_query(
            "SELECT * FROM food_log WHERE log_date=? ORDER BY id DESC",
            conn, params=(day.isoformat(),)
        )


def logs_for_range(start, end):
    with get_connection() as conn:
        return pd.read_sql_query("""
            SELECT log_date, SUM(calories) AS calories,
            SUM(protein) AS protein, SUM(carbs) AS carbs, SUM(fat) AS fat
            FROM food_log WHERE log_date BETWEEN ? AND ?
            GROUP BY log_date ORDER BY log_date
        """, conn, params=(start.isoformat(), end.isoformat()))


ACTIVITY_FACTORS = {
    "Sedentary (little or no exercise)": 1.2,
    "Lightly active (1–3 days/week)": 1.375,
    "Moderately active (3–5 days/week)": 1.55,
    "Very active (6–7 days/week)": 1.725,
    "Extra active (physical job or intense training)": 1.9,
}


def calorie_calculation(profile):
    if not profile or profile["age"] < 18 or profile["pregnancy_or_breastfeeding"]:
        return None
    w, h, a = profile["weight_kg"], profile["height_cm"], profile["age"]
    if profile["sex"] == "Male":
        bmr = 10 * w + 6.25 * h - 5 * a + 5
    else:
        bmr = 10 * w + 6.25 * h - 5 * a - 161
    factor = ACTIVITY_FACTORS[profile["activity"]]
    maintenance = bmr * factor
    adjustment = {"Maintain": 0, "Gradual loss": -300, "Gradual gain": 200}[profile["goal"]]
    safe_floor = 1500 if profile["sex"] == "Male" else 1200
    target = max(maintenance + adjustment, safe_floor)
    return {
        "bmr": round(bmr), "factor": factor,
        "maintenance": round(maintenance), "adjustment": adjustment,
        "floor": safe_floor, "target": round(target),
    }


def groq_explanation(prompt):
    api_key = st.secrets.get("GROQ_API_KEY", os.getenv("GROQ_API_KEY", ""))
    if not api_key or Groq is None:
        return "AI explanation is optional. Add GROQ_API_KEY in Streamlit Secrets to enable it."
    try:
        client = Groq(api_key=api_key)
        response = client.chat.completions.create(
            model="llama-3.3-70b-versatile",
            messages=[
                {"role": "system", "content":
                 "You are a careful nutrition education assistant. Give brief, non-judgmental "
                 "general information. Do not diagnose, prescribe diets, invent precise nutrition "
                 "values, or override the app's calculations. Encourage a registered dietitian "
                 "for individual medical needs."},
                {"role": "user", "content": prompt},
            ],
            temperature=0.3,
            max_tokens=250,
        )
        return response.choices[0].message.content
    except Exception as exc:
        return f"AI service is unavailable right now. Tracker calculations still work. ({exc})"


initialize_database()
seed_foods()

# -------------------- Styling --------------------
st.sidebar.title("🥗 Calorie Tracker")
theme = st.sidebar.radio("Appearance", ["Light", "Dark"], horizontal=True)
if theme == "Dark":
    st.markdown("""
    <style>
    .stApp {background:#111827;color:#f9fafb}
    [data-testid="stSidebar"] {background:#1f2937}
    div[data-testid="stMetric"] {background:#1f2937;padding:16px;border-radius:12px}
    .stButton>button, .stFormSubmitButton>button {min-height:46px;border-radius:10px;font-weight:600}
    </style>
    """, unsafe_allow_html=True)
else:
    st.markdown("""
    <style>
    .stApp {background:#f7fafc}
    div[data-testid="stMetric"] {background:#ffffff;padding:16px;border-radius:12px;border:1px solid #e5e7eb}
    .stButton>button, .stFormSubmitButton>button {min-height:46px;border-radius:10px;font-weight:600}
    </style>
    """, unsafe_allow_html=True)

st.title("🥗 Pakistani Food Calorie Tracker")
st.caption("A simple food diary for adults. Nutrition values are estimates and depend on recipe and serving size.")

profile = get_profile()
tabs = st.tabs(["📊 Dashboard", "🍽️ Food diary", "👤 Profile & target", "➕ Custom foods", "🤖 Food guide"])

# -------------------- Profile and target --------------------
with tabs[2]:
    st.subheader("Your profile")
    st.info("This tracker is intended for adults. It does not set a calorie target for anyone under 18, during pregnancy, or while breastfeeding.")
    with st.form("profile_form"):
        c1, c2 = st.columns(2)
        with c1:
            age = st.number_input("Age (years)", min_value=1, max_value=110,
                                  value=int(profile["age"]) if profile else 30)
            sex = st.selectbox("Sex used for the equation", ["Female", "Male"],
                               index=(["Female", "Male"].index(profile["sex"]) if profile else 0))
            height_unit = st.radio("Height unit", ["cm", "ft / in"], horizontal=True)
            if height_unit == "cm":
                default_cm = float(profile["height_cm"]) if profile else 165.0
                height_cm = st.number_input("Height (cm)", min_value=80.0, max_value=250.0,
                                            value=default_cm, step=0.5)
            else:
                current_cm = float(profile["height_cm"]) if profile else 165.0
                total_inches = current_cm / 2.54
                feet_default = int(total_inches // 12)
                inches_default = round(total_inches - feet_default * 12, 1)
                feet = st.number_input("Feet", min_value=3, max_value=8, value=feet_default)
                inches = st.number_input("Inches", min_value=0.0, max_value=11.9,
                                          value=inches_default, step=0.1)
                height_cm = (feet * 12 + inches) * 2.54
            weight = st.number_input("Weight (kg)", min_value=20.0, max_value=350.0,
                                     value=float(profile["weight_kg"]) if profile else 70.0,
                                     step=0.1)
        with c2:
            activity_options = list(ACTIVITY_FACTORS.keys())
            activity = st.selectbox(
                "Activity level", activity_options,
                index=activity_options.index(profile["activity"]) if profile else 0
            )
            goal_options = ["Maintain", "Gradual loss", "Gradual gain"]
            goal = st.selectbox(
                "Your goal", goal_options,
                index=goal_options.index(profile["goal"]) if profile else 0
            )
            special = st.checkbox(
                "I am pregnant or breastfeeding",
                value=bool(profile["pregnancy_or_breastfeeding"]) if profile else False
            )
        submitted = st.form_submit_button("Save profile and calculate target", use_container_width=True)
        if submitted:
            save_profile(int(age), sex, float(height_cm), float(weight), activity, goal, special)
            st.success("Profile saved.")
            st.rerun()

    profile = get_profile()
    result = calorie_calculation(profile)
    if profile:
        if profile["age"] < 18:
            st.warning("No calorie target is provided because this tracker is for adults aged 18 and over. Please speak with a qualified healthcare professional.")
        elif profile["pregnancy_or_breastfeeding"]:
            st.warning("No calorie target is provided during pregnancy or breastfeeding. Please consult a registered dietitian or healthcare professional.")
        elif result:
            st.markdown("#### Your daily calorie estimate")
            st.metric("Daily target", f'{result["target"]:,} kcal')
            st.write(f'**BMR:** {result["bmr"]:,} kcal/day')
            st.write(f'**Activity factor:** {result["factor"]}')
            st.write(f'**Estimated maintenance:** {result["maintenance"]:,} kcal/day')
            st.write(f'**Goal adjustment:** {result["adjustment"]:+,} kcal/day')
            st.write(f'**Minimum target safeguard:** {result["floor"]:,} kcal/day')
            st.caption(
                f'Target = max(maintenance + goal adjustment, {result["floor"]}). '
                "The safeguard is a conservative app rule, not an individualized medical prescription."
            )
    else:
        st.info("Complete your profile to calculate a daily estimate.")

# -------------------- Food diary --------------------
with tabs[1]:
    st.subheader("Food diary")
    selected_day = st.date_input("Diary date", value=date.today(), key="diary_date")
    foods_df = get_foods()
    food_names = foods_df["name"].tolist()
    meal_options = ["Breakfast", "Lunch", "Dinner", "Snacks"]
    left, right = st.columns([1, 1])
    with left:
        st.markdown("#### Add food")
        with st.form("add_food_form", clear_on_submit=True):
            meal = st.selectbox("Meal", meal_options)
            food_name = st.selectbox("Food", food_names)
            selected_food = foods_df.loc[foods_df["name"] == food_name].iloc[0]
            st.caption(f'1 portion = {selected_food["portion"]} ({selected_food["grams"]:g} g)')
            quantity = st.number_input("Number of portions", min_value=0.25, max_value=20.0,
                                        value=1.0, step=0.25)
            add_button = st.form_submit_button("Add to diary", use_container_width=True)
            if add_button:
                add_log(selected_day, meal, get_food(int(selected_food["id"])), quantity)
                st.success("Food added.")
                st.rerun()
    with right:
        st.markdown("#### Edit or delete an entry")
        day_logs = logs_for_day(selected_day)
        if day_logs.empty:
            st.caption("There are no entries to edit for this date.")
        else:
            entry_options = {
                f'{r["meal"]}: {r["food_name"]} × {r["quantity"]:g} (#{r["id"]})': int(r["id"])
                for _, r in day_logs.iterrows()
            }
            chosen_label = st.selectbox("Choose entry", list(entry_options.keys()))
            chosen_id = entry_options[chosen_label]
            current = day_logs.loc[day_logs["id"] == chosen_id].iloc[0]
            with st.form("edit_food_form"):
                edit_meal = st.selectbox("Meal", meal_options,
                                         index=meal_options.index(current["meal"]))
                edit_food_name = st.selectbox(
                    "Food", food_names, index=food_names.index(current["food_name"])
                    if current["food_name"] in food_names else 0
                )
                edit_food_row = foods_df.loc[foods_df["name"] == edit_food_name].iloc[0]
                edit_quantity = st.number_input("Portions", min_value=0.25, max_value=20.0,
                                                value=float(current["quantity"]), step=0.25)
                edit_submit = st.form_submit_button("Save changes", use_container_width=True)
                delete_submit = st.form_submit_button("Delete entry", use_container_width=True)
                if edit_submit:
                    update_log(chosen_id, selected_day, edit_meal,
                               get_food(int(edit_food_row["id"])), edit_quantity)
                    st.success("Entry updated.")
                    st.rerun()
                if delete_submit:
                    delete_log(chosen_id)
                    st.success("Entry deleted.")
                    st.rerun()

    day_logs = logs_for_day(selected_day)
    st.markdown("#### Entries for selected day")
    if day_logs.empty:
        st.info("No food logged yet. Add your first meal above.")
    else:
        display = day_logs[["meal", "food_name", "quantity", "portion", "grams",
                            "calories", "protein", "carbs", "fat"]].copy()
        display.columns = ["Meal", "Food", "Portions", "Serving", "Grams",
                           "kcal", "Protein (g)", "Carbs (g)", "Fat (g)"]
        st.dataframe(display, use_container_width=True, hide_index=True)
        totals = day_logs[["calories", "protein", "carbs", "fat"]].sum()
        m1, m2, m3, m4 = st.columns(4)
        m1.metric("Calories", f'{totals["calories"]:.0f} kcal')
        m2.metric("Protein", f'{totals["protein"]:.1f} g')
        m3.metric("Carbs", f'{totals["carbs"]:.1f} g')
        m4.metric("Fat", f'{totals["fat"]:.1f} g')

# -------------------- Dashboard --------------------
with tabs[0]:
    st.subheader("Daily overview")
    dash_day = st.date_input("Dashboard date", value=date.today(), key="dashboard_date")
    profile = get_profile()
    target_info = calorie_calculation(profile) if profile else None
    dash_logs = logs_for_day(dash_day)
    eaten = float(dash_logs["calories"].sum()) if not dash_logs.empty else 0.0
    protein = float(dash_logs["protein"].sum()) if not dash_logs.empty else 0.0
    carbs = float(dash_logs["carbs"].sum()) if not dash_logs.empty else 0.0
    fat = float(dash_logs["fat"].sum()) if not dash_logs.empty else 0.0

    if target_info:
        target = target_info["target"]
        remaining = target - eaten
        a, b, c = st.columns(3)
        a.metric("Calories eaten", f"{eaten:.0f} kcal")
        b.metric("Daily target", f"{target:,} kcal")
        c.metric("Remaining", f"{remaining:.0f} kcal")
        st.progress(min(eaten / target, 1.0) if target else 0.0)
        if remaining < 0:
            st.caption(f"{abs(remaining):.0f} kcal above the estimated target. One day does not define your progress.")
        else:
            st.caption(f"{remaining:.0f} kcal remaining against your estimate.")
    else:
        st.info("Save an eligible adult profile to see your daily calorie target. Your food log remains available.")
        st.metric("Calories eaten", f"{eaten:.0f} kcal")

    st.markdown("#### Macronutrients")
    p1, p2, p3 = st.columns(3)
    p1.metric("Protein", f"{protein:.1f} g")
    p2.metric("Carbohydrates", f"{carbs:.1f} g")
    p3.metric("Fat", f"{fat:.1f} g")

    st.markdown("#### Last 7 days")
    end_day = dash_day
    start_day = end_day - timedelta(days=6)
    trend = logs_for_range(start_day, end_day)
    calendar = pd.DataFrame({"log_date": [(start_day + timedelta(days=i)).isoformat() for i in range(7)]})
    trend = calendar.merge(trend, on="log_date", how="left").fillna(0)
    trend["Day"] = pd.to_datetime(trend["log_date"]).dt.strftime("%a %d")
    trend = trend.set_index("Day")
    st.bar_chart(trend[["calories"]], use_container_width=True)
    st.caption("Only days with logged food can be interpreted as actual intake; a zero may mean no entries were recorded.")

# -------------------- Custom foods --------------------
with tabs[3]:
    st.subheader("Add your own food")
    st.caption("Enter nutrition values for the exact portion shown. Values are stored on this device/app database.")
    with st.form("custom_food_form", clear_on_submit=True):
        custom_name = st.text_input("Food name")
        custom_portion = st.text_input("Household portion description", placeholder="e.g. 1 medium bowl")
        custom_grams = st.number_input("Portion weight (grams)", min_value=1.0, max_value=5000.0, value=100.0)
        x1, x2, x3, x4 = st.columns(4)
        custom_kcal = x1.number_input("Calories (kcal)", min_value=0.0, max_value=5000.0, value=100.0)
        custom_protein = x2.number_input("Protein (g)", min_value=0.0, max_value=500.0, value=5.0)
        custom_carbs = x3.number_input("Carbs (g)", min_value=0.0, max_value=1000.0, value=15.0)
        custom_fat = x4.number_input("Fat (g)", min_value=0.0, max_value=500.0, value=3.0)
        custom_submit = st.form_submit_button("Save custom food", use_container_width=True)
        if custom_submit:
            if not custom_name.strip() or not custom_portion.strip():
                st.error("Please enter both a food name and portion description.")
            else:
                try:
                    add_custom_food(custom_name, custom_portion, custom_grams,
                                    custom_kcal, custom_protein, custom_carbs, custom_fat)
                    st.success("Custom food saved and added to the food diary database.")
                    st.rerun()
                except sqlite3.IntegrityError:
                    st.error("A food with that name already exists. Please use a different name.")
    st.markdown("#### Food database")
    all_foods = get_foods()
    view = all_foods[["name", "portion", "grams", "calories", "protein", "carbs", "fat", "is_custom"]].copy()
    view.columns = ["Food", "Household portion", "Grams", "kcal", "Protein (g)", "Carbs (g)", "Fat (g)", "Custom"]
    st.dataframe(view, use_container_width=True, hide_index=True)

# -------------------- AI food guide --------------------
with tabs[4]:
    st.subheader("AI food guide (optional)")
    st.write("Ask for general food education, meal-planning ideas, or ways to understand household portions. AI answers are informational and do not change tracker calculations.")
    question = st.text_area("What would you like to understand?", placeholder="e.g. How can I make a balanced Pakistani lunch?")
    if st.button("Ask Groq", use_container_width=True):
        if question.strip():
            with st.spinner("Preparing a short explanation..."):
                st.write(groq_explanation(question.strip()))
        else:
            st.warning("Please enter a question first.")

# -------------------- Footer / safety --------------------
st.divider()
st.caption(
    "Nutrition data are approximate reference estimates, not laboratory measurements. "
    "Home recipes vary substantially, especially by oil, ghee, meat cut and serving size. "
    "For medical conditions, eating-disorder concerns, pregnancy, breastfeeding or individualized "
    "weight management, seek advice from a registered dietitian or qualified healthcare professional."
)
st.caption("Privacy: data are stored in a local SQLite database file. On Streamlit Community Cloud, local files may not be durable across app restarts/redeployments; see deployment notes.")
