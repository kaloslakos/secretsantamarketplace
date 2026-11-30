"""Gift-exchange board: posts classmates' trade offers to a Viber Channel."""
import hmac
import os
import re
import threading
import time

import requests
from flask import Flask, jsonify, render_template, request
from markupsafe import escape

VIBER_API = "https://chatapi.viber.com/pa"
VIBER_AUTH_TOKEN = os.environ.get("VIBER_AUTH_TOKEN", "")
VIBER_FROM_ID = os.environ.get("VIBER_FROM_ID", "")
# Leave ADMIN_PASSWORD unset to let classmates submit without a password.
ADMIN_PASSWORD = os.environ.get("ADMIN_PASSWORD", "")

MAX_LEN = {"classmate": 60, "has": 200, "wants": 300}
IP_COOLDOWN = 30  # seconds between posts from the same visitor
DUPLICATE_WINDOW = 600  # seconds before an identical post is allowed again

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "dev-only-change-me")

_recent_ips = {}
_recent_texts = {}
_lock = threading.Lock()


def clean(value, limit):
    """Trim, collapse whitespace and strip Viber markup chars so input can't break formatting."""
    value = re.sub(r"[*_~`]", "", str(value or ""))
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


def to_html(text):
    """Render Viber's *bold* / _italic_ markup as escaped HTML for the preview bubble."""
    html = str(escape(text))
    html = re.sub(r"\*([^*\n]+)\*", r"<b>\1</b>", html)
    html = re.sub(r"_([^_\n]+)_", r"<i>\1</i>", html)
    return html.replace("\n", "<br>")


def read_offer(data):
    """Validate the submitted fields. Returns (message_text, error)."""
    fields = {key: clean(data.get(key), limit) for key, limit in MAX_LEN.items()}
    if not all(fields.values()):
        return None, "Συμπλήρωσε όλα τα πεδία · Please fill in every field"
    return build_message(**fields), None


def client_ip():
    # Render sits behind a proxy; the first X-Forwarded-For entry is the visitor.
    forwarded = request.headers.get("X-Forwarded-For", "")
    return forwarded.split(",")[0].strip() or request.remote_addr or "?"


def rate_limited(ip, text):
    """Record this attempt and return an error message if it should be blocked."""
    now = time.time()
    with _lock:
        for store, window in ((_recent_ips, IP_COOLDOWN), (_recent_texts, DUPLICATE_WINDOW)):
            for key in [k for k, t in store.items() if now - t > window]:
                del store[key]
        if text in _recent_texts:
            return "Αυτή η αγγελία έχει ήδη δημοσιευτεί · This offer was already posted"
        if ip in _recent_ips:
            return "Περίμενε λίγο πριν ξαναστείλεις · Please wait a bit before posting again"
        _recent_ips[ip] = now
        _recent_texts[text] = now
    return None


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


@app.get("/")
def index():
    return render_template("index.html", needs_password=bool(ADMIN_PASSWORD), max_len=MAX_LEN)


@app.post("/preview")
def preview():
    text, error = read_offer(request.get_json(silent=True) or {})
    if error:
        return jsonify(ok=False, message=error), 400
    return jsonify(ok=True, text=text, html=to_html(text))


@app.post("/submit")
def submit():
    data = request.get_json(silent=True) or {}

    # Honeypot: real users never fill this hidden field. Pretend success.
    if data.get("website"):
        return jsonify(ok=True, message="OK")

    if ADMIN_PASSWORD and not hmac.compare_digest(
        str(data.get("password", "")).encode(), ADMIN_PASSWORD.encode()
    ):
        return jsonify(ok=False, message="Λάθος κωδικός · Wrong password"), 403

    text, error = read_offer(data)
    if error:
        return jsonify(ok=False, message=error), 400

    error = rate_limited(client_ip(), text)
    if error:
        return jsonify(ok=False, message=error), 429

    ok, error = post_to_channel(text)
    if not ok:
        app.logger.error("Viber post failed: %s", error)
        with _lock:  # let them retry right away after a Viber failure
            _recent_ips.pop(client_ip(), None)
            _recent_texts.pop(text, None)
        return jsonify(ok=False, message=f"Αποτυχία · Failed: {error}"), 502
    return jsonify(ok=True, message="Δημοσιεύτηκε! 🎉 · Posted to the channel!")


@app.route("/webhook", methods=["GET", "POST"])
def webhook():
    # Viber sends a verification callback on set_webhook and expects 200 OK.
    return "OK", 200


@app.get("/healthz")
def healthz():
    return "OK", 200


if __name__ == "__main__":
    app.run(debug=True, port=int(os.environ.get("PORT", 5000)))
