from playwright.sync_api import sync_playwright

with sync_playwright() as p:

    context = p.chromium.launch_persistent_context(
        user_data_dir="linkedin_session",
        headless=False
    )

    page = context.pages[0]  # IMPORTANT: reuse existing tab

    page.goto("https://www.linkedin.com/feed/")

    input("Press ENTER to close...")