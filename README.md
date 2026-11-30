# 🎁 Gift Exchange → Viber Channel

A small Flask app. Classmates chat with a bot-style page (name → name they have → names they accept), check a preview, and the app posts a formatted Greek/English trade offer to your Viber Channel through the **Channels Post API** (`https://chatapi.viber.com/pa/post`).

> Why not a real Viber bot people can DM? Since Feb 2024, new Viber bots need an application to Rakuten Viber and cost €100/month. A Channel can post but can't receive DMs, so the chat-style page stands in for the bot.

| Route | Purpose |
|---|---|
| `/` | Chat-style, mobile-friendly page |
| `/preview` | Returns the formatted post (JSON) |
| `/submit` | Sends the post to Viber (JSON). Limits each visitor to one post per 30 s and blocks identical posts for 10 min. |
| `/webhook` | Always returns `200 OK` (needed by `set_webhook`) |
| `/healthz` | Health check |

## 1. Get your token and user id

1. **Token:** In the Viber app, open your Channel → ⋮ → **Channel info** → **Developer Tools** → copy the **authentication token**. (Only the channel's super admin sees this.)
2. **Your `from` id:** Viber requires the `from` field to be the id of a channel admin. Find yours with `get_account_info`:

   ```bash
   curl -X POST https://chatapi.viber.com/pa/get_account_info -H "X-Viber-Auth-Token: YOUR_TOKEN" -d "{}"
   ```

   Or use the helper script:

   ```bash
   VIBER_AUTH_TOKEN=YOUR_TOKEN python viber_setup.py info
   ```

   The response has a `members` list, for example `{"id": "01234567890A=", "name": "You", "role": "superadmin"}`. Copy **your** `id` into `VIBER_FROM_ID`.

## 2. Run locally (optional)

```bash
pip install -r requirements.txt
set VIBER_AUTH_TOKEN=...   &  set VIBER_FROM_ID=...      (Windows cmd)
python app.py               →  http://localhost:5000
```

## 3. Environment variables

| Name | Required | Notes |
|---|---|---|
| `VIBER_AUTH_TOKEN` | yes | Channel token |
| `VIBER_FROM_ID` | yes | Your admin id from `get_account_info` |
| `ADMIN_PASSWORD` | no | If set, the form asks for it. Leave it empty so classmates can post directly. |
| `SECRET_KEY` | yes in production | Any long random string |

---

## Deploy option A: Render (recommended)

1. Push this folder to a **GitHub** repo. `.gitignore` keeps `.env` out of it, so never commit your token.
2. Go to <https://render.com> → sign in with GitHub → **New +** → **Blueprint** → pick the repo. Render reads `render.yaml`.
   (Manual alternative: **New Web Service** → Runtime *Python 3* → Build `pip install -r requirements.txt` → Start `gunicorn app:app` → Instance *Free*.)
3. When prompted, fill in `VIBER_AUTH_TOKEN`, `VIBER_FROM_ID` and, optionally, `ADMIN_PASSWORD`. `SECRET_KEY` is generated for you.
4. Wait for **Live**. Your URL looks like `https://gift-exchange-xxxx.onrender.com`.
5. Register the webhook, once:

   ```bash
   curl -X POST https://chatapi.viber.com/pa/set_webhook -H "X-Viber-Auth-Token: YOUR_TOKEN" -d "{\"url\":\"https://gift-exchange-xxxx.onrender.com/webhook\"}"
   ```

   or `python viber_setup.py webhook https://gift-exchange-xxxx.onrender.com/webhook`. You should get `"status": 0`.
6. Share the URL with the class.

> Free Render services sleep after about 15 minutes idle. The first visit after that takes 30–60 seconds to load. That's normal.

## Deploy option B: PythonAnywhere

> ⚠️ Free PythonAnywhere accounts can only reach an **allowlist** of external sites. If `chatapi.viber.com` isn't on it, posts fail with a proxy/403 error. In that case use Render, a paid PythonAnywhere account, or ask PythonAnywhere to add the domain on their forums.

1. Sign up at <https://www.pythonanywhere.com> (Beginner/free).
2. **Files** → upload `app.py`, `requirements.txt` and `templates/index.html` (inside a `templates` folder) to `/home/YOURNAME/giftexchange/`.
3. **Consoles → Bash:**
   ```bash
   cd ~/giftexchange && pip install --user -r requirements.txt
   ```
4. **Web** → **Add a new web app** → *Manual configuration* → latest Python.
5. Set **Source code** to `/home/YOURNAME/giftexchange`.
6. Open the **WSGI configuration file**, delete its contents and paste:
   ```python
   import os, sys
   sys.path.insert(0, "/home/YOURNAME/giftexchange")
   os.environ["VIBER_AUTH_TOKEN"] = "your-token"
   os.environ["VIBER_FROM_ID"] = "your-id"
   os.environ["ADMIN_PASSWORD"] = ""          # optional
   os.environ["SECRET_KEY"] = "long-random-string"
   from app import app as application
   ```
7. Click **Reload**. Your site is `https://YOURNAME.pythonanywhere.com`.
8. Register the webhook as in Render step 5, using `https://YOURNAME.pythonanywhere.com/webhook`.
9. Free apps must be re-enabled every 3 months with the button on the Web tab.

## Pin it in your Viber Channel

1. Post your app link in the Channel, for example: `🎁 Θέλεις να ανταλλάξεις; Πάτα εδώ · Want to trade? Tap here: https://YOUR-APP.onrender.com`
2. Long-press the message → **Pin**.
3. Classmates tap the pinned link. It opens inside Viber's built-in browser, and they chat with the gift-exchange "bot" there. The page remembers each classmate's name for next time.

## Troubleshooting

| Viber response | Meaning |
|---|---|
| `status 0` | Success |
| `status 2` invalid auth token | Wrong or old token |
| `status 1` invalid url | Webhook URL isn't public HTTPS |
| `"Webhook not set"` | Do step 5 first. The Post API only works after `set_webhook` succeeds. |
| `from` / sender error | `VIBER_FROM_ID` isn't an admin of this channel |
