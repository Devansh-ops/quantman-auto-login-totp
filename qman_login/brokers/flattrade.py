from __future__ import annotations

import re
from playwright.sync_api import TimeoutError as PWTimeout, Browser, Page
from qman_login.brokers.base import BrokerResult
from qman_login.quantman import (
    open_quantman,
    select_broker,
    click_login_with_broker,
    wait_until_back_to_quantman,
    stop_tracing,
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

        from qman_login.util.io import StepShooter  # local import to avoid cycles
        shooter = StepShooter(self.name, enabled=settings.DEBUG_SHOTS)
        shots: list[str] = []
        trace_out: str | None = None
        
        root: Page | None = None
        auth_page: Page | None = None

        try:
            # 1) Open Quantman sign-in
            root = open_quantman(browser, settings.QUANTMAN_SIGN_IN_URL)
            
            s = shooter.shot(root, "01-quantman-opened");  shots.append(s or "")
            
            # 2) Select broker in dropdown and click "Login with broker"
            select_broker(root, broker_value="flattrade", visible_name="Flattrade")
            s = shooter.shot(root, "02-broker-selected");  shots.append(s or "")
            click_login_with_broker(root)
            s = shooter.shot(root, "03-click-login-with-broker"); shots.append(s or "")

            # 3) Same-window Flattrade modal → fill client id and click Login (expect popup)
            root.wait_for_selector("#flattrade-client-id", timeout=15_000)
            root.fill("#flattrade-client-id", creds.USER)
            s = shooter.shot(root, "04-clientid-filled"); shots.append(s or "")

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
            s = shooter.shot(root, "05-after-modal-login-click"); shots.append(s or "")

            auth_page = pop_info.value  # 4) Now in NEW WINDOW (popup)
            auth_page.wait_for_load_state("domcontentloaded")
            s = shooter.shot(auth_page, "06-popup-opened"); shots.append(s or "")

            # --- POPUP FIELDS ---

            # 1) User ID (Vuetify label → dynamic input id; use label for reliability)
            try:
                auth_page.get_by_label("User ID", exact=False).fill(creds.USER, timeout=10_000)
            except Exception:
                # fallback: first visible text input near top
                auth_page.locator('input[type="text"]').first.fill(creds.USER)
            
            s = shooter.shot(auth_page, "07-userid-filled"); shots.append(s or "")

            # 2) Password
            auth_page.wait_for_selector("#pwd", timeout=15_000)
            auth_page.fill("#pwd", creds.PASSWORD)
            s = shooter.shot(auth_page, "08-password-filled"); shots.append(s or "")

            # 3) TOTP/OTP or PIN goes to #pan (label shows "TOTP/OTP")
            if creds.TOTP_ENABLED and creds.TOTP_SECRET:
                code = generate_totp(creds.TOTP_SECRET)
                auth_page.fill("#pan", code)
                s = shooter.shot(auth_page, "09-otp-filled"); shots.append(s or "")
            else:
                if not creds.PIN:
                    return BrokerResult(self.name, ok=False,
                                        error="PIN missing (or set TOTP_SECRET & TOTP_ENABLED=true)")
                auth_page.fill("#pan", creds.PIN)
                s = shooter.shot(auth_page, "09-pin-filled"); shots.append(s or "")

            # 4) Submit
            submit = auth_page.locator("#sbmt")
            if submit.count():
                submit.first.click()
            else:
                auth_page.get_by_role("button", name=r"/login|submit|sign in/i").first.click()
            
            s = shooter.shot(auth_page, "10-submit-clicked"); shots.append(s or "")

            # Close/return and verify Quantman is active again
            try:
                auth_page.wait_for_close(timeout=15_000)
            except Exception:
                pass
            
            qm_page = wait_until_back_to_quantman(root, timeout_ms=20_000)
            if settings.TRACE:
                # save tracing from the root context
                trace_out = stop_tracing(root, self.name)
            
            # Give Quantman time to settle, or wait for a specific element if provided
            target = qm_page or root
            try:
                if settings.SUCCESS_READY_SELECTOR:
                    target.wait_for_selector(
                        settings.SUCCESS_READY_SELECTOR,
                        timeout=settings.SUCCESS_READY_TIMEOUT_MS
                    )
                else:
                    target.wait_for_timeout(settings.SUCCESS_SETTLE_MS)
            except Exception:
                # Non-fatal: we still proceed to screenshot
                pass

            success_shot = None
            if settings.SCREENSHOT_ON_SUCCESS:
                # Prefer the detected Quantman page, fall back to the root page
                success_shot = shooter.shot(target, "11-success-quantman")

            return BrokerResult(
                self.name, ok=True,
                screenshot_success=success_shot,
                debug_shots=[p for p in shots if p],
                trace_path=trace_out,
            )

        except PWTimeout as e:
            shot = safe_screenshot(auth_page or root, f"{self.name.lower()}-timeout")
            return BrokerResult(self.name, ok=False, error=f"Timeout: {e}",
                                screenshot_error=shot, debug_shots=[p for p in shots if p],
                                trace_path=(stop_tracing(root, self.name) if (root and settings.TRACE) else None))
        except Exception as e:
            shot = safe_screenshot(auth_page or root, f"{self.name.lower()}-error")
            return BrokerResult(self.name, ok=False, error=str(e),
                                screenshot_error=shot, debug_shots=[p for p in shots if p],
                                trace_path=(stop_tracing(root, self.name) if (root and settings.TRACE) else None))
        finally:
            try:
                if root:
                    root.context.close()
            except Exception:
                pass
