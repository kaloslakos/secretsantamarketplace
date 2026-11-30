"""Gift-exchange board: posts classmates' trade offers to a Viber Channel."""
import hmac
import json
import os
import re
from pathlib import Path

import requests
from flask import Flask, flash, redirect, render_template, request, url_for

VIBER_API = "https://chatapi.viber.com/pa"
VIBER_AUTH_TOKEN = os.environ.get("VIBER_AUTH_TOKEN", "")
VIBER_FROM_ID = os.environ.get("VIBER_FROM_ID", "")
# Leave ADMIN_PASSWORD unset to let classmates submit without a password.
ADMIN_PASSWORD = os.environ.get("ADMIN_PASSWORD", "")

MAX_LEN = {"classmate": 60, "has": 200, "wants": 300}

# Q&A: questions become GitHub issues; answers are committed to qa.json.
GITHUB_TOKEN = os.environ.get("GITHUB_TOKEN", "")
GITHUB_REPO = os.environ.get("GITHUB_REPO", "kaloslakos/secretsantamarketplace")
QA_FILE = Path(__file__).with_name("qa.json")
MAX_QUESTION = 300

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "dev-only-change-me")


def clean(value, limit):
    """Trim, collapse whitespace and strip Viber markup chars so input can't break formatting."""
    value = re.sub(r"[*_~`]", "", value or "")
    value = re.sub(r"\s+", " ", value).strip()
    return value[:limit]


def build_message(classmate, has, wants):
    return (
        "🎁 *Ανταλλαγή Δώρων · Gift Exchange* 🎁\n"
        "\n"
        f"👤 *Μαθητής/τρια · Classmate:* {classmate}\n"
        f"📦 *Έχει · Has:* {has}\n"
        f"🎯 *Θέλει · Wants:* {wants}\n"
        "\n"
        "💬 Ενδιαφέρεσαι; Στείλε μήνυμα!\n"
        "_Interested? Send them a message!_"
    )


def post_to_channel(text):
    """Send a text post to the channel. Returns (ok, error_message)."""
    if not VIBER_AUTH_TOKEN or not VIBER_FROM_ID:
        return False, "Server is missing VIBER_AUTH_TOKEN or VIBER_FROM_ID."
    try:
        resp = requests.post(
            f"{VIBER_API}/post",
            headers={"X-Viber-Auth-Token": VIBER_AUTH_TOKEN},
            json={"from": VIBER_FROM_ID, "type": "text", "text": text},
            timeout=10,
        )
        data = resp.json()
    except (requests.RequestException, ValueError) as exc:
        return False, f"Could not reach Viber: {exc}"
    # Viber returns HTTP 200 even on failure; status 0 means success.
    if data.get("status") != 0:
        return False, f"Viber error {data.get('status')}: {data.get('status_message')}"
    return True, None


def load_qa():
    try:
        return json.loads(QA_FILE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []


def file_question(question):
    """Store a question as a GitHub issue labelled 'question'. Returns (ok, error_message)."""
    if not GITHUB_TOKEN:
        return False, "Server is missing GITHUB_TOKEN."
    try:
        resp = requests.post(
            f"https://api.github.com/repos/{GITHUB_REPO}/issues",
            headers={"Authorization": f"Bearer {GITHUB_TOKEN}", "Accept": "application/vnd.github+json"},
            json={"title": question[:80], "body": question, "labels": ["question"]},
            timeout=10,
        )
    except requests.RequestException as exc:
        return False, f"Could not reach GitHub: {exc}"
    if resp.status_code != 201:
        return False, f"GitHub error {resp.status_code}"
    return True, None


@app.get("/")
def index():
    return render_template(
        "index.html",
        needs_password=bool(ADMIN_PASSWORD),
        max_len=MAX_LEN,
        max_question=MAX_QUESTION,
        qa=list(reversed(load_qa())),
    )


@app.post("/ask")
def ask():
    if request.form.get("website"):  # honeypot
        return redirect(url_for("index", _anchor="qa"))
    question = re.sub(r"\s+", " ", request.form.get("question", "")).strip()[:MAX_QUESTION]
    if len(question) < 5:
        flash("Γράψε μια ερώτηση · Please write a question", "qa error")
        return redirect(url_for("index", _anchor="qa"))
    ok, error = file_question(question)
    if ok:
        flash("Ευχαριστούμε! Η απάντηση θα εμφανιστεί εδώ σε λίγα λεπτά · "
              "Thanks! The answer will appear here in a few minutes.", "qa success")
    else:
        app.logger.error("Question filing failed: %s", error)
        flash(f"Αποτυχία · Failed: {error}", "qa error")
    return redirect(url_for("index", _anchor="qa"))


@app.post("/submit")
def submit():
    # Honeypot: real users never fill this hidden field.
    if request.form.get("website"):
        return redirect(url_for("index"))

    if ADMIN_PASSWORD and not hmac.compare_digest(
        request.form.get("password", "").encode(), ADMIN_PASSWORD.encode()
    ):
        flash("Λάθος κωδικός · Wrong password", "error")
        return redirect(url_for("index"))

    classmate = clean(request.form.get("classmate"), MAX_LEN["classmate"])
    has = clean(request.form.get("has"), MAX_LEN["has"])
    wants = clean(request.form.get("wants"), MAX_LEN["wants"])
    if not (classmate and has and wants):
        flash("Συμπλήρωσε όλα τα πεδία · Please fill in every field", "error")
        return redirect(url_for("index"))

    ok, error = post_to_channel(build_message(classmate, has, wants))
    if ok:
        flash("Δημοσιεύτηκε στο κανάλι! · Posted to the channel!", "success")
    else:
        app.logger.error("Viber post failed: %s", error)
        flash(f"Αποτυχία · Failed: {error}", "error")
    return redirect(url_for("index"))


@app.route("/webhook", methods=["GET", "POST"])
def webhook():
    # Viber sends a verification callback on set_webhook and expects 200 OK.
    return "OK", 200


@app.get("/healthz")
def healthz():
    return "OK", 200


if __name__ == "__main__":
    app.run(debug=True, port=int(os.environ.get("PORT", 5000)))
