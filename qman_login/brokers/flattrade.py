from __future__ import annotations

from playwright.sync_api import TimeoutError as PWTimeout, Browser, Page
from qman_login.brokers.base import BrokerResult
from qman_login.quantman import (
    open_quantman,
    click_broker_and_get_auth_page,
    wait_until_back_to_quantman,
)
from qman_login.util.otp import generate_totp, try_fill_otp
from qman_login.util.io import safe_screenshot


class Driver:
    """
    Quantman -> click Flattrade -> complete broker auth (PIN or TOTP) -> back to Quantman.
    Reads generic creds via settings.get_creds("FLATTRADE").
    """
    name = "FLATTRADE"
    quantman_button_selector = "#flattrade-user-auth"

    def run(self, browser: Browser, settings) -> BrokerResult:
        creds = settings.get_creds(self.name)

        if not creds.USER or not creds.PASSWORD:
            return BrokerResult(
                broker=self.name,
                ok=False,
                error="Missing USER/PASSWORD (set FLATTRADE_USER|PASSWORD, or generic USER|PASSWORD if only one broker).",
            )

        root_page: Page | None = None
        auth_page: Page | None = None

        try:
            # 1) Open Quantman login
            root_page = open_quantman(browser, settings.QUANTMAN_SIGN_IN_URL)

            # 2) Click Flattrade tile/button (popup or inline auth)
            auth_page = click_broker_and_get_auth_page(root_page, self.quantman_button_selector)

            # 3) Client ID
            client = auth_page.locator("#flattrade-client-id")
            if not client.count():
                client = auth_page.get_by_role("textbox", name="Client").or_(
                    auth_page.locator('input[placeholder*="Client" i]')
                )
            client.first.fill(creds.USER, timeout=10_000)

            # Next / Continue
            next_btn = auth_page.locator("#btn-flattrade")
            if next_btn.count():
                next_btn.first.click()
            else:
                auth_page.get_by_role("button", name=r"/next|continue|login/i").first.click()

            # 4) Password (and some flows require user again)
            auth_page.wait_for_selector("#pwd", timeout=15_000)
            auth_page.fill("#pwd", creds.PASSWORD)

            txts = auth_page.locator('input[type="text"]')
            if txts.count():
                try:
                    txts.first.fill(creds.USER, timeout=2_000)
                except Exception:
                    pass

            # 5) TOTP or PIN
            if creds.TOTP_ENABLED and creds.TOTP_SECRET:
                code = generate_totp(creds.TOTP_SECRET)
                filled = try_fill_otp(auth_page, code)
                if not filled:
                    for sel in ("#otp", 'input[name="otp"]', 'input[placeholder*="OTP" i]'):
                        try:
                            auth_page.fill(sel, code)
                            filled = True
                            break
                        except Exception:
                            pass
                if not filled:
                    raise RuntimeError("Could not locate OTP input(s).")
            else:
                if not creds.PIN:
                    return BrokerResult(self.name, ok=False, error="PIN missing (or set TOTP_SECRET & TOTP_ENABLED=true)")
                try:
                    auth_page.fill("#pan", creds.PIN)
                except Exception:
                    auth_page.locator('input[placeholder*="PIN" i], input[name*="pin" i]').first.fill(creds.PIN)

            # 6) Submit
            submit = auth_page.locator("#sbmt")
            if submit.count():
                submit.first.click()
            else:
                auth_page.get_by_role("button", name=r"/submit|login|sign in/i").first.click()

            # 7) Wait for return to Quantman
            wait_until_back_to_quantman(auth_page, timeout_ms=20_000)

            return BrokerResult(self.name, ok=True)

        except PWTimeout as e:
            shot = safe_screenshot(auth_page or root_page, f"{self.name.lower()}-timeout")
            return BrokerResult(self.name, ok=False, error=f"Timeout: {e}", screenshot=shot)
        except Exception as e:
            shot = safe_screenshot(auth_page or root_page, f"{self.name.lower()}-error")
            return BrokerResult(self.name, ok=False, error=str(e), screenshot=shot)
        finally:
            try:
                if root_page:
                    root_page.context.close()
            except Exception:
                pass
