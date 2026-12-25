"""Automated end-to-end verification and screenshot capture via Playwright Chrome."""

from __future__ import annotations

import sys
import threading
import time
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT_DIR = Path(__file__).resolve().parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from server import create_server


def run_playwright_verification() -> None:
    screenshots_dir = ROOT_DIR / "screenshots"
    screenshots_dir.mkdir(parents=True, exist_ok=True)

    server = create_server("127.0.0.1", 0)
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    base_url = f"http://127.0.0.1:{port}"

    console_errors = []
    page_errors = []
    failed_requests = []

    try:
        with sync_playwright() as p:
            try:
                browser = p.chromium.launch(channel="chrome", headless=True)
            except Exception:
                browser = p.chromium.launch(headless=True)

            context = browser.new_context(viewport={"width": 1440, "height": 900}, device_scale_factor=2)
            page = context.new_page()

            page.on("console", lambda msg: console_errors.append(msg.text) if msg.type == "error" else None)
            page.on("pageerror", lambda err: page_errors.append(str(err)))
            page.on("requestfailed", lambda req: failed_requests.append(f"{req.url}: {req.failure}"))

            page.goto(base_url, wait_until="networkidle")
            page.wait_for_selector("#resultsTableWrap table")
            time.sleep(0.4)

            # 1. Default scenario: EPU -> Cho Nghia Tan (A* visited nodes)
            banner_text = page.locator("#statusBanner").inner_text()
            assert "1.863,3 m" in banner_text, f"Unexpected banner: {banner_text}"
            page.evaluate("document.querySelector('.sidebar').scrollTop = 0")
            page.screenshot(path=str(screenshots_dir / "01_epu_cho_nghia_tan_astar.png"))

            # 2. Switch visited node inspection to Dijkstra to contrast search space
            page.locator('#visitedAlgoBtns button[data-v="dijkstra"]').click()
            time.sleep(0.35)
            page.evaluate("document.querySelector('.sidebar').scrollTop = 180")
            page.screenshot(path=str(screenshots_dir / "02_epu_cho_nghia_tan_dijkstra_visited.png"))

            # Reset visited inspect back to A* for subsequent scenarios
            page.locator('#visitedAlgoBtns button[data-v="astar"]').click()

            # 3. Scenario S6: BFS longer than Dijkstra/A* (EPU -> Nguyen Binh Khiem)
            page.select_option("#selectScenario", "S6_bfs_longer")
            page.wait_for_function(
                "() => document.querySelector('#statusBanner').innerText.includes('1.467,7 m')"
            )
            time.sleep(0.4)
            insight_text = page.locator("#insightWrap").inner_text()
            assert "Lưu ý BFS" in insight_text, f"Missing BFS divergence warning: {insight_text}"
            page.evaluate("document.querySelector('.sidebar').scrollTop = 140")
            page.screenshot(path=str(screenshots_dir / "03_bfs_longer_than_dijkstra.png"))

            # 4. Scenario S4a -> Click Swap button to demonstrate oneway detour S4b
            page.select_option("#selectScenario", "S4a_oneway_forward")
            page.wait_for_function(
                "() => document.querySelector('#statusBanner').innerText.includes('138,3 m')"
            )
            time.sleep(0.3)
            page.evaluate("document.querySelector('.sidebar').scrollTop = 140")
            page.screenshot(path=str(screenshots_dir / "04a_oneway_forward.png"))

            page.click("#btnSwap")
            page.wait_for_function(
                "() => document.querySelector('#statusBanner').innerText.includes('996,1 m')"
            )
            time.sleep(0.35)
            page.evaluate("document.querySelector('.sidebar').scrollTop = 140")
            page.screenshot(path=str(screenshots_dir / "04b_oneway_reverse_swap.png"))

            # 5. Scenario S5: Unreachable directed pair in WCC-0
            page.select_option("#selectScenario", "S5_unreachable")
            page.wait_for_function(
                "() => document.querySelector('#statusBanner').classList.contains('fail')"
            )
            time.sleep(0.35)
            page.evaluate("document.querySelector('.sidebar').scrollTop = 140")
            page.screenshot(path=str(screenshots_dir / "05_unreachable_oneway_scc.png"))

            # 6. Interactive map click-to-snap test (clear, zoom/fit, click two off-road points)
            page.click("#btnClear")
            page.click("#btnFit")
            time.sleep(0.25)

            box = page.locator("#mapCanvas").bounding_box()
            assert box is not None
            # Click point A (near EPU campus) and point B (east side / Nghia Do - Nghia Tan)
            page.mouse.click(box["x"] + box["width"] * 0.34, box["y"] + box["height"] * 0.45)
            page.wait_for_function(
                "() => document.querySelector('#snapTagStart').classList.contains('snapped')"
            )
            page.mouse.click(box["x"] + box["width"] * 0.72, box["y"] + box["height"] * 0.62)
            page.wait_for_function(
                "() => document.querySelector('#snapTagGoal').classList.contains('snapped') && document.querySelector('#resultsTableWrap table') !== null"
            )
            time.sleep(0.4)
            snap_a = page.locator("#snapTagStart").inner_text()
            snap_b = page.locator("#snapTagGoal").inner_text()
            assert snap_a.startswith("Snap ") and snap_b.startswith("Snap "), (snap_a, snap_b)
            page.evaluate("document.querySelector('.sidebar').scrollTop = 0")
            page.screenshot(path=str(screenshots_dir / "06_interactive_click_snap.png"))

            browser.close()
    finally:
        server.shutdown()
        server.server_close()

    assert not console_errors, f"Browser console errors detected: {console_errors}"
    assert not page_errors, f"Uncaught page errors detected: {page_errors}"
    assert not failed_requests, f"Failed network requests detected: {failed_requests}"
    print("Playwright Chrome verification passed with 0 console/page/network errors.")
    print(f"Screenshots saved to: {screenshots_dir}")


if __name__ == "__main__":
    run_playwright_verification()
