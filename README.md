# LCSC Car Track Day watcher

Checks https://members.lcsc.qa/Schedule/2 (the public JSON feed behind the site's calendar; no login needed)
every 60 s. When a Car Track Day session dated 2026-12-20 appears, it sends a Telegram message and an email
with the direct registration link (/Session_dtls/<id>/car-track-day). If the feed breaks for 15 minutes,
it alerts you about that too, so it never fails silently.

## 1. Telegram (about 3 min)
1. In Telegram, message @BotFather, send /newbot, and copy the token.
2. Open your new bot and press Start (it can't message you until you do).
3. Get your chat id: open https://api.telegram.org/bot<TOKEN>/getUpdates in a browser and copy result[0].message.chat.id.

## 2. Email (optional; GitHub emails you on a failed run anyway)
Gmail SMTP: SMTP_HOST=smtp.gmail.com, SMTP_USER=you@gmail.com, SMTP_PASS=a Gmail *App Password*
(needs 2-step verification; create one at myaccount.google.com/apppasswords), ALERT_EMAIL_TO=you@gmail.com.

## 3. Run it in the cloud (GitHub Actions, free)
1. Create a **public** GitHub repo (public = unlimited free Actions minutes; private gets only 2,000 min/month,
   which runs out in about 1.4 days at this polling rate). The code holds no secrets.
2. Upload watch.py and .github/workflows/watch.yml.
3. Repo Settings > Secrets and variables > Actions: add TELEGRAM_BOT_TOKEN and TELEGRAM_CHAT_ID (+ the SMTP_* ones).
4. Actions tab > enable workflows > "LCSC track day watcher" > Run workflow. Check the log shows `ok: ... on 2026-12-20`.
5. After you've booked, disable the workflow, or it keeps alerting every ~30 min.

Caveats: GitHub cron can start late, so expect a short gap (usually minutes) about every 5h40m when one run
hands over to the next.

## Or run on your laptop
    TELEGRAM_BOT_TOKEN=... TELEGRAM_CHAT_ID=... python3 watch.py
(The laptop must not sleep. On Mac, run it as `caffeinate -i python3 watch.py`.)
