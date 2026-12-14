#!/usr/bin/env python3
"""LCSC Car Track Day slot watcher.

Polls the public schedule feed the members.lcsc.qa calendar uses
(https://members.lcsc.qa/Schedule/<eventId>) and alerts as soon as a session
on the target date is posted.

Alerts go to Telegram and/or email if configured via environment variables:
  TELEGRAM_BOT_TOKEN, TELEGRAM_CHAT_ID
  SMTP_HOST, SMTP_PORT (default 465), SMTP_USER, SMTP_PASS, ALERT_EMAIL_TO

Other settings (env vars):
  EVENT_IDS      comma list of event ids to watch   (default "2" = Car Track Day)
  TARGET_DATE    YYYY-MM-DD                         (default 2026-12-20)
  INTERVAL       seconds between checks             (default 60)
  MAX_RUNTIME    stop after N seconds, 0 = forever  (default 0)

Exit codes: 0 = slot found and alert sent, 2 = feed broken for 15+ min,
            3 = MAX_RUNTIME reached with nothing found.
"""
import json
import os
import smtplib
import ssl
import sys
import time
import urllib.parse
import urllib.request
from email.message import EmailMessage

BASE = "https://members.lcsc.qa"
EVENT_IDS = [e.strip() for e in os.environ.get("EVENT_IDS", "2").split(",") if e.strip()]
TARGET_DATE = os.environ.get("TARGET_DATE", "2026-12-20")
INTERVAL = int(os.environ.get("INTERVAL", "60"))
MAX_RUNTIME = int(os.environ.get("MAX_RUNTIME", "0"))
FAIL_ALERT_AFTER = 15  # consecutive failed checks before a "bot is broken" alert


def log(msg):
    print(time.strftime("%Y-%m-%d %H:%M:%S"), msg, flush=True)


def fetch_schedule(event_id):
    req = urllib.request.Request(
        f"{BASE}/Schedule/{event_id}",
        headers={"User-Agent": "Mozilla/5.0 (slot-watcher)", "Accept": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=30) as r:
        data = json.loads(r.read().decode("utf-8"))
    if "Schedule" not in data or not isinstance(data["Schedule"], list):
        raise ValueError(f"unexpected response shape: keys={list(data)[:10]}")
    return data["Schedule"]


def booking_link(entry):
    title = str(entry.get("title") or "car track day").lower().replace(" ", "-")
    return f"{BASE}/Session_dtls/{entry.get('id')}/{title}"


def send_telegram(text):
    token, chat = os.environ.get("TELEGRAM_BOT_TOKEN"), os.environ.get("TELEGRAM_CHAT_ID")
    if not (token and chat):
        return False
    body = urllib.parse.urlencode({"chat_id": chat, "text": text, "disable_web_page_preview": "false"}).encode()
    urllib.request.urlopen(f"https://api.telegram.org/bot{token}/sendMessage", data=body, timeout=30).read()
    return True


def send_email(subject, text):
    host, user, pw, to = (os.environ.get(k) for k in ("SMTP_HOST", "SMTP_USER", "SMTP_PASS", "ALERT_EMAIL_TO"))
    if not (host and user and pw and to):
        return False
    msg = EmailMessage()
    msg["Subject"], msg["From"], msg["To"] = subject, user, to
    msg.set_content(text)
    with smtplib.SMTP_SSL(host, int(os.environ.get("SMTP_PORT", "465")), context=ssl.create_default_context()) as s:
        s.login(user, pw)
        s.send_message(msg)
    return True


def alert(subject, text):
    log("ALERT: " + subject + "\n" + text)
    for name, fn in (("telegram", lambda: send_telegram(f"{subject}\n\n{text}")),
                     ("email", lambda: send_email(subject, text))):
        try:
            log(f"{name}: {'sent' if fn() else 'not configured'}")
        except Exception as e:  # never let a notifier failure hide the result
            log(f"{name}: FAILED {e!r}")


def main():
    if os.environ.get("TEST_ALERT") == "true":
        alert("LCSC watcher: test alert", "If you can read this, alerts work. You'll get a message like this when the "
              f"{TARGET_DATE} Car Track Day is posted.\nCalendar: {BASE}/#events-adults")
        return 3
    start = time.time()
    fails = 0
    broken_alerted = False
    log(f"watching events {EVENT_IDS} for {TARGET_DATE}, every {INTERVAL}s")
    while True:
        try:
            hits, total = [], 0
            for eid in EVENT_IDS:
                sched = fetch_schedule(eid)
                total += len(sched)
                hits += [s for s in sched if str(s.get("event_date", "")).startswith(TARGET_DATE)]
            fails = 0
            log(f"ok: {total} scheduled date(s), {len(hits)} on {TARGET_DATE}")
            if hits:
                lines = [f"Car Track Day session on {TARGET_DATE} is posted. Register now:"]
                for h in hits:
                    lines.append(f"- {h.get('title', '')} {h.get('event_date', '')}: {booking_link(h)}")
                lines.append(f"Calendar: {BASE}/#events-adults")
                alert(f"LCSC: {TARGET_DATE} track day is OPEN", "\n".join(lines))
                return 0
        except Exception as e:
            fails += 1
            log(f"check failed ({fails} in a row): {e!r}")
            if fails >= FAIL_ALERT_AFTER and not broken_alerted:
                alert("LCSC watcher is failing", f"{fails} checks in a row failed. Last error: {e!r}\n"
                      f"Check the site manually: {BASE}/#events-adults")
                broken_alerted = True
                if MAX_RUNTIME:  # in CI, fail the run so GitHub also emails you
                    return 2
        if MAX_RUNTIME and time.time() - start + INTERVAL > MAX_RUNTIME:
            log("max runtime reached, nothing found")
            return 3
        time.sleep(INTERVAL)


if __name__ == "__main__":
    sys.exit(main())
