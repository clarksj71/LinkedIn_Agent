from playwright.sync_api import sync_playwright
import json
from datetime import datetime
from pathlib import Path

# ============================================================
# CONFIG
# ============================================================

DRY_RUN = True

CONTACTS_FILE = "contacts.json"
QUEUE_OUTPUT_FILE = "daily_outreach_queue.json"

MAX_DAILY_OUTREACH = 8
COOLDOWN_DAYS = 365
INBOX_SYNC_LIMIT = 50

# ============================================================
# LOAD / SAVE
# ============================================================

def load_contacts():
    if not Path(CONTACTS_FILE).exists():
        return []
    with open(CONTACTS_FILE, "r", encoding="utf-8") as f:
        return json.load(f)


def save_contacts(contacts):
    with open(CONTACTS_FILE, "w", encoding="utf-8") as f:
        json.dump(contacts, f, indent=2)


def save_queue(queue):
    with open(QUEUE_OUTPUT_FILE, "w", encoding="utf-8") as f:
        json.dump(queue, f, indent=2)

# ============================================================
# HELPERS
# ============================================================

def normalize_text(s):
    if not s:
        return ""
    return " ".join(str(s).lower().strip().split())


def parse_date(value):
    if not value:
        return None
    try:
        return datetime.strptime(value, "%Y-%m-%d")
    except:
        return None


def extract_name(lines):
    blacklist = [
        "status is",
        "press return",
        "open the options",
        "active conversation",
        "messaging",
        "you:"
    ]

    for line in lines:
        l = line.lower()

        if any(b in l for b in blacklist):
            continue
        if ":" in line:
            continue
        if len(line.strip()) < 3:
            continue

        return line.strip()

    return None


def find_contact(contacts, name):
    n = normalize_text(name)

    for c in contacts:
        if normalize_text(c.get("full_name", "")) == n:
            return c

    for c in contacts:
        if normalize_text(c.get("name", "")) == n:
            return c

    return None

# ============================================================
# INBOX SCAN (READ-ONLY SIGNAL - IMPORTANT FIX)
# ============================================================

def mark_inbox_seen(contact):
    """
    IMPORTANT:
    We DO NOT update last_inbox_activity from LinkedIn scraping.
    Inbox is only a SIGNAL, not a timestamp generator.
    """

    if "seen_in_inbox" not in contact:
        contact["seen_in_inbox"] = True

    if not contact.get("first_seen_inbox"):
        contact["first_seen_inbox"] = datetime.now().strftime("%Y-%m-%d")

# ============================================================
# COOLDOWN (INBOX-FIRST LOGIC)
# ============================================================

def is_on_cooldown(contact):

    inbox = parse_date(contact.get("last_inbox_activity"))
    contacted = parse_date(contact.get("last_contacted"))

    reference = inbox or contacted

    if not reference:
        return False

    return (datetime.now() - reference).days < COOLDOWN_DAYS

# ============================================================
# MAIN
# ============================================================

print("\n======================================")
print("DAILY OUTREACH QUEUE BUILDER (FIXED v8)")
print("======================================\n")

contacts = load_contacts()

# ============================================================
# LINKEDIN INBOX SCAN (READ ONLY)
# ============================================================

with sync_playwright() as p:

    context = p.chromium.launch_persistent_context(
        user_data_dir="linkedin_session",
        headless=False
    )

    page = context.pages[0]
    page.goto("https://www.linkedin.com/messaging/")
    page.wait_for_timeout(5000)

    threads = page.locator("li.msg-conversation-listitem")
    count = threads.count()

    sync_count = min(count, INBOX_SYNC_LIMIT)

    print(f"Inbox threads found: {count}")
    print(f"Scanning top {sync_count}\n")

    for i in range(sync_count):

        try:
            thread = threads.nth(i)
            text = thread.inner_text()

            lines = [l.strip() for l in text.split("\n") if l.strip()]

            name = extract_name(lines)
            if not name:
                continue

            contact = find_contact(contacts, name)

            if not contact:
                continue

            mark_inbox_seen(contact)

            print(f"[INBOX SEEN] {contact.get('full_name')}")

        except Exception as e:
            print("[ERROR]", e)

    context.close()

# ============================================================
# SAVE CONTACTS
# ============================================================

if not DRY_RUN:
    save_contacts(contacts)

# ============================================================
# BUILD ELIGIBILITY (TRUE ROTATION ENGINE)
# ============================================================

eligible_contacts = []

for c in contacts:

    if c.get("status") != "active":
        continue

    inbox = parse_date(c.get("last_inbox_activity"))
    contacted = parse_date(c.get("last_contacted"))

    reference = inbox or contacted

    # allow first-time contacts
    if not reference:
        eligible_contacts.append(c)
        continue

    # strict 90-day rule
    if (datetime.now() - reference).days >= COOLDOWN_DAYS:
        eligible_contacts.append(c)

# ============================================================
# SORT = TRUE OLDEST FIRST (CRITICAL FIX)
# ============================================================

def sort_key(c):
    d = parse_date(c.get("last_inbox_activity") or c.get("last_contacted"))
    return d or datetime.min

eligible_contacts = sorted(eligible_contacts, key=sort_key)

# ============================================================
# FINAL QUEUE
# ============================================================

final_queue = eligible_contacts[:MAX_DAILY_OUTREACH]

# ============================================================
# OUTPUT
# ============================================================

print("\n======================================")
print("TODAY'S OUTREACH QUEUE")
print("======================================\n")

for i, item in enumerate(final_queue, 1):
    print(f"{i}. {item.get('full_name')}")
    print(f"   Inbox Activity: {item.get('last_inbox_activity')}")
    print(f"   Last Contacted: {item.get('last_contacted')}")

if not final_queue:
    print("No eligible contacts found.")

save_queue(final_queue)

print("\nQueue saved.")

input("\nDONE - PRESS ENTER TO CLOSE")