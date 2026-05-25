from playwright.sync_api import sync_playwright
import json
from pathlib import Path
from datetime import datetime
import time
import pyperclip

from post_send_update import update_contact_after_send

APPROVED_FILE = "approved_outreach_queue.json"
CONTACTS_FILE = "contacts.json"

DRY_RUN = False
SLEEP_BETWEEN_SENDS = 3


# ============================================================
# UTIL
# ============================================================

def log(msg):
    print(f"[{datetime.now().strftime('%H:%M:%S')}] {msg}")


def load_json(path):
    if not Path(path).exists():
        return []
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def save_contacts(data):
    with open(CONTACTS_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)


def save_queue(queue):
    with open(APPROVED_FILE, "w", encoding="utf-8") as f:
        json.dump(queue, f, indent=2)


# ============================================================
# CRM LOOKUP
# ============================================================

def find_contact(contacts, full_name):
    return next((c for c in contacts if c.get("full_name") == full_name), None)


# ============================================================
# MESSAGE
# ============================================================

def build_message(contact):

    first_name = (
        contact.get("name")
        or contact.get("full_name", "").split(" ")[0]
    )

    lines = [
        f"Hi {first_name},",
        "",
        "Hope you're doing well. Let me know if you have any time to catch up.",
        "",
        "Stephen",
        "qsolutions360.com"
    ]

    return "\n".join(lines)


# ============================================================
# MESSAGE BUTTON
# ============================================================

def click_profile_message_button(page):
    log("Locating PROFILE Message button...")

    try:
        page.wait_for_timeout(1500)

        buttons = page.locator("main button, main a, main [role='button']")
        count = buttons.count()

        for i in range(count):
            el = buttons.nth(i)

            text = (el.inner_text() or "").lower()
            aria = (el.get_attribute("aria-label") or "").lower()

            if "message" not in text and "message" not in aria:
                continue

            if "compose" in aria:
                continue

            el.scroll_into_view_if_needed()
            el.click(force=True)

            log("PROFILE Message clicked")
            return True

    except Exception as e:
        log(f"[ERROR] message button scan failed: {e}")

    return False


# ============================================================
# GET ACTIVE MESSAGE BOX (SIMPLIFIED + STABLE)
# ============================================================

def get_message_box(page):
    log("Waiting for visible active message box...")

    try:
        page.wait_for_selector(
            "div.msg-form__contenteditable[contenteditable='true']",
            timeout=15000
        )

        boxes = page.locator(
            "div.msg-form__contenteditable[contenteditable='true']"
        )

        count = boxes.count()
        log(f"Message boxes found: {count}")

        best_box = None
        best_y = -1

        for i in range(count):
            box = boxes.nth(i)

            try:
                if not box.is_visible():
                    continue

                bounds = box.bounding_box()
                if not bounds:
                    continue

                aria = (box.get_attribute("aria-label") or "").lower()
                if "write a message" not in aria:
                    continue

                log(f"Box [{i}] bounds: {bounds}")

                # Pick the lowest visible composer on screen.
                # LinkedIn often keeps old composers higher/hidden.
                if bounds["y"] > best_y:
                    best_y = bounds["y"]
                    best_box = box

            except Exception as e:
                log(f"Skip box [{i}] error: {e}")

        if not best_box:
            log("[FAIL] No visible active message box found")
            return None

        log("Visible active message box selected")
        return best_box

    except Exception as e:
        log(f"[FAIL] Message box lookup failed: {e}")
        return None


# ============================================================
# SEND MESSAGE
# ============================================================

