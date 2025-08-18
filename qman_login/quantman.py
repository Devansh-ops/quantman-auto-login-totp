from __future__ import annotations
import re
from playwright.sync_api import Browser, Page

def open_quantman(browser: Browser, url: str) -> Page:
    ctx = browser.new_context()
    page = ctx.new_page()
    page.goto(url, timeout=60_000, wait_until="domcontentloaded")
    return page  # caller: page.context.close()

def select_broker(page: Page, broker_value: str, visible_name: str | None = None) -> None:
    """
    Opens the broker dropdown and selects an item by `a[value="<broker_value>"]`
    with a fallback to link/text match (e.g., 'Flattrade').
    """
    # open dropdown
    page.locator("#brokerDropdownMenuButton").first.click(timeout=10_000)
    # primary: by value attribute in .broker-options
    option = page.locator(f'.broker-options a[value="{broker_value.lower()}"]').first
    if option.count():
        option.click()
        return
    # fallback: by visible text (case-insensitive)
    if visible_name:
        page.locator(".broker-options a.dropdown-item", has_text=visible_name).first.click()
        return
    # last resort: any anchor with that text
    page.get_by_role("button", name=broker_value).first.click()

def click_login_with_broker(page: Page) -> None:
    # BEFORE (buggy): passed a lambda, Playwright tries to .replace() it → crash
    # page.get_by_role("button", name=lambda s: "login with broker" in s.lower()).first.click()

    # AFTER: use a case-insensitive regex or an exact string if you prefer
    btn = page.get_by_role("button", name=re.compile(r"login with broker", re.I)).first
    btn.click()

def wait_until_back_to_quantman(any_page: Page, timeout_ms: int = 20_000) -> None:
    any_page.wait_for_timeout(500)
    deadline = any_page.context._impl_obj._loop.time() + (timeout_ms / 1000)
    while any_page.context._impl_obj._loop.time() < deadline:
        for ctx in any_page.context.browser.contexts:
            for p in ctx.pages:
                try:
                    if "quantman" in p.title().lower():
                        return
                except Exception:
                    pass
        any_page.wait_for_timeout(400)
