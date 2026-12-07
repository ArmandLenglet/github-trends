import csv
import io
import json
import os
import sqlite3
import threading
from datetime import datetime, timedelta, timezone

import requests
from apscheduler.schedulers.background import BackgroundScheduler
from flask import Flask, Response, jsonify, render_template, request

DATA_DIR = os.environ.get("DATA_DIR", "/data")
DB_PATH = os.path.join(DATA_DIR, "repos.db")
TOKEN = os.environ.get("GITHUB_TOKEN", "")
INTERVAL_HOURS = float(os.environ.get("INTERVAL_HOURS", "3"))
NEW_WINDOW_HOURS = int(os.environ.get("NEW_WINDOW_HOURS", "24"))
NB_RESULTS = int(os.environ.get("NB_RESULTS", "50"))
MIN_STARS_TOP = int(os.environ.get("MIN_STARS_TOP", "50000"))

API_URL = "https://api.github.com/search/repositories"
HEADERS = {"Accept": "application/vnd.github+json"}
if TOKEN:
    HEADERS["Authorization"] = f"Bearer {TOKEN}"

os.makedirs(DATA_DIR, exist_ok=True)
app = Flask(__name__)
lock = threading.Lock()
state = {"last_run": None, "last_error": None, "running": False}


def db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    with db() as c:
        c.execute(
            """CREATE TABLE IF NOT EXISTS repos (
                categorie TEXT, nom TEXT, etoiles INTEGER, forks INTEGER,
                langage TEXT, cree_le TEXT, description TEXT, url TEXT,
                maj TEXT, PRIMARY KEY (categorie, nom))"""
        )


def search(query, per_page):
    params = {"q": query, "sort": "stars", "order": "desc", "per_page": min(per_page, 100)}
    r = requests.get(API_URL, headers=HEADERS, params=params, timeout=30)
    r.raise_for_status()
    return r.json().get("items", [])


def row(repo, cat, now):
    return (
        cat, repo["full_name"], repo["stargazers_count"], repo["forks_count"],
        repo.get("language") or "-", repo["created_at"][:10],
        (repo.get("description") or "")[:200], repo["html_url"], now,
    )


def refresh():
    if not lock.acquire(blocking=False):
        return
    state["running"] = True
    try:
        now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
        since = (datetime.now(timezone.utc) - timedelta(hours=NEW_WINDOW_HOURS)).strftime("%Y-%m-%dT%H:%M:%SZ")
        new = search(f"created:>{since}", NB_RESULTS)
        top = search(f"stars:>{MIN_STARS_TOP}", NB_RESULTS)
        with db() as c:
            c.execute("DELETE FROM repos")
            c.executemany("INSERT OR REPLACE INTO repos VALUES (?,?,?,?,?,?,?,?,?)",
                          [row(r, "Nouveau", now) for r in new] + [row(r, "Top étoiles", now) for r in top])
        state["last_run"] = now
        state["last_error"] = None
    except Exception as e:  # noqa
        state["last_error"] = str(e)
    finally:
        state["running"] = False
        lock.release()


def query_rows(cat=None):
    with db() as c:
        if cat:
            cur = c.execute("SELECT * FROM repos WHERE categorie=? ORDER BY etoiles DESC", (cat,))
        else:
            cur = c.execute("SELECT * FROM repos ORDER BY categorie, etoiles DESC")
        return [dict(r) for r in cur.fetchall()]


@app.route("/")
def index():
    return render_template("index.html", interval=INTERVAL_HOURS, window=NEW_WINDOW_HOURS, min_stars=MIN_STARS_TOP)


@app.route("/api/repos")
def api_repos():
    return jsonify({"state": state, "interval_hours": INTERVAL_HOURS,
                    "nouveau": query_rows("Nouveau"), "top": query_rows("Top étoiles")})


@app.route("/api/refresh", methods=["POST"])
def api_refresh():
    threading.Thread(target=refresh, daemon=True).start()
    return jsonify({"status": "started"})


@app.route("/export.csv")
def export_csv():
    rows = query_rows()
    buf = io.StringIO()
    if rows:
        w = csv.DictWriter(buf, fieldnames=rows[0].keys())
        w.writeheader()
        w.writerows(rows)
    return Response(buf.getvalue(), mimetype="text/csv",
                    headers={"Content-Disposition": "attachment; filename=github_repos.csv"})


@app.route("/export.md")
def export_md():
    out = [f"# Repos GitHub — {state['last_run']}\n"]
    for cat in ("Nouveau", "Top étoiles"):
        out.append(f"\n## {cat}\n\n| # | Repo | Étoiles | Forks | Langage | Créé le | Description |\n|---|---|---|---|---|---|---|")
        for i, r in enumerate(query_rows(cat), 1):
            d = r["description"].replace("|", "/").replace("\n", " ")
            out.append(f"| {i} | [{r['nom']}]({r['url']}) | {r['etoiles']} | {r['forks']} | {r['langage']} | {r['cree_le']} | {d} |")
    return Response("\n".join(out), mimetype="text/markdown")


init_db()
scheduler = BackgroundScheduler(timezone="UTC")
scheduler.add_job(refresh, "interval", hours=INTERVAL_HOURS, next_run_time=datetime.now(timezone.utc) + timedelta(seconds=3),
                  id="refresh", max_instances=1, coalesce=True)
scheduler.start()
