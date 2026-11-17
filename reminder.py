
import os
import requests
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

NOTION_TOKEN = os.environ["NOTION_TOKEN"]
NOTION_DATABASE_ID = os.environ["NOTION_DATABASE_ID"]

HEADERS = {
    "Authorization": f"Bearer {NOTION_TOKEN}",
    "Notion-Version": "2022-06-28",
}

def get_assignments():
    url = (
        "https://api.notion.com/v1/databases/"
        f"{NOTION_DATABASE_ID}/query"
    )
    assignments = []
    payload = {"page_size": 100}

    while True:
        response = requests.post(
            url, headers=HEADERS, json=payload, timeout=30
        )
        response.raise_for_status()
        data = response.json()
        assignments.extend(data["results"])

        if not data["has_more"]:
            break
        payload["start_cursor"] = data["next_cursor"]

    return assignments

def check_deadlines():
    today = datetime.now(
        ZoneInfo("America/Toronto")
    ).date()

    for assignment in get_assignments():
        properties = assignment["properties"]
        due = properties.get("Due Date", {}).get("date")

        if not due:
            continue

        due_date = datetime.fromisoformat(
            due["start"].replace("Z", "+00:00")
        ).date()

        days_left = (due_date - today).days

        if days_left == 1:
            print("Due tomorrow:", assignment["id"])
        elif days_left == 0:
            print("Due today:", assignment["id"])
        elif days_left < 0:
            print("Overdue:", assignment["id"])

if __name__ == "__main__":
    check_deadlines()
