import unittest
import io
import sys
import os

# Add root directory and backend directory to path
CURRENT_DIR = os.path.dirname(os.path.abspath(__file__))
ROOT_DIR = os.path.dirname(CURRENT_DIR)
for p in [ROOT_DIR, CURRENT_DIR]:
    if p not in sys.path:
        sys.path.insert(0, p)

# Set disposable targets before importing any application module (startup writes data).
from pathlib import Path
from tempfile import TemporaryDirectory
from secrets import token_urlsafe
from PIL import Image

_test_dir = TemporaryDirectory(prefix="dotcom-test-", dir=ROOT_DIR, ignore_cleanup_errors=True)
_db = Path(_test_dir.name) / "fixture.sqlite3"
_media = Path(_test_dir.name) / "uploads"
os.environ.update(APP_ENV="test", DATABASE_URL=f"sqlite:///{_db.as_posix()}",
                  SUPABASE_DATABASE_URL=f"sqlite:///{_db.as_posix()}", UPLOAD_DIR=str(_media),
                  SUPABASE_URL="", SUPABASE_KEY="", JWT_SECRET_KEY=token_urlsafe(48),
                  BOOTSTRAP_ADMIN_EMAIL="staff@example.test", BOOTSTRAP_ADMIN_PASSWORD=token_urlsafe(24),
                  PUBLIC_SITE_URL="http://localhost:5173")
from backend.app.core.config import settings
assert settings.DATABASE_URL == f"sqlite:///{_db.as_posix()}"
assert Path(settings.UPLOAD_DIR) == _media and settings.LOCAL_STORAGE and not settings.SUPABASE_URL
from fastapi.testclient import TestClient
from backend.app.main import app, run_safe_migrations
from backend.app.core.database import SessionLocal, engine

client = TestClient(app)

def setUpModule():
    response = client.post("/api/auth/login", json={"username_or_email": "staff@example.test",
                           "password": os.environ["BOOTSTRAP_ADMIN_PASSWORD"]})
    response.raise_for_status()
    client.headers["Authorization"] = "Bearer " + response.json()["access_token"]

def tearDownModule():
    client.close()
    engine.dispose()
    _test_dir.cleanup()

