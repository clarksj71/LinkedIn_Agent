import json
from pathlib import Path
from datetime import datetime, timedelta

CONTACTS_FILE = "contacts.json"


# ============================================================
# LOAD / SAVE
# ============================================================

def load_contacts():
    if not Path(CONTACTS_FILE).exists():
        return []

    with open(CONTACTS_FILE, "r", encoding="utf-8") as f:
        return json.load(f)


def save_contacts(data):
    with open(CONTACTS_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)


# ============================================================
# CORE UPDATE LOGIC
# ============================================================

def mark_contact_sent(contact, cooldown_days=30):
    """
    Updates a contact after a successful send.
    This is a TIME-BASED cooldown system (NOT permanent exclusion).
    """

    today = datetime.now().date()

    contact["last_contacted"] = today.strftime("%Y-%m-%d")

    contact["times_contacted"] = contact.get("times_contacted", 0) + 1

    # lifecycle tracking (useful for analytics + queue building)
    contact["last_outreach_cycle"] = today.strftime("%Y-%m-%d")

    # NEXT ELIGIBILITY WINDOW (this is what prevents duplicates)
    contact["next_eligible_date"] = (
        today + timedelta(days=cooldown_days)
    ).strftime("%Y-%m-%d")

    # status is derived state, not permanent lock
    contact["status"] = "cooldown"

    return contact


# ============================================================
# ELIGIBILITY CHECK (USED BY QUEUE BUILDER)
# ============================================================

def is_eligible(contact):
    """
    Determines if a contact can be re-queued.
    """

    next_date = contact.get("next_eligible_date")

    if not next_date:
        return True  # never contacted before

    try:
        return datetime.now().date() >= datetime.strptime(next_date, "%Y-%m-%d").date()
    except Exception:
        return True


# ============================================================
# MAIN UPDATE ENTRY POINT (USED BY PIPELINE)
# ============================================================

def update_contact_after_send(full_name):
    """
    Finds contact in CRM and updates it after a successful send.
    """

    contacts = load_contacts()

    for c in contacts:

        if c.get("full_name") != full_name:
            continue

        print(f"[POST-SEND] Updating: {full_name}")

        mark_contact_sent(c)

        save_contacts(contacts)

        print("[POST-SEND] CRM updated successfully")
        return

    print(f"[WARN] Contact not found: {full_name}")