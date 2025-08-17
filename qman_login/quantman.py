from __future__ import annotations
from playwright.sync_api import Browser, Page

def open_quantman(browser: Browser, url: str) -> Page:
    ctx = browser.new_context()
    page = ctx.new_page()
    page.goto(url, timeout=60_000, wait_until="domcontentloaded")
    return page  # caller: page.context.close()

def click_broker_and_get_auth_page(page: Page, broker_selector: str) -> Page:
    # If a popup opens, use it; otherwise remain inline
    with page.expect_popup() as maybe_popup:
        page.locator(broker_selector).first.click(timeout=10_000)
    try:
        return maybe_popup.value
    except Exception:
        return page

def wait_until_back_to_quantman(any_page: Page, timeout_ms: int = 20_000) -> None:
    any_page.wait_for_timeout(500)
    deadline = any_page.context._impl_obj._loop.time() + (timeout_ms/1000)
    while any_page.context._impl_obj._loop.time() < deadline:
        for ctx in any_page.context.browser.contexts:
            for p in ctx.pages:
                try:
                    if "quantman" in p.title().lower():
                        return
                except Exception:
                    pass
        any_page.wait_for_timeout(400)