def send_message(page, contact):

    url = contact.get("linkedin_url")

    if not url:
        log("[SKIP] Missing URL")
        return False

    log(f"Opening: {contact.get('full_name')}")

    page.goto(url, wait_until="domcontentloaded")
    page.wait_for_timeout(5000)

    # ============================================================
    # OPEN MESSAGE WINDOW
    # ============================================================

    if not click_profile_message_button(page):
        log("[FAIL] Message button not found")
        return False

    page.wait_for_timeout(4000)

    # ============================================================
    # FIND ACTIVE OVERLAY
    # ============================================================

    try:
        log("Waiting for active message overlay...")

        overlays = page.locator("div.msg-overlay-conversation-bubble")

        overlay_count = overlays.count()

        log(f"Overlay windows found: {overlay_count}")

        active_overlay = None

        target_name = contact.get("full_name", "").lower()

        for i in reversed(range(overlay_count)):

            ov = overlays.nth(i)

            try:
                if not ov.is_visible():
                    continue

                overlay_text = ov.inner_text().lower()

                # CRITICAL SAFETY CHECK:
                # Only use an overlay that contains the intended user's name.
                if target_name not in overlay_text:
                    log(f"Skipping overlay [{i}] - does not match {contact.get('full_name')}")
                    continue

                box_count = ov.locator(
                    "div.msg-form__contenteditable[contenteditable='true']"
                ).count()

                if box_count > 0:
                    active_overlay = ov
                    log(f"Using overlay [{i}] for {contact.get('full_name')}")
                    break

            except Exception as e:
                log(f"Overlay [{i}] check failed: {e}")
                continue

        if not active_overlay:
            log(f"[SAFETY STOP] No message overlay matched {contact.get('full_name')}")
            return False

    except Exception as e:
        log(f"[FAIL] Overlay detection failed: {e}")
        return False

    # ============================================================
    # GET MESSAGE BOX
    # ============================================================

    try:
        box = active_overlay.locator(
            "div.msg-form__contenteditable[contenteditable='true']"
        ).first

        box.wait_for(state="visible", timeout=10000)

        log("Message box ready")

    except Exception as e:
        log(f"[FAIL] Message box failed: {e}")
        return False

    # ============================================================
    # TYPE MESSAGE
    # ============================================================

    try:
        log("Typing message...")

        msg = build_message(contact)

        # Put message on clipboard
        pyperclip.copy(msg)

        # Focus the active textbox using JavaScript, not Playwright click
        box.evaluate(
            """(el) => {
                el.focus();
                const range = document.createRange();
                range.selectNodeContents(el);
                range.collapse(false);

                const selection = window.getSelection();
                selection.removeAllRanges();
                selection.addRange(range);
            }"""
        )

        page.wait_for_timeout(500)

        # Paste into focused composer
        page.keyboard.press("Control+V")
        page.wait_for_timeout(1000)

        visible_text = box.inner_text().strip()

        if not visible_text:
            log("[FAIL] Message box is still empty")
            return False

        log("Message typed and visible")

    except Exception as e:
        log(f"[ERROR] typing failed: {e}")
        return False

    # ============================================================
    # SEND MESSAGE
    # ============================================================

    try:
        log("Sending message...")

        sent = box.evaluate(
            """(el) => {

                const form = el.closest("form");
                if (!form) return "NO_FORM";

                const btn = form.querySelector(
                    "button.msg-form__send-button[type='submit']"
                );

                if (!btn) return "NO_BUTTON";

                btn.removeAttribute("disabled");

                // REAL USER CLICK
                btn.click();

                return "CLICKED";
            }"""
        )

        log(f"Submit result: {sent}")

        if sent != "CLICKED":
            return False

        page.wait_for_timeout(5000)

        # If message box clears, send succeeded
        remaining = box.inner_text().strip()

        log(f"Remaining textbox content: '{remaining}'")

        if remaining == "":
            log(f"SENT CONFIRMED → {contact.get('full_name')}")
            return True

        log("[FAIL] Send clicked, but message still remains")
        return False

    except Exception as e:
        log(f"[ERROR] send failed: {e}")
        return False

# ============================================================
# MAIN
# ============================================================

approved_queue = load_json(APPROVED_FILE)
contacts = load_json(CONTACTS_FILE)

sent_log = []
remaining_queue = []

with sync_playwright() as p:
    context = p.chromium.launch_persistent_context(
        user_data_dir="linkedin_session",
        headless=False
    )

    page = context.pages[0]

    for contact in approved_queue:

        full_name = contact.get("full_name")
        crm_contact = find_contact(contacts, full_name)

        if not crm_contact:
            continue

        success = send_message(page, crm_contact)

        if success:
            update_contact_after_send(full_name)
            sent_log.append(full_name)
        else:
            # keep in queue for retry
            remaining_queue.append(contact)

        time.sleep(SLEEP_BETWEEN_SENDS)

    context.close()


# overwrite queue so duplicates never re-run
save_queue(remaining_queue)

print("\nDONE")
print("Sent:", len(sent_log))