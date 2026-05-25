import json
from pathlib import Path

# ============================================================
# FILES
# ============================================================

INPUT_FILE = "daily_outreach_queue.json"
APPROVED_FILE = "approved_outreach_queue.json"

COOLDOWN_DAYS = 90

# ============================================================
# LOAD QUEUE
# ============================================================

def load_queue():
    if not Path(INPUT_FILE).exists():
        return []

    with open(INPUT_FILE, "r", encoding="utf-8") as f:
        return json.load(f)

# ============================================================
# SAVE APPROVED
# ============================================================

def save_approved(data):
    with open(APPROVED_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)

# ============================================================
# DISPLAY HELPERS
# ============================================================

def print_contact(index, contact):
    print(f"\n{index}. {contact.get('full_name', contact.get('name'))}")

    print(f"   Company: {contact.get('company')}")
    print(f"   Title: {contact.get('title')}")
    print(f"   LinkedIn: {contact.get('linkedin_url')}")

    print(f"   Last Contacted: {contact.get('last_contacted')}")
    print(f"   Last Inbox Activity: {contact.get('last_inbox_activity')}")

# ============================================================
# RISK SCORING (NEW SAFETY LAYER)
# ============================================================

def get_risk_level(contact):

    inbox = contact.get("last_inbox_activity")
    contacted = contact.get("last_contacted")

    if inbox and inbox == contacted:
        return "MEDIUM (recent inbox match)"

    if inbox and not contacted:
        return "LOW (inbox only)"

    if not inbox and not contacted:
        return "UNKNOWN (no history)"

    return "LOW"

# ============================================================
# MAIN
# ============================================================

def run_review():

    queue = load_queue()

    if not queue:
        print("No contacts in queue.")
        return

    approved = []

    print("\n======================================")
    print("REVIEW QUEUE - APPROVAL REQUIRED")
    print("======================================")

    for i, contact in enumerate(queue, 1):

        print_contact(i, contact)

        print(f"   Risk Level: {get_risk_level(contact)}")

        while True:

            decision = input("\nApprove send? (y/n): ").strip().lower()

            if decision in ["y", "yes"]:
                approved.append(contact)
                print("→ APPROVED")
                break

            elif decision in ["n", "no"]:
                print("→ SKIPPED")
                break

            else:
                print("Please enter y or n.")

    # ========================================================
    # SAVE APPROVED LIST
    # ========================================================

    save_approved(approved)

    print("\n======================================")
    print("REVIEW COMPLETE")
    print("======================================")
    print(f"Approved: {len(approved)}")
    print(f"Rejected: {len(queue) - len(approved)}")
    print(f"Saved to: {APPROVED_FILE}")


# ============================================================

if __name__ == "__main__":
    run_review()