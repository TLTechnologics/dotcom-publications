"""Browser regressions against a fresh SQLite database and local production build."""
import json
import os
import secrets
import shutil
import socket
import subprocess
import sys
import tempfile
import time
from contextlib import ExitStack
from pathlib import Path
from urllib.request import urlopen

from playwright.sync_api import expect, sync_playwright

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

def free_port():
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]

def wait_ready(process, url):
    for _ in range(150):
        if process.poll() is not None:
            raise RuntimeError(f"Local service exited with {process.returncode}")
        try:
            with urlopen(url, timeout=1):
                return
        except OSError:
            time.sleep(.2)
    raise TimeoutError(url)

def stop(process):
    process.terminate()
    process.wait(timeout=15)

def exercise(browser, origin, w, h, password):
    context = browser.new_context(viewport={"width":w, "height":h}, reduced_motion="reduce")
    context.route("**/*", lambda route: route.continue_() if route.request.url.startswith(origin + "/") else route.abort())
    page = context.new_page()
    page.set_default_timeout(8000)
    page.on("pageerror", lambda err: print("Browser error:", err, flush=True))
    def go(path):
        page.goto(origin + path)
    def button(name):
        return page.get_by_role("button", name=name, exact=True)
    def register(email):
        page.get_by_label("Full name").fill("Synthetic Reader")
        page.get_by_label("Email address").fill(email)
        button("Continue").click()
        page.get_by_label("Create password", exact=True).fill(password)
        page.get_by_label("Confirm password", exact=True).fill(password)
        button("Create account").click()
    if w == 1280:
        page.emulate_media(reduced_motion="no-preference")
        go("/login")
        assert page.locator(".admin-entry-inside").evaluate("node => node.inert")
        opener = button("Open sign-in form")
        opener.focus()
        page.keyboard.press("Enter")
        expect(page.get_by_label("Email or username")).to_be_focused()
        page.emulate_media(reduced_motion="reduce")
    go("/books")
    button("View details for Fixture Book 01").wait_for()
    button("Next page").click()
    if w == 1280:
        page.get_by_label("Subject", exact=True).select_option(label="Synthetic science")
        page.get_by_label("Sort books", exact=True).select_option("high")
        expect(page.locator(".tb-entry-main").first).to_have_accessible_name("View details for Fixture Book 24")
        page.get_by_label("Subject", exact=True).select_option("")
    search = page.get_by_role("searchbox")
    search.fill("Fixture Book 25")
    button("View details for Fixture Book 25").click()
    dialog = page.get_by_role("dialog", name="Book details")
    expect(dialog).to_be_visible()
    page.keyboard.press("Tab")
    assert page.evaluate("document.activeElement.closest('dialog') !== null")
    page.keyboard.press("Escape")
    expect(dialog).to_have_count(0)
    button("View details for Fixture Book 25").click()
    expect(dialog.get_by_text("Cover unavailable", exact=True).first).to_be_visible()
    page.get_by_label("Purchase quantity").fill("2")
    if w == 1280:
        button("View description").last.click()
        preview = page.get_by_role("dialog", name="Book description")
        expect(preview).to_be_visible()
        page.keyboard.press("Escape")
        expect(dialog).to_be_visible()
    button("Add to cart").click()
    button("Open cart, 2 items").click()
    expect(page.get_by_role("dialog", name="Shopping cart")).to_contain_text("₹990")
    if w == 1280:
        button("Decrease quantity of Fixture Book 25").click()
        expect(page.get_by_text("1 item", exact=True)).to_be_visible()
        button("Increase quantity of Fixture Book 25").click()
    button("Continue to checkout").click()
    page.get_by_role("button",name="New here? Create a reader account").click()
    email = f"reader-{w}@example.test"
    register(email)
    page.wait_for_url("**/checkout")
    checkout = page.get_by_role("dialog", name="Checkout")
    expect(checkout).to_contain_text("2 copies of 1 title")
    for key,value in {"phone":"9876543210","address":"10 Fixture Road","city":"Test City","state":"Test State","pincode":"110001"}.items():
        page.locator("#checkout-" + key).fill(value)
    place = button("Confirm order (₹990)")
    page.route("**/api/orders", lambda route: route.abort())
    place.click()
    expect(checkout).to_contain_text("Your cart has been kept")
    assert page.evaluate("JSON.parse(localStorage.dotcom_cart)[0].quantity") == 2
    assert not checkout.get_by_text("Order confirmed", exact=True).count()
    page.unroute("**/api/orders")
    if w == 1280:
        # A late catalogue edit requires a second explicit confirmation.
        from backend.app.core.database import SessionLocal
        from backend.app.models.models import Book
        with SessionLocal() as db:
            db.get(Book, 25).selling_price = 496
            db.commit()
        place.click()
        expect(checkout).to_contain_text("Review your updated cart")
        expect(button("Confirm order (₹992)")).to_be_visible()
        with SessionLocal() as db:
            db.get(Book, 25).selling_price = 495
            db.commit()
        button("Confirm order (₹992)").click()
        expect(place).to_be_visible()
    place.click()
    expect(checkout).to_contain_text("Order confirmed")
    assert page.evaluate("JSON.parse(localStorage.dotcom_cart).length") == 0
    if w == 1280:
        go("/")
        expect(button("Reader profile")).to_be_visible()
        expect(button("Create an account")).to_have_count(0)
    response = page.goto(origin + "/books/25")
    assert "application/ld+json" in response.text() and "Fixture Book 25" in response.text()
    expect(dialog).to_be_visible()
    page.get_by_role("button", name="Add Fixture Book 25 to liked books").click()
    expect(page.get_by_role("button", name="Remove Fixture Book 25 from liked books")).to_be_visible()
    go("/profile")
    button("Next").click()
    page.route("**/api/orders/mine", lambda route: route.fulfill(status=503, body="{}"))
    page.reload()
    button("Next").click()
    button("Next").click()
    expect(button("Retry history")).to_be_visible()
    page.unroute("**/api/orders/mine")
    button("Retry history").click()
    expect(page.locator(".account-order-list")).to_contain_text("990")
    button("Next").click()
    expect(page.locator(".account-liked-list")).to_contain_text("Fixture Book 25")
    button("Sign out").click()
    page.wait_for_url(origin + "/")
    go("/register")
    register(f"other-{w}@example.test")
    page.wait_for_url("**/profile")
    button("Next").click()
    button("Next").click()
    expect(page.get_by_text("Your completed orders will appear here.")).to_be_visible()
    button("Next").click()
    expect(page.get_by_text("Books you like will appear here.")).to_be_visible()
    button("Sign out").click()
    page.wait_for_url(origin + "/")
    go("/login")
    page.get_by_label("Email or username").fill("staff@example.test")
    page.locator("#admin-password").fill(password)
    button("Sign in").click()
    page.wait_for_url("**/admin/dashboard")
    if w == 1280:
        page.route("**/api/dashboard/analytics", lambda route: route.fulfill(status=503, body="{}"))
        page.reload()
        expect(button("Retry analytics")).to_be_visible()
        page.unroute("**/api/dashboard/analytics")
        button("Retry analytics").click()
        expect(button("Retry analytics")).to_have_count(0)
        go("/admin/orders")
        page.get_by_placeholder("Search order #, customer, phone...").fill("Archive")
        page.get_by_placeholder("Search order #, customer, phone...").press("Enter")
        button("Next Page").click()
        expect(page.get_by_text("ARCHIVE-00", exact=False).first).to_be_visible()
    go("/admin/users")
    field = page.locator("input[placeholder*=Search]").last
    field.fill(email)
    expect(page.get_by_text("No administrators found matching your query.", exact=True).filter(visible=True)).to_be_visible()
    field.fill("admin")
    expect(page.get_by_text("staff@example.test", exact=False).filter(visible=True).first).to_be_visible()
    if w == 1280:
        delayed = []
        page.route("**/api/users?search=late", lambda route: delayed.append(route))
        field.fill("late")
        page.wait_for_timeout(150)
        assert delayed
        field.fill("admin")
        expect(page.get_by_text("staff@example.test", exact=False).filter(visible=True).first).to_be_visible()
        delayed[0].fulfill(json=[])
        page.wait_for_timeout(150)
        expect(page.get_by_text("staff@example.test", exact=False).filter(visible=True).first).to_be_visible()
    go("/admin/books")
    page.get_by_placeholder("Search by title, ISBN, or subject...").fill("Fixture Book 25")
    expect(page.get_by_text("Fixture Book 25", exact=True).filter(visible=True).first).to_be_visible()
    go("/books")
    page.route("**/api/books**", lambda route: route.fulfill(status=503, body="{}"))
    page.reload()
    expect(button("Retry catalogue")).to_be_visible()
    assert page.get_by_role("button", name="View details for", exact=False).count() == 0
    page.unroute("**/api/books**")
    button("Retry catalogue").click()
    button("View details for Fixture Book 01").wait_for()
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    controls = page.locator(".tb-controls").bounding_box()
    dock = page.locator(".tb-dock").bounding_box()
    assert dock["x"] >= 0 and dock["x"] + dock["width"] <= w + 1, dock
    assert controls["y"] + controls["height"] <= dock["y"] + 1, (controls, dock)
    if w == 1280:
        go("/contact")
        page.get_by_label("Full name").fill("Fixture visitor")
        page.get_by_label("Email address").fill(email)
        page.get_by_label("Subject").fill("Fixture question")
        page.get_by_label("Message", exact=True).fill("Please confirm availability.")
        with page.expect_download() as download:
            button("Download draft").click()
        assert "Please confirm availability." in download.value.path().read_text(encoding="utf-8")
    if w == 1280:
        page.route("**/api/books/showcase", lambda route: route.fulfill(json=[]))
        page.route("**/api/books?*", lambda route: route.fulfill(json={"items":[], "total":0, "page":1, "pages":1, "limit":4}))
        go("/books")
        expect(page.get_by_text("No titles have been published yet.")).to_be_visible()
        assert page.get_by_role("button", name="View details for", exact=False).count() == 0
    context.close()
    print(f"PASS {w}x{h}: checkout, failure recovery, isolated readers, staff search, keyboard and layout", flush=True)

def main():
    with ExitStack() as stack:
        folder = Path(stack.enter_context(tempfile.TemporaryDirectory(dir=ROOT, prefix="dotcom-browser-")))
        database = "sqlite:///" + (folder / "browser.sqlite3").as_posix()
        password = secrets.token_urlsafe(18)
        backend_port, ui_port = free_port(), free_port()
        origin = f"http://127.0.0.1:{ui_port}"
        backend = f"http://127.0.0.1:{backend_port}"
        os.environ.update(APP_ENV="test", DATABASE_URL=database, SUPABASE_DATABASE_URL=database,
                          SUPABASE_URL="", SUPABASE_KEY="", UPLOAD_DIR=str(folder/"uploads"),
                          BOOTSTRAP_ADMIN_EMAIL="staff@example.test", BOOTSTRAP_ADMIN_PASSWORD=password,
                          JWT_SECRET_KEY=secrets.token_urlsafe(48), PUBLIC_SITE_URL=origin, PREVIEW_API_ORIGIN=backend)
        from backend.app.core.config import settings
        assert settings.DATABASE_URL == database and Path(settings.UPLOAD_DIR).parent == folder and not settings.SUPABASE_URL
        from backend.app.main import app
        from backend.app.core.database import SessionLocal, engine
        from backend.app.models.models import Book, Category, Order
        stack.callback(engine.dispose)
        with SessionLocal() as db:
            category = Category(name="Synthetic science", slug="synthetic-science")
            db.add_all([Book(title=f"Fixture Book {i:02}", selling_price=495 if i==25 else 495+i, mrp=650,
                             category=category if i%2==0 else None,
                             cover_image="/covers/computational-mathematics.jpg" if i==25 else None,
                             short_description="Synthetic description.") for i in range(1,26)])
            db.add_all([Order(order_number=f"ARCHIVE-{i:02}", customer_name="Archive", customer_email="archive@example.test",
                              customer_phone="9876543210", shipping_address="10 Fixture Road", items_json="[]",total_amount=50)
                        for i in range(22)])
            db.commit()
        print("Confirmed isolated SQLite and upload targets in", folder, flush=True)
        for cmd, cwd, url in [
            ([sys.executable, "-m", "uvicorn", "backend.app.main:app", "--port",str(backend_port),
              "--loop","asyncio","--http","h11","--log-level","warning"], ROOT, backend + "/api/health"),
            ([shutil.which("node"), "node_modules/vite/bin/vite.js","preview","--host","127.0.0.1",
              "--port",str(ui_port),"--strictPort"], ROOT/"frontend", origin)
        ]:
            proc = subprocess.Popen(cmd, cwd=cwd)
            stack.callback(stop, proc)
            wait_ready(proc, url)
        pw = stack.enter_context(sync_playwright())
        browser = pw.chromium.launch(executable_path=os.getenv("AUDIT_CHROME"))
        stack.callback(browser.close)
        for w,h in [(1280,720),(768,1024),(390,844)]:
            exercise(browser, origin, w,h,password)

if __name__ == "__main__":
    main()