class TestDotcomPublicationsSystemAudit(unittest.TestCase):
    def test_01_health_and_database(self):
        self.assertEqual(client.get("/api/health").json(), {"status": "operational"})
        self.assertEqual(client.get("/api/db-status").status_code, 404)
        run_safe_migrations()

    # 2. Dashboard Statistics
    def test_02_dashboard_stats(self):
        response = client.get("/api/dashboard/stats")
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertIn("total_books", data)
        self.assertIn("published_books", data)
        self.assertIn("draft_books", data)
        self.assertIn("total_authors", data)
        self.assertIn("total_categories", data)
        self.assertIn("total_publishers", data)
        print("  [PASS] test_02_dashboard_stats: Dashboard metrics schema and counters verified.")

    # 3. Category Management & Validation
    def test_03_category_crud_and_validation(self):
        import uuid
        uid = uuid.uuid4().hex[:6]
        # Clean up any leftover test category
        slug = f"audit-test-discipline-{uid}"
        name = f"Audit Test Discipline {uid}"
        cat_payload = {
            "name": name,
            "slug": slug,
            "description": "Discipline created for system verification"
        }
        res = client.post("/api/categories", json=cat_payload)
        self.assertEqual(res.status_code, 201)
        cat_id = res.json()["id"]

        # Duplicate slug check (must be rejected with 400)
        res_dup_slug = client.post("/api/categories", json=cat_payload)
        self.assertEqual(res_dup_slug.status_code, 400, "Duplicate category slug must return 400")

        # Duplicate name under same parent check (must be rejected with 400)
        dup_name_payload = {
            "name": name,
            "slug": f"diff-slug-{uid}",
            "description": "Different slug but duplicate name"
        }
        res_dup_name = client.post("/api/categories", json=dup_name_payload)
        self.assertEqual(res_dup_name.status_code, 400, "Duplicate category name must return 400")

        # Clean up
        del_res = client.delete(f"/api/categories/{cat_id}")
        self.assertEqual(del_res.status_code, 200)
        print("  [PASS] test_03_category_crud_and_validation: Duplicate slug & name checks verified.")

    # 4. Author Management
    def test_04_author_crud(self):
        author_payload = {
            "name": "Prof. Test Scholar, PhD",
            "bio": "Senior Researcher in Educational Methodology",
            "email": "scholar.test@university.edu"
        }
        res = client.post("/api/authors", json=author_payload)
        self.assertEqual(res.status_code, 201)
        author_id = res.json()["id"]

        # Update
        update_res = client.put(f"/api/authors/{author_id}", json={"bio": "Updated Academic Biography"})
        self.assertEqual(update_res.status_code, 200)
        self.assertEqual(update_res.json()["bio"], "Updated Academic Biography")

        # Delete
        del_res = client.delete(f"/api/authors/{author_id}")
        self.assertEqual(del_res.status_code, 200)
        print("  [PASS] test_04_author_crud: Author profile lifecycle verified.")

    # 5. Publisher Management
    def test_05_publisher_crud(self):
        pub_payload = {
            "name": "Dotcom Academic Press Imprint",
            "description": "Peer-reviewed university press series",
            "city": "New Delhi"
        }
        res = client.post("/api/publishers", json=pub_payload)
        self.assertEqual(res.status_code, 201)
        pub_id = res.json()["id"]

        del_res = client.delete(f"/api/publishers/{pub_id}")
        self.assertEqual(del_res.status_code, 200)
        print("  [PASS] test_05_publisher_crud: Publisher press lifecycle verified.")

    # 6. Book Management, publication completeness and discount validation
    def test_06_book_crud_and_business_rules(self):
        author = client.post("/api/authors", json={"name": "Dr. QA Specialist", "bio": "Test author",
            "email": "qa@example.test", "profile_picture": "https://example.test/author.png", "is_draft": False}).json()
        author_id = author["id"]
        publisher = client.post("/api/publishers", json={"name": "QA Press", "description": "Test press",
            "email": "press@example.test", "logo_url": "https://example.test/logo.png", "is_draft": False}).json()
        category = client.post("/api/categories", json={"name": "QA Category", "slug": "qa-category",
            "description": "Test discipline", "image_url": "https://example.test/category.png", "is_draft": False}).json()
        self.assertFalse(author["is_draft"] or publisher["is_draft"] or category["is_draft"])
        self.assertEqual(client.post("/api/books", json={"title": "Invalid Discount", "discount_percent": 100}).status_code, 422)

        valid_book = {
            "title": "Principles of Advanced Publishing Systems",
            "isbn": "978-0-12-345678-9",
            "short_description": "Publishing test book",
            "cover_image": "https://example.test/cover.png",
            "selling_price": 799.0,
            "cost_price": 300.0,
            "discount_percent": 10.0,
            "stock_quantity": 4,
            "author_ids": [author_id],
            "publisher_id": publisher["id"],
            "category_id": category["id"],
            "is_draft": False
        }
        res_book = client.post("/api/books", json=valid_book)
        self.assertEqual(res_book.status_code, 201)
        book_data = res_book.json()
        book_id = book_data["id"]
        self.assertEqual(book_data["title"], "Principles of Advanced Publishing Systems")
        self.assertEqual(len(book_data["authors"]), 1)
        self.assertFalse(book_data["is_draft"])
        self.assertEqual(book_data["effective_price"], 719.1)
        with TestClient(app) as visitor:
            public_book = visitor.get(f"/api/books/{book_id}").json()
            self.assertIsNone(public_book["cost_price"])
            self.assertEqual(public_book["effective_price"], 719.1)

        incomplete = client.post("/api/books", json={"title": "Incomplete QA Title", "is_draft": False}).json()
        self.assertTrue(incomplete["is_draft"])
        self.assertIn("cover", incomplete["publish_blockers"])
        self.assertEqual(client.post(f"/api/books/{incomplete['id']}/toggle-publish").status_code, 409)
        client.delete(f"/api/books/{incomplete['id']}")

        # D. Test Duplicate ISBN check (must fail with 400)
        dup_isbn_book = {
            "title": "Second Book Attempting Duplicate ISBN",
            "isbn": "978-0-12-345678-9",  # Exact same ISBN as above
            "selling_price": 500.0,
            "author_ids": [author_id]
        }
        res_dup_isbn = client.post("/api/books", json=dup_isbn_book)
        self.assertEqual(res_dup_isbn.status_code, 400, "Duplicate ISBN must fail with 400")

        # E. Toggle Publish & Featured
        toggle_pub = client.post(f"/api/books/{book_id}/toggle-publish")
        self.assertEqual(toggle_pub.status_code, 200)
        self.assertTrue(toggle_pub.json()["is_draft"])

        toggle_feat = client.post(f"/api/books/{book_id}/toggle-featured")
        self.assertEqual(toggle_feat.status_code, 200)
        self.assertTrue(toggle_feat.json()["is_featured"])

        # F. Search and Pagination
        search_res = client.get("/api/books?search=Principles")
        self.assertEqual(search_res.status_code, 200)
        self.assertGreaterEqual(search_res.json()["total"], 1)

        # G. Clean up
        client.delete(f"/api/books/{book_id}")
        client.delete(f"/api/authors/{author_id}")
        client.delete(f"/api/publishers/{publisher['id']}")
        client.delete(f"/api/categories/{category['id']}")
        print("  [PASS] test_06_book_crud_and_business_rules: Draft, discount and publication checks verified.")

    # 7. Media Library & File Upload Security
    def test_07_media_security_and_uploads(self):
        # A. Reject unsupported file format (.txt)
        fake_txt = io.BytesIO(b"malicious script payload")
        res_bad_file = client.post(
            "/api/media/upload",
            files={"file": ("malicious.txt", fake_txt, "text/plain")},
            data={"category": "general"}
        )
        self.assertEqual(res_bad_file.status_code, 400, "Non-image upload must be rejected with 400")

        # B. Reject oversized upload (> 10MB)
        # Create a virtual 11MB stream without allocating memory
        large_bytes = b"0" * (11 * 1024 * 1024)
        fake_large = io.BytesIO(large_bytes)
        res_oversized = client.post(
            "/api/media/upload",
            files={"file": ("huge_image.png", fake_large, "image/png")},
            data={"category": "general"}
        )
        self.assertEqual(res_oversized.status_code, 413, "Oversized upload (>10MB) must be rejected with 413")

        # C. Valid image upload
        valid_png = io.BytesIO()
        Image.new("RGB", (2, 2)).save(valid_png, format="PNG")
        valid_png.seek(0)
        res_valid = client.post(
            "/api/media/upload",
            files={"file": ("test_cover.png", valid_png, "image/png")},
            data={"category": "covers"}
        )
        self.assertEqual(res_valid.status_code, 201)
        self.assertTrue((_media / res_valid.json()["filename"]).is_file())
        media_id = res_valid.json()["id"]

        # Clean up
        client.delete(f"/api/media/{media_id}")
        print("  [PASS] test_07_media_security_and_uploads: Format validation & 10MB boundary enforced.")

    # 8. Landing Page CMS Persistence
    def test_08_landing_page_persistence(self):
        get_res = client.get("/api/landing")
        self.assertEqual(get_res.status_code, 200)
        current = get_res.json()

        # Update headline
        updated_heading = "Advancing Global Scholarly Knowledge"
        current["hero_heading"] = updated_heading
        put_res = client.put("/api/landing", json=current)
        self.assertEqual(put_res.status_code, 200)
        self.assertEqual(put_res.json()["hero_heading"], updated_heading)

        # Verify persistence on subsequent GET
        verify_res = client.get("/api/landing")
        self.assertEqual(verify_res.json()["hero_heading"], updated_heading)
        print("  [PASS] test_08_landing_page_persistence: Landing CMS updates and persists dynamically.")

    # 9. Site Settings Persistence
    def test_09_site_settings_persistence(self):
        get_res = client.get("/api/settings")
        self.assertEqual(get_res.status_code, 200)
        settings = get_res.json()

        settings["company_name"] = "Dotcom Publications"
        settings["currency"] = "INR"
        put_res = client.put("/api/settings", json=settings)
        self.assertEqual(put_res.status_code, 200)
        self.assertEqual(put_res.json()["company_name"], "Dotcom Publications")
        print("  [PASS] test_09_site_settings_persistence: Global configuration persists correctly.")

    def test_10_reader_boundaries_and_checkout(self):
        from concurrent.futures import ThreadPoolExecutor
        from uuid import uuid4
        from backend.app.models.models import ActivityLog, Book, Order, Notification, User
        from sqlalchemy import func

        readers = []
        for i in range(2):
            reader = TestClient(app)
            registration = reader.post("/api/auth/register", json={
                "full_name": f"Fixture Reader {i}", "email": f"reader{i}@example.test", "password": "local-test-password"})
            self.assertEqual(registration.status_code, 201, registration.text)
            reader.headers["Authorization"] = "Bearer " + registration.json()["access_token"]
            readers.append(reader)
        first, second = readers
        anon = TestClient(app)
        for method, path in [("get", "/dashboard/stats"), ("get", "/dashboard/analytics"),
                             ("get", "/dashboard/activity"), ("get", "/notifications"), ("get", "/users"),
                             ("get", "/orders"), ("get", "/search?q=fixture"), ("patch", "/notifications/1/read"),
                             ("post", "/notifications/mark-all-read")]:
            for actor, status in [(first, 403), (anon, 401)]:
                self.assertEqual(actor.request(method, "/api" + path).status_code, status, path)
        self.assertEqual(client.get("/api/users?search=reader").json(), [])
        user_id = first.get("/api/auth/me").json()["id"]
        self.assertEqual(client.put(f"/api/users/{user_id}", json={"full_name": "Edit"}).status_code, 404)
        with SessionLocal() as db:
            staff = db.query(User).filter_by(role="admin").one()
            staff.role = "super-admin"
            db.commit()
            staff_id = staff.id
            db.add_all([Book(title="Fixture 495", selling_price=495, cost_price=200, stock_quantity=100), Book(title="Draft Fixture", is_draft=True),
                        Book(title="Unavailable Fixture", availability_status="out_of_stock")])
            db.commit()
            book, draft, unavailable = [b.id for b in db.query(Book).order_by(Book.id)]
        self.assertEqual(client.put(f"/api/users/{staff_id}", json={"full_name": "Staff edit", "role": "admin"}).json()["role"], "super-admin")
        self.assertEqual(anon.get("/api/books?search=Draft&status=all").json()["total"], 0)
        self.assertEqual(anon.get(f"/api/books/{draft}").status_code, 404)
        self.assertEqual(client.get(f"/api/books/{draft}").status_code, 200)
        self.assertEqual(anon.get(f"/books/{draft}").status_code, 404)
        html = anon.get(f"/books/{book}").text
        for marker in ["application/ld+json", 'rel="canonical"', 'property="og:title"', f"http://localhost:5173/books/{book}", "<h1>Fixture 495</h1>"]:
            self.assertIn(marker, html)
        self.assertNotIn(f"/books/{draft}<", anon.get("/sitemap.xml").text)
        self.assertEqual(first.put(f"/api/auth/me/likes/{book}").status_code, 200)
        self.assertEqual([b["id"] for b in first.get("/api/auth/me/likes").json()], [book])
        self.assertEqual(second.get("/api/auth/me/likes").json(), [])
        self.assertEqual(client.get("/api/dashboard/analytics").json()["monthly_revenue"], [])

        payload = dict(checkout_key=str(uuid4()), customer_name="=Fixture", customer_phone="9876543210",
                       shipping_address="Fixture Road 10", city="Test City", state="Test State", pincode="110001",
                       items=[dict(book_id=book, quantity=2)])
        for qty in [0, -1, 100, 1.5, True]:
            self.assertEqual(first.post("/api/orders", json={**payload, "items":[dict(book_id=book, quantity=qty)]}).status_code, 422)
        for invalid_id in [draft, unavailable]:
            self.assertEqual(first.post("/api/orders", json={**payload,"items":[dict(book_id=invalid_id,quantity=1)]}).status_code, 409)
        self.assertEqual(first.post("/api/orders", json={**payload, "payment_method":"unrecognized"}).status_code, 422)
        self.assertEqual(first.post("/api/orders", json={**payload, "total_amount":1}).status_code, 409)
        renamed = first.post("/api/orders", json={**payload, "items":[dict(book_id=book, quantity=2, title="Old title")]})
        self.assertEqual(renamed.status_code, 409)
        self.assertEqual(renamed.json()["detail"]["updates"][0]["title"], "Fixture 495")
        def submit(_):
            response = first.post("/api/orders", json=payload)
            self.assertEqual(response.status_code, 201, response.text)
            return response.json()
        with ThreadPoolExecutor(max_workers=4) as pool:
            results = list(pool.map(submit, range(4)))
        self.assertEqual(len({row["id"] for row in results}), 1)
        order = results[0]
        self.assertEqual((order["total_amount"], order["items"][0]["price"], order["items"][0]["title"]), (990, 495, "Fixture 495"))
        with SessionLocal() as db:
            self.assertEqual(db.get(Book, book).stock_quantity, 98)
        self.assertEqual(len(first.get("/api/orders/mine").json()), 1)
        self.assertEqual(second.get("/api/orders/mine").json(), [])
        url = f"/api/orders/{order['id']}/status"
        self.assertEqual(client.patch(url, json={"expected_status":"Confirmed","status":"Delivered"}).status_code,400)
        self.assertEqual(client.patch(url, json={"expected_status":"Confirmed","status":"Processing"}).status_code,200)
        self.assertEqual(client.patch(url, json={"expected_status":"Confirmed","status":"Cancelled"}).status_code,409)
        with SessionLocal() as db:
            self.assertEqual(db.query(Order).count(), 1)
            self.assertIn("990.00", db.query(Notification).filter_by(type="order").one().message)
            self.assertIn("990.00", db.query(ActivityLog).filter_by(entity_type="order", action_type="create").one().description)
        for i in range(22):
            res = first.post("/api/orders", json={**payload, "checkout_key":str(uuid4()), "customer_name":"=Group" if i<21 else "Other"})
            self.assertEqual(res.status_code, 201, res.text)
        params = {"search":"Group","status":"Confirmed"}
        with SessionLocal() as db:
            matches = db.query(Order).filter_by(customer_name="=Group", status="Confirmed")
            oldest = matches.order_by(Order.id).first().id
            revenue = matches.with_entities(func.sum(Order.total_amount)).scalar()
        page = client.get("/api/orders", params={**params, "page":2}).json()
        self.assertEqual((page["items"][0]["id"],page["total"],page["revenue"]), (oldest,21,revenue))
        import csv
        rows = list(csv.DictReader(io.StringIO(client.get("/api/orders/export/csv",params=params).text)))
        self.assertEqual(len(rows),21)
        self.assertTrue(all(row["Customer Name"] == "'=Group" for row in rows))
        self.assertEqual(float(revenue), sum(float(row["Total Amount (INR)"]) for row in rows))
        self.assertEqual(client.get("/api/dashboard/analytics").json()["top_selling_books"][0]["units_sold"],46)
        with SessionLocal() as db:
            self.assertEqual(db.get(Book, book).stock_quantity, 54)
        analytics = client.get("/api/dashboard/analytics").json()
        self.assertEqual(analytics["book_sales"][0]["gross_profit"], 46 * (495 - 200))
        self.assertEqual(analytics["book_sales"][0]["units_last_30_days"], 46)
        self.assertEqual(second.post("/api/auth/change-password", json={"current_password":"local-test-password",
                         "new_password":"local-changed-password"}).status_code, 200)
        self.assertEqual(second.get("/api/auth/me").status_code, 401)
        self.assertEqual(first.post("/api/auth/logout").status_code,200)
        self.assertEqual(first.get("/api/auth/me").status_code,401)

    def test_11_storage_failure(self):
        from unittest.mock import MagicMock, patch
        from urllib.error import HTTPError
        from backend.app.models.models import Media
        image = io.BytesIO()
        Image.new("RGB",(1,1)).save(image,format="PNG")
        for name, data, mime in [("bad.png", b"bad", "image/png"), ("vector.svg", b"<svg/>", "image/svg+xml")]:
            self.assertEqual(client.post("/api/media/upload", files={"file":(name,data,mime)}).status_code,400)
        with patch.object(settings, "SUPABASE_URL", "http://storage.invalid"), patch.object(settings, "SUPABASE_KEY", "fixture"), patch("urllib.request.urlopen", side_effect=OSError):
            self.assertEqual(client.post("/api/media/upload", files={"file":("ok.png",image.getvalue(),"image/png")}).status_code,503)
        with patch.object(settings, "LOCAL_STORAGE", False), patch.object(settings, "SUPABASE_URL", ""), patch.object(settings, "SUPABASE_KEY", ""):
            result = client.post("/api/media/upload", files={"file":("ok.png",image.getvalue(),"image/png")})
            self.assertEqual(result.status_code, 503)
            self.assertIn("SUPABASE_SECRET_KEY", result.json()["detail"])
        with patch.object(settings, "SUPABASE_URL", "https://project.supabase.co"), patch.object(settings, "SUPABASE_KEY", "sb_secret_fixture"), patch("urllib.request.urlopen", side_effect=HTTPError("https://project.supabase.co", 403, "Forbidden", None, None)):
            result = client.post("/api/media/upload", files={"file":("ok.png",image.getvalue(),"image/png")})
            self.assertEqual(result.status_code, 503)
            self.assertIn("storage key", result.json()["detail"])
        response = MagicMock()
        response.__enter__.return_value.status = 201
        with patch.object(settings, "SUPABASE_URL", "https://project.supabase.co"), patch.object(settings, "SUPABASE_KEY", "sb_secret_fixture"), patch("urllib.request.urlopen", return_value=response) as upload:
            result = client.post("/api/media/upload", files={"file":("ok.png",image.getvalue(),"image/png")})
            self.assertEqual(result.status_code, 201)
            request = upload.call_args.args[0]
            self.assertEqual(request.get_header("Apikey"), "sb_secret_fixture")
            self.assertIsNone(request.get_header("Authorization"))
            self.assertIn("/storage/v1/object/public/media/", result.json()["url"])
        client.delete(f"/api/media/{result.json()['id']}")
        with SessionLocal() as db:
            self.assertEqual(db.query(Media).count(),0)

    def test_12_website_theme(self):
        visitor = TestClient(app)
        original = client.get("/api/settings").json()
        self.assertEqual(visitor.patch("/api/settings/theme", json={"customer_theme": "ocean"}).status_code, 401)
        self.assertEqual(client.patch("/api/settings/theme", json={"customer_theme": "invalid"}).status_code, 422)
        saved = client.patch("/api/settings/theme", json={"customer_theme": "ocean"})
        self.assertEqual(saved.status_code, 200, saved.text)
        self.assertEqual(visitor.get("/api/settings").json()["customer_theme"], "ocean")
        self.assertEqual(saved.json()["company_name"], original["company_name"])
        client.put("/api/settings", json=original)
        self.assertEqual(visitor.get("/api/settings").json()["customer_theme"], "ocean")
        client.patch("/api/settings/theme", json={"customer_theme": original["customer_theme"]})
        visitor.close()

    def test_13_discount_stock_and_cancellation(self):
        from uuid import uuid4
        from backend.app.models.models import Book, OrderItem
        reader = TestClient(app)
        registration = reader.post("/api/auth/register", json={"full_name": "Inventory Reader",
            "email": "inventory@example.test", "password": "local-test-password"})
        self.assertEqual(registration.status_code, 201)
        reader.headers["Authorization"] = "Bearer " + registration.json()["access_token"]
        with SessionLocal() as db:
            book = Book(title="Inventory QA", selling_price=200, cost_price=100,
                        discount_percent=10, stock_quantity=3, is_draft=False)
            db.add(book)
            db.commit()
            book_id = book.id
        payload = dict(checkout_key=str(uuid4()), customer_name="Inventory Reader", customer_phone="9876543210",
                       shipping_address="Inventory Road", city="Test City", state="Test State", pincode="110001",
                       items=[dict(book_id=book_id, quantity=2)])
        placed = reader.post("/api/orders", json=payload)
        self.assertEqual(placed.status_code, 201, placed.text)
        self.assertEqual(placed.json()["total_amount"], 360)
        self.assertEqual(placed.json()["items"][0]["price"], 180)
        self.assertNotIn("unit_cost", placed.text)
        with SessionLocal() as db:
            self.assertEqual(db.get(Book, book_id).stock_quantity, 1)
            self.assertEqual(db.query(OrderItem).filter_by(order_id=placed.json()["id"]).one().unit_cost, 100)
        shortage = reader.post("/api/orders", json={**payload, "checkout_key": str(uuid4())})
        self.assertEqual(shortage.status_code, 409)
        warning = client.get("/api/dashboard/stats").json()["low_stock_books"]
        self.assertTrue(any(row["id"] == book_id for row in warning))
        cancelled = client.patch(f"/api/orders/{placed.json()['id']}/status",
            json={"expected_status": "Confirmed", "status": "Cancelled"})
        self.assertEqual(cancelled.status_code, 200, cancelled.text)
        with SessionLocal() as db:
            self.assertEqual(db.get(Book, book_id).stock_quantity, 3)
        client.delete(f"/api/books/{book_id}")
        reader.close()

if __name__ == "__main__":
    unittest.main()
