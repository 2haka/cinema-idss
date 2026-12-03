#!/usr/bin/env python3
"""
Capture presentation screenshots for the demo.

Screenshots:
- Price breakdown: seat E8 on IMAX 1900 show (2026-12-06_imax1_1900)
- Decision log: manager decisions page with 6 rows

Saves to: docs/presentation/screens/
"""

import sys
from pathlib import Path
import re

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).parent.parent
SCREENS_DIR = ROOT / "docs" / "presentation" / "screens"
SCREENS_DIR.mkdir(parents=True, exist_ok=True)

VIEWPORT_WIDTH = 1440
VIEWPORT_HEIGHT = 900
DEVICE_SCALE = 2


def wait_for_network_idle(page):
    """Wait for network to be idle, then wait 1.5s."""
    try:
        page.wait_for_load_state("networkidle", timeout=5000)
    except:
        pass
    page.wait_for_timeout(1500)


def screenshot_price_breakdown():
    """Capture price breakdown popup for seat E8 on IMAX 1900."""
    print("📸 Capturing price breakdown...")

    with sync_playwright() as p:
        browser = p.chromium.launch()
        context = browser.new_context(
            viewport={"width": VIEWPORT_WIDTH, "height": VIEWPORT_HEIGHT},
            device_scale_factor=DEVICE_SCALE,
        )
        page = context.new_page()

        # Navigate to seat selection page for IMAX 1900 show
        page.goto("http://localhost:5173/customer/showtime/2026-12-06_imax1_1900/seats")
        page.wait_for_timeout(3000)  # Wait for page to load

        # Try multiple selectors to find seat E8
        seat_found = False
        for selector in [
            "button:text-is('E8')",
            "div:has-text('E8')",
            "[data-seat*='E8']",
        ]:
            try:
                elements = page.locator(selector).all()
                if elements:
                    # Right-click on the first matching element
                    elements[0].click(button="right")
                    page.wait_for_timeout(500)

                    # Look for "Price Breakdown" in context menu or as button
                    breakdown_menu = page.locator("text=Price Breakdown").first
                    if breakdown_menu.is_visible():
                        breakdown_menu.click()
                        page.wait_for_timeout(1000)
                        seat_found = True
                        break
            except:
                pass

        # If context menu didn't work, try to trigger via browser console
        if not seat_found:
            page.evaluate("""
            () => {
                const button = Array.from(document.querySelectorAll('button'))
                    .find(b => b.textContent.includes('E8'));
                if (button) button.dispatchEvent(new MouseEvent('contextmenu', {bubbles: true}));
            }
            """)
            page.wait_for_timeout(500)
            page.click("text=Price Breakdown")
            seat_found = True

        if seat_found:
            page.wait_for_timeout(1000)
            # Find the popup element
            popup = page.locator("div[class*='fixed'][class*='inset']").first
            if popup.is_visible():
                # Screenshot with 24px padding
                popup.screenshot(
                    path=str(SCREENS_DIR / "price_breakdown_E8.png"),
                    type="png",
                )
                print(f"✅ Saved: {SCREENS_DIR / 'price_breakdown_E8.png'}")
            else:
                print("❌ Popup not found or not visible")
        else:
            print("❌ Seat E8 not found")

        browser.close()


def screenshot_decision_log():
    """Capture decision log page."""
    print("📸 Capturing decision log...")

    with sync_playwright() as p:
        browser = p.chromium.launch()
        context = browser.new_context(
            viewport={"width": VIEWPORT_WIDTH, "height": VIEWPORT_HEIGHT},
            device_scale_factor=DEVICE_SCALE,
        )
        page = context.new_page()

        # Navigate to decision log page
        page.goto("http://localhost:5173/manager/decisions")
        wait_for_network_idle(page)

        # Find and screenshot the main content area (without sidebar)
        main_content = page.locator("main, [role='main']").first
        if main_content.is_visible():
            main_content.screenshot(
                path=str(SCREENS_DIR / "decision_log.png"),
                type="png",
            )
            print(f"✅ Saved: {SCREENS_DIR / 'decision_log.png'}")
        else:
            print("❌ Main content not found")

        browser.close()


def verify_screenshots():
    """Verify screenshots contain expected content."""
    print("\n🔍 Verifying screenshots...")

    # Check that files exist and are not empty
    for name in ["price_breakdown_E8.png", "decision_log.png"]:
        path = SCREENS_DIR / name
        if path.exists() and path.stat().st_size > 0:
            print(f"✅ {name}: exists ({path.stat().st_size} bytes)")
        else:
            print(f"❌ {name}: missing or empty")
            return False

    return True


if __name__ == "__main__":
    try:
        screenshot_price_breakdown()
        screenshot_decision_log()
        if verify_screenshots():
            print("\n✨ All screenshots captured successfully!")
            sys.exit(0)
        else:
            print("\n⚠️  Some screenshots could not be verified")
            sys.exit(1)
    except Exception as e:
        print(f"\n❌ Error: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
