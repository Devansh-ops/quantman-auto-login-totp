from __future__ import annotations

import re
from playwright.sync_api import TimeoutError as PWTimeout, Browser, Page
from qman_login.brokers.base import BrokerResult
from qman_login.quantman import (
    open_quantman,
    select_broker,
    click_login_with_broker,
    wait_until_back_to_quantman,
)
from qman_login.util.otp import generate_totp, try_fill_otp
from qman_login.util.io import safe_screenshot


class Driver:
    """
    Flow:
      1) Quantman sign-in → choose 'Flattrade' in dropdown → click 'Login with broker'
      2) Same-window modal: fill Client ID (#flattrade-client-id) → click Login (often #btn-flattrade)
      3) A NEW POPUP window opens for Flattrade auth: password + PIN/TOTP → Submit (#sbmt)
      4) Wait until we're back at a Quantman page
    """
    name = "FLATTRADE"

    def run(self, browser: Browser, settings) -> BrokerResult:
        creds = settings.get_creds(self.name)
        if not creds.USER or not creds.PASSWORD:
            return BrokerResult(
                broker=self.name,
                ok=False,
                error="Missing USER/PASSWORD (set FLATTRADE_* or generic when running one broker).",
            )

        root: Page | None = None
        auth_page: Page | None = None

        try:
            # 1) Open Quantman sign-in
            root = open_quantman(browser, settings.QUANTMAN_SIGN_IN_URL)

            # 2) Select broker in dropdown and click "Login with broker"
            select_broker(root, broker_value="flattrade", visible_name="Flattrade")
            click_login_with_broker(root)

            # 3) Same-window Flattrade modal → fill client id and click Login (expect popup)
            root.wait_for_selector("#flattrade-client-id", timeout=15_000)
            root.fill("#flattrade-client-id", creds.USER)

            # Some UIs label the button as 'Login' inside the modal
            login_btn = None
            for sel in ("#btn-flattrade",):
                loc = root.locator(sel)
                if loc.count():
                    login_btn = loc.first
                    break
            if not login_btn:
                login_btn = root.get_by_role("button", name=re.compile(r"login", re.I)).first

            with root.expect_popup() as pop_info:
                login_btn.click()

            auth_page = pop_info.value  # 4) Now in NEW WINDOW (popup)
            auth_page.wait_for_load_state("domcontentloaded")

            # --- POPUP FIELDS ---

            # 1) User ID (Vuetify label → dynamic input id; use label for reliability)
            try:
                auth_page.get_by_label("User ID", exact=False).fill(creds.USER, timeout=10_000)
            except Exception:
                # fallback: first visible text input near top
                auth_page.locator('input[type="text"]').first.fill(creds.USER)

            # 2) Password
            auth_page.wait_for_selector("#pwd", timeout=15_000)
            auth_page.fill("#pwd", creds.PASSWORD)

            # 3) TOTP/OTP or PIN goes to #pan (label shows "TOTP/OTP")
            if creds.TOTP_ENABLED and creds.TOTP_SECRET:
                code = generate_totp(creds.TOTP_SECRET)
                auth_page.fill("#pan", code)
            else:
                if not creds.PIN:
                    return BrokerResult(self.name, ok=False,
                                        error="PIN missing (or set TOTP_SECRET & TOTP_ENABLED=true)")
                auth_page.fill("#pan", creds.PIN)

            # 4) Submit
            submit = auth_page.locator("#sbmt")
            if submit.count():
                submit.first.click()
            else:
                auth_page.get_by_role("button", name=r"/login|submit|sign in/i").first.click()

            # Close/return and verify Quantman is active again
            try:
                auth_page.wait_for_close(timeout=15_000)
            except Exception:
                pass
            wait_until_back_to_quantman(root, timeout_ms=20_000)
            return BrokerResult(self.name, ok=True)

        except PWTimeout as e:
            shot = safe_screenshot(auth_page or root, f"{self.name.lower()}-timeout")
            return BrokerResult(self.name, ok=False, error=f"Timeout: {e}", screenshot=shot)
        except Exception as e:
            shot = safe_screenshot(auth_page or root, f"{self.name.lower()}-error")
            return BrokerResult(self.name, ok=False, error=str(e), screenshot=shot)
        finally:
            try:
                if root:
                    root.context.close()
            except Exception:
                pass
