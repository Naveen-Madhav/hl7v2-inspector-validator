"""Visit the deployed Streamlit app and confirm its workspace renders."""

from datetime import UTC, datetime
from time import monotonic, sleep

from playwright.sync_api import Error, Page, sync_playwright

APP_URL = "https://hl7v2-inspector-validator.streamlit.app/"
APP_TITLE = "Message Inspector"
WAKE_BUTTON = "Yes, get this app back up!"
WAKE_CHECK_SECONDS = 60
VISIT_TIMEOUT_SECONDS = 180
MAX_RETRIES = 3
RETRY_DELAY_SECONDS = 30


def log(message: str) -> None:
    print(f"[{datetime.now(UTC).isoformat(timespec='seconds')}] {message}", flush=True)


def wait_for_app(page: Page) -> None:
    started = monotonic()
    deadline = started + VISIT_TIMEOUT_SECONDS
    page.goto(APP_URL, wait_until="commit", timeout=WAKE_CHECK_SECONDS * 1000)
    wake_deadline = monotonic() + WAKE_CHECK_SECONDS
    wake_clicked = False

    while monotonic() < deadline:
        # Cloud may display the wake screen or workspace in an iframe.
        for frame in page.frames:
            try:
                heading = frame.get_by_role("heading", name=APP_TITLE, exact=True)
                editor = frame.get_by_role("textbox", name="HL7 message", exact=True)
                if heading.is_visible() and editor.is_visible():
                    if not wake_clicked:
                        log("App asleep: no. Wake button clicked: no.")
                    log(f"Success: {APP_TITLE} heading and HL7 message editor are visible.")
                    return

                if wake_clicked or monotonic() >= wake_deadline:
                    continue
                wake_button = frame.get_by_role("button", name=WAKE_BUTTON, exact=True)
                if not wake_button.is_visible():
                    continue
            except Error as error:
                # Cloud can replace the frame while a visibility check is in progress.
                if frame.is_detached() or "Execution context was destroyed" in error.message:
                    continue
                raise

            log("App asleep: yes. Clicking the wake button.")
            wake_button.click(timeout=max(1, (deadline - monotonic()) * 1000))
            wake_clicked = True
            log("Wake button clicked: yes. Waiting for the workspace.")
            break

        sleep(0.5)

    if not wake_clicked:
        log("App asleep: unknown. Wake button clicked: no.")
    raise TimeoutError(f"Workspace did not render within {VISIT_TIMEOUT_SECONDS} seconds.")


def main() -> int:
    with sync_playwright() as playwright:
        for attempt in range(1, MAX_RETRIES + 2):
            log(f"Attempt {attempt}/{MAX_RETRIES + 1}: opening {APP_URL}")
            try:
                browser = playwright.chromium.launch(headless=True)
                try:
                    wait_for_app(browser.new_page())
                finally:
                    browser.close()
                return 0
            except (Error, TimeoutError) as error:
                log(f"Attempt {attempt} failed: {error}")

            if attempt <= MAX_RETRIES:
                log(f"Retrying in {RETRY_DELAY_SECONDS} seconds.")
                sleep(RETRY_DELAY_SECONDS)

    log("Failure: the Streamlit workspace did not load after all attempts.")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
