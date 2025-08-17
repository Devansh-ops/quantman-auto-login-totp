from __future__ import annotations
import pyotp
from playwright.sync_api import Page

def generate_totp(secret: str) -> str:
    return pyotp.TOTP(secret).now()

def try_fill_otp(page: Page, code: str) -> bool:
    singles = [
        'input#otp',
        'input[name="otp"]',
        'input[placeholder*="OTP" i]',
        'input[type="tel"]',
    ]
    for sel in singles:
        els = page.locator(sel)
        if els.count():
            try:
                els.first.fill(code)
                return True
            except Exception:
                pass
    # 6-box style
    boxes = page.locator('input[maxlength="1"]')
    try:
        if boxes.count() >= len(code):
            for i, ch in enumerate(code):
                boxes.nth(i).fill(ch)
            return True
    except Exception:
        pass
    return False
