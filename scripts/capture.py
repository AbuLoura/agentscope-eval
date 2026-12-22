"""Capture the real local Streamlit UI. Requires optional Playwright and Chromium."""
import subprocess
import sys
import time
from pathlib import Path
from urllib.request import urlopen
from playwright.sync_api import sync_playwright

ROOT=Path(__file__).resolve().parent.parent
OUT=ROOT/"docs/screens"
URL="http://127.0.0.1:8572"
OUT.mkdir(parents=True,exist_ok=True)

def capture() -> None:
    server=subprocess.Popen([sys.executable,"-m","streamlit","run","dashboard.py",
        "--server.address=127.0.0.1","--server.port=8572","--server.headless=true"],cwd=ROOT)
    try:
        for _ in range(100):
            if server.poll() is not None:
                raise RuntimeError("Streamlit stopped before the browser opened.")
            try:
                with urlopen(URL+"/_stcore/health",timeout=1) as r:
                    if r.status==200:
                        break
            except OSError:
                time.sleep(.3)
        else:
            raise RuntimeError("Streamlit health check failed")
        with sync_playwright() as pw:
            browser=pw.chromium.launch()
            page=browser.new_page(viewport={"width":1512,"height":1180},device_scale_factor=1.25)
            page.goto(URL)
            page.get_by_role("heading",name="Overview",exact=True).wait_for()
            for title in ["Overview","Agent comparison","Failure analysis","Execution explorer","Languages"]:
                page.get_by_text(title,exact=True).first.click()
                page.get_by_role("heading",name=title,exact=True).wait_for()
                if title!="Execution explorer":
                    page.locator(".js-plotly-plot").first.wait_for()
                else:
                    # The selectbox can expose its current ID only as the input value.
                    # Check visible evidence that the expected trace and outcome rendered.
                    page.locator(".q").filter(has_text="INV-1027").wait_for()
                    page.get_by_text("Simulated send confirmed for INV-1027.", exact=True).wait_for()
                page.wait_for_timeout(1200)
                assert page.locator('[data-testid="stException"]').count()==0
                page.screenshot(path=OUT/(title.lower().replace(" ","-")+".png"),full_page=True)
            browser.close()
        preview=ROOT/"docs/Screenshots.md"
        preview.write_text("# Streamlit screenshots\n\n"+"\n\n".join(
            f"![{p.stem}](screens/{p.name})" for p in sorted(OUT.glob("*.png"))),encoding="utf-8")
    finally:
        server.terminate()
        server.wait(timeout=10)

if __name__=="__main__":
    capture()
