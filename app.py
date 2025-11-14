# app.py
from flask import Flask, render_template, request, redirect, url_for
import sqlite3
import os
from datetime import datetime
from flask import jsonify
import socket

DB_PATH = "recipes.db"

app = Flask(__name__)


# --- Database helpers -------------------------------------------------------


def get_db_connection():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    conn = get_db_connection()

    # Tabulka pro recepty P1–P6
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS recipes (
            id       INTEGER PRIMARY KEY AUTOINCREMENT,
            name     TEXT NOT NULL UNIQUE,
            heating  INTEGER NOT NULL,
            cooling  INTEGER NOT NULL
        );
        """
    )

    # Tabulka pro logování změn
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS logs (
            id           INTEGER PRIMARY KEY AUTOINCREMENT,
            profile_name TEXT NOT NULL,
            old_heating  INTEGER NOT NULL,
            old_cooling  INTEGER NOT NULL,
            new_heating  INTEGER NOT NULL,
            new_cooling  INTEGER NOT NULL,
            changed_at   TEXT NOT NULL
        );
        """
    )

    # Naplnit P1–P6, pokud tam ještě nejsou
    existing = conn.execute("SELECT name FROM recipes").fetchall()
    existing_names = {r["name"] for r in existing}

    for i in range(1, 7):
        name = f"P{i}"
        if name not in existing_names:
            conn.execute(
                "INSERT INTO recipes (name, heating, cooling) VALUES (?, ?, ?)",
                (name, i, i),  # P1 → 1/1, P2 → 2/2, ..., P6 → 6/6
            )

    conn.commit()
    conn.close()


# --- Routes -----------------------------------------------------------------


@app.route("/")
def index():
    conn = get_db_connection()
    rows = conn.execute("SELECT * FROM recipes ORDER BY name").fetchall()
    conn.close()
    return render_template("index.html", recipes=rows)


@app.route("/edit/<profile_name>", methods=["GET", "POST"])
def edit_recipe(profile_name):
    conn = get_db_connection()
    row = conn.execute(
        "SELECT * FROM recipes WHERE name = ?", (profile_name,)
    ).fetchone()

    if row is None:
        conn.close()
        return "Profil nenalezen", 404

    if request.method == "POST":
        new_heating = int(request.form.get("heating", row["heating"]))
        new_cooling = int(request.form.get("cooling", row["cooling"]))

        old_heating = row["heating"]
        old_cooling = row["cooling"]

        # Pokud se něco změnilo, loguj
        if new_heating != old_heating or new_cooling != old_cooling:
            conn.execute(
                """
                INSERT INTO logs (
                    profile_name, old_heating, old_cooling,
                    new_heating, new_cooling, changed_at
                ) VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    profile_name,
                    old_heating,
                    old_cooling,
                    new_heating,
                    new_cooling,
                    datetime.now().isoformat(sep=" ", timespec="seconds"),
                ),
            )

        # Ulož nové hodnoty
        conn.execute(
            "UPDATE recipes SET heating = ?, cooling = ? WHERE name = ?",
            (new_heating, new_cooling, profile_name),
        )
        conn.commit()
        conn.close()
        return redirect(url_for("index"))

    conn.close()
    return render_template("edit.html", r=row)


@app.route("/logs")
def logs():
    conn = get_db_connection()
    rows = conn.execute(
        "SELECT * FROM logs ORDER BY changed_at DESC, id DESC"
    ).fetchall()
    conn.close()
    return render_template("logs.html", logs=rows)


# --- Main -------------------------------------------------------------------

@app.route("/api/recipe", methods=["GET", "POST"])
def api_recipe():
    # Support GET (querystring), POST form or JSON body
    if request.method == "POST":
        if request.is_json:
            data = request.get_json()
        else:
            data = request.form.to_dict()
    else:
        data = request.args.to_dict()

    conn = get_db_connection()

    recipe = None
    if "id" in data and data["id"] != "":
        try:
            rid = int(data["id"])
        except (TypeError, ValueError):
            conn.close()
            return jsonify({"error": "invalid id"}), 400
        recipe = conn.execute("SELECT id, heating, cooling FROM recipes WHERE id = ?", (rid,)).fetchone()
    elif "name" in data and data["name"]:
        recipe = conn.execute("SELECT id, heating, cooling FROM recipes WHERE name = ?", (data["name"],)).fetchone()
    else:
        conn.close()
        return jsonify({"error": "missing id or name"}), 400

    if recipe is None:
        conn.close()
        return jsonify({"error": "not found"}), 404

    result = {"id": recipe["id"], "heating": recipe["heating"], "cooling": recipe["cooling"]}
    print( result)
    conn.close()
    return jsonify(result)
if __name__ == "__main__":
    init_db()  # vytvoří / doplní DB
    def get_local_ip():
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        try:
            s.connect(("8.8.8.8", 80))
            ip = s.getsockname()[0]
        except Exception:
            ip = "127.0.0.1"
        finally:
            s.close()
        return ip

    HOST_IP = os.environ.get("HOST_IP", get_local_ip())
    print("Detected device IP:", HOST_IP)
    app.run(debug=True, host=HOST_IP, port=5000)
