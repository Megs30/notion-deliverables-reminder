from html import escape
import os
import requests
from datetime import datetime
from zoneinfo import ZoneInfo

NOTION_TOKEN = os.environ["NOTION_TOKEN"]
DATABASE_ID = os.environ["NOTION_DATABASE_ID"]
TELEGRAM_TOKEN = os.environ["TELEGRAM_BOT_TOKEN"]
CHAT_ID = os.environ["TELEGRAM_CHAT_ID"]

NOTION_HEADERS = {
    "Authorization": f"Bearer {NOTION_TOKEN}",
    "Notion-Version": "2022-06-28",
    "Content-Type": "application/json",
}

TIMEZONE = ZoneInfo("America/Toronto")


def get_assignments():
    url = (
        f"https://api.notion.com/v1/databases/"
        f"{DATABASE_ID}/query"
    )

    assignments = []
    payload = {"page_size": 100}

    while True:
        response = requests.post(
            url,
            headers=NOTION_HEADERS,
            json=payload,
            timeout=30,
        )
        response.raise_for_status()
        data = response.json()

        assignments.extend(data["results"])

        if not data.get("has_more"):
            break

        payload["start_cursor"] = data["next_cursor"]

    return assignments


def get_title(properties):
    for property_data in properties.values():
        if property_data.get("type") == "title":
            parts = property_data.get("title", [])
            return "".join(
                part.get("plain_text", "")
                for part in parts
            ) or "Untitled assignment"

    return "Untitled assignment"


def is_completed(properties):
    status = properties.get("Submission Status", {})
    kind = status.get("type")

    if kind == "checkbox":
        return status.get("checkbox", False)

    if kind in ("status", "select"):
        value = status.get(kind) or {}
        name = value.get("name", "").strip().lower()

        return name in {
            "done",
            "complete",
            "completed",
            "submitted",
            "turned in",
            "finished",
        }

    return False


def send_telegram(message):
    url = (
        f"https://api.telegram.org/bot"
        f"{TELEGRAM_TOKEN}/sendMessage"
    )

    response = requests.post(
        url,
        json={
            "chat_id": CHAT_ID,
            "text": message,
            "parse_mode": "HTML",
            "disable_web_page_preview": True,
        },
        timeout=30,
    )

    response.raise_for_status()
    result = response.json()

    if not result.get("ok"):
        raise RuntimeError(result)


def check_deadlines():
    today = datetime.now(TIMEZONE).date()

    tomorrow = []
    due_today = []
    overdue = []

    for assignment in get_assignments():
        properties = assignment["properties"]

        if is_completed(properties):
            continue

        due = properties.get("Due Date", {}).get("date")

        if not due or not due.get("start"):
            continue

        due_date = datetime.strptime(
            due["start"][:10], "%Y-%m-%d"
        ).date()

        days_left = (due_date - today).days

        name = escape(get_title(properties))
        link = escape(
            assignment.get("url", ""),
            quote=True
        )

        # Make the assignment name clickable
        if link:
            item = f'<a href="{link}">{name}</a>'
        else:
            item = name

        if days_left == 1:
            tomorrow.append(f"  • {item}")
        elif days_left == 0:
            due_today.append(f"  • {item}")
        elif days_left < 0:
            overdue.append(
                f"  • {item} "
                f"<i>({abs(days_left)}d late)</i>"
            )

    date_label = today.strftime("%A, %B %d").upper()

    sections = [
        f"<b>{date_label}</b>",
        "<b>Your daily rundown ✦</b>",
        "Here's what's on your radar.",
    ]

    if tomorrow:
        sections.append(
            "<b>◌ DUE TOMORROW</b>\n"
            + "\n".join(tomorrow)
        )

    if due_today:
        sections.append(
            "<b>◉ DUE TODAY</b>\n"
            + "\n".join(due_today)
        )

    if overdue:
        sections.append(
            "<b>✳ OVERDUE</b>\n"
            + "\n".join(overdue)
        )

    if tomorrow or due_today or overdue:
        sections.append(
            "<i>One thing at a time. You've got this.</i>"
        )

        message = "\n\n".join(sections)
        send_telegram(message)
        print("Reminder sent successfully!")
    else:
        print("No upcoming or overdue assignments.")


if __name__ == "__main__":
    check_deadlines()

