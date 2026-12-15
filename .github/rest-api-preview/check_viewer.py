# /// script
# requires-python = ">=3.10"
# dependencies = ["playwright"]
# ///
"""Run with uv run check_viewer.py <rest-api.html> against a Projections export and Chrome."""

import sys
from pathlib import Path

from playwright.sync_api import Route, expect, sync_playwright


def check_viewer(*, report: Path) -> None:
    viewer = Path(__file__).with_name("index.html")
    address = "https://arize-ai.github.io/phoenix/previews/?pr=42&v="
    source = (
        "https://raw.githubusercontent.com/Arize-ai/phoenix/rest-api-preview-42/rest-api.html?v="
    )
    headers = {"Access-Control-Allow-Origin": "*"}

    def serve_report(route: Route) -> None:
        if route.request.url == source + "first":
            route.fulfill(path=report, headers=headers)
        elif route.request.url == source + "second":
            route.fulfill(
                body="<body><script>document.body.textContent=window.origin</script>",
                headers=headers,
            )
        else:
            route.fulfill(status=404, headers=headers)

    with sync_playwright() as runtime:
        browser = runtime.chromium.launch(channel="chrome")
        page = browser.new_page()
        page.route("https://arize-ai.github.io/**", lambda route: route.fulfill(path=viewer))
        page.route("https://raw.githubusercontent.com/**", serve_report)
        page.goto(address + "first")
        frame = page.frame_locator("iframe").first
        expect(
            frame.frame_locator("iframe").first.get_by_text("Routes", exact=True)
        ).to_be_visible()
        frame.get_by_text("Side by side", exact=True).click()
        frame.get_by_text("All", exact=True).first.click()
        page.goto(address + "second")
        expect(frame.locator("body")).to_have_text("null")
        page.goto(address + "removed")
        expect(page.get_by_role("status")).to_contain_text("unavailable")
        browser.close()


if __name__ == "__main__":
    check_viewer(report=Path(sys.argv[1]).resolve())
