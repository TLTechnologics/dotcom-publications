# Dotcom Publications audit remediation

The working branch is `fix/main-audit-remediation`. Its base is `3a6d2d9811f3baaf79bca7c11da3c47632edc9ab`, the common local `main` and `origin/main` ref at inspection. The remediation checkout is `C:\Users\brp01\.codex\worktrees\main-audit-remediation\dotcom-publications-main`. The original `theme-2` checkout retained its four modified and three untracked files. The December 1 HTML audit supplies the IDs below.

## Finding register

“Verified” refers to the local checks described in the evidence column. File names in the table are relative to the backend API, frontend pages or named component directories. The backend test is `backend/test_system_audit.py`. The browser regression is `scratch/audit/check_main_storefront.py`.

| ID | Disposition | Principal files | Verification and outstanding evidence |
|---|---|---|---|
| H01 | Verified locally | `dashboard.py`, `schemas.py` | Anonymous requests received 401 and reader requests 403 for stats, analytics and activity. Staff analytics and dashboard worked. Recent-order summaries omit contact and shipping fields. |
| H02 | Verified locally | `users.py`, `UsersPage.tsx`, `App.tsx` | Reader search returned no rows. Staff edit of a reader ID returned 404. Saving a super-admin name with an old client's role field preserved its role. The staff count uses the restricted list. |
| H03 | Verified locally | `orders.py`, `schemas.py`, `models.py`, `CustomerStorefront.tsx` | Two ₹495 copies persisted at ₹990 with catalogue title and unit price. Invalid quantities, payment, draft and unavailable items failed. Chrome showed the revised total after a price change and required another confirmation. |
| H04 | Verified locally; owner action | `core/config.py`, `seed_data.py`, `.env.example` | Production configuration without a signing key failed before startup. Explicit synthetic bootstrap credentials worked. Production credential history and rotation belong to the deployment owner. |
| H05 | Verified locally | `books.py`, `search.py`, `publication_pages.py` | Anonymous draft search returned zero results. Draft API detail and public HTML returned 404, while staff detail returned 200. The sitemap excluded the draft. |
| H06 | Verified locally | `App.tsx`, `CustomerStorefront.tsx`, `EditorialStorefront.tsx` | A successful empty response displayed a published-catalogue empty state. A simulated outage exposed retry and zero purchasable results. Retry restored the database titles. The hard-coded bookstore inventory and category substitutions were removed. |
| H07 | Out of scope on theme-2; main regression verified | `check_main_storefront.py`, `CustomerStorefront.tsx` | Chrome aborted the confirmation request. The checkout displayed an error, kept both copies in local storage and showed no confirmation. The next successful submission displayed the persisted order. |
| H08 | Verified locally | `core/config.py`, `core/database.py`, `app/main.py` | With production settings pointed at a closed loopback PostgreSQL port, health, catalogue and authenticated order creation each returned 503. A second run of the additive migration preserved a baseline SQLite purchase history. |
| M01 | Verified locally | `notifications.py` | Reader and anonymous checks covered notification listing, marking one read and marking all read. Staff acknowledgement remains shared across the publishing team. |
| M02 | Verified locally | `orders.py`, `OrdersPage.tsx`, `api.ts` | A 21-order filtered dataset reconciled across pages, revenue and CSV against independent SQL. Chrome reached the oldest matching archive order using Next Page. |
| M03 | Verified on SQLite | `orders.py`, `models.py`, `app/main.py`, `CustomerStorefront.tsx` | Four concurrent confirmations with one checkout key returned the same row. A skipped transition failed and a stale expected status received 409. Legacy references survived migration. PostgreSQL contention remains a staging check. |
| M04 | Verified locally | `orders.py`, `schemas.py` | An order without a submitted total succeeded. The stored amount, activity message and staff notification all reconciled to ₹990. |
| M05 | Verified locally | `auth.py`, `core/deps.py`, `models.py`, `App.tsx` | Reusing the token after logout or a password change returned 401. The session version invalidates all sessions for that account, including on staff deactivation or password reset. |
| M06 | Verified locally; cloud persistence pending | `media.py`, `MediaLibraryPage.tsx`, `MediaPickerModal.tsx` | A decoded PNG persisted to fixture storage. Non-image bytes, SVG and an oversized file were rejected. A mocked cloud failure returned 503 with zero media rows. |
| M07 | Verified locally | `UsersPage.tsx`, `BooksPage.tsx`, `CategoriesPage.tsx`, `AuthorsPage.tsx`, `PublishersPage.tsx`, `MediaLibraryPage.tsx`, `App.tsx` | A deliberately late empty staff-search response could not erase the newer result. Editing the staff search no longer calls the dashboard refresh callback. Other list requests use the same response-order check. |
| M08 | Verified locally | `auth.py`, `models.py`, `CustomerStorefront.tsx` | Two readers shared one Chrome context. The first reader's saved title appeared on their profile and the second reader's list was empty. Guest likes stay in the guest browser list and are never silently assigned to a reader. |
| M09 | Verified locally | `CustomerAccountBook.tsx`, `orders.py` | Injected history failure displayed Retry history. Retry restored the first reader's ₹990 purchase. The second reader saw an empty history. Main's existing user-ID predicate is retained. |
| M10 | Verified locally | `app/main.py`, `core/config.py` | Public health returned a minimal status, the diagnostics URL returned 404, and only the configured test origin passed production CORS preflight. |
| M11 | Verified locally | `CustomerAccountBook.tsx`, `CustomerStorefront.tsx`, `auth.py`, `schemas.py` | Chrome registered using name, email and password, resumed the guest cart and collected delivery data at checkout. A baseline account's saved address and purchase survived migration. |
| M12 | Verified locally | `EditorialStorefront.tsx`, `books.py` | On a later spread Chrome searched for title 25, outside the initial showcase. Chrome also selected a subject and sorted by descending price, finding the highest-priced matching title across the catalogue. |
| M13 | Fallback implemented; publisher assets outstanding | `BookMechanics.tsx`, `PublicationOverlays.tsx`, `publication_pages.py` | Inspection confirmed “Author Byline” on the repository's Foundations jacket. Chrome verified the labelled fallback on a fixture using that jacket URL. The publisher must identify and approve replacements below. |
| M14 | Description state verified; excerpt outstanding | `PublicationOverlays.tsx`, `InteractiveBookReader.tsx` | Chrome opened the labelled book-description dialog and returned to details with Escape. The reader identifies the text as the publisher description. No permission-cleared chapter was identified. |
| M15 | Verified locally; hosting rewrite pending | `publication_pages.py`, `vercel.json`, `vite.config.ts`, `publication.ts`, `CustomerStorefront.tsx` | The initial HTTP body contained the book heading, canonical URL, Open Graph title and Book JSON-LD. A direct product URL loaded the interactive book in the production preview. Sitemap and draft checks passed. |
| M16 | Verified locally | `App.tsx`, `books.py`, `categories.py`, `dashboard.py`, `EditorialStorefront.tsx` | On identical synthetic 24-title catalogues, serializing a page took 74 SQL statements on the baseline and 3 after remediation. The home showcase returns at most six featured and two recent titles. Monthly totals and normalized line sales aggregate in SQL. |
| M17 | Verified in Chrome | `PortalLoginPage.tsx`, `BookMechanics.tsx`, `InteractiveBookReader.tsx` | With normal motion, Enter on the sign-in cover focused the identifier input. The closed panel was inert. Tests also exercised reduced motion, modal focus, Tab and Escape. |
| M18 | Verified locally | `orders.py` | Parsed CSV contained all 21 matching rows, reconciled to SQL revenue, and retained a leading apostrophe on formula-like customer names. The endpoint streams rows. A native spreadsheet application was not part of the test. |
| M19 | Verified local resolution | `requirements.txt`, `backend/requirements.in`, both entry-point requirement files | All entry points reference one 25-package lock. The installed Python graph passed pip check and the advisory scan. The installed multipart release was 0.0.34. |
| L01 | Verified in Chrome | `CustomerStorefront.tsx`, `PublicationOverlays.tsx` | The clipboard showed ₹990. Decreasing the quantity displayed “1 item”; restoring it produced “2 copies of 1 title” at checkout. |
| L02 | Verified in Chrome | `EditorialStorefront.tsx` | After ordering, the reader returned home and Chrome found the Reader profile action and zero Create an account buttons. |
| L03 | Verified at three sizes | `textbook.css`, `EditorialStorefront.tsx` | The browser checked the dock was on-screen, clear of both page-turn controls, and the document fit the viewport. Reduced motion previously removed the dock's centring transform. Phone labels use 12 CSS px. |
| L04 | Failure handling verified; live cause unknown | `DashboardPage.tsx`, `dashboard.py`, `App.tsx` | Empty analytics returned a valid empty month series and populated analytics reconciled to fixture sales. Forcing an HTTP 503 displayed an in-panel error; Retry analytics recovered. The audit did not capture the live status or server trace needed to identify its original cause. |
| L05 | Dependency graph verified; fonts adjusted | `frontend/index.html`, `Layout.tsx`, `PortalLoginPage.tsx` | Rollup's emitted modules included React and page-flip and zero GSAP or Framer Motion modules. Their source consumers still exist, so the packages were retained. Duplicate preconnects and the inactive font family were removed; staff and sign-in fonts load with those screens. |
| L06 | Verified locally | `EditorialStorefront.tsx` | Chrome downloaded the prepared inquiry and the file contained the entered message. Visitors can send it through webmail. Preparing or downloading a draft does not send email. |

## Verification commands and fixtures

Run these commands from the remediation worktree using an activated isolated Python environment. The browser regression starts its own FastAPI and Vite preview on loopback ports. Both suites choose and check their temporary database and upload directories before initializing the application.

```powershell
python -m pip install -r requirements.txt
python -m pip install httpx playwright pip-audit
python -m unittest backend.test_system_audit -v
npm.cmd ci --prefix frontend
npm.cmd run build --prefix frontend
$env:PLAYWRIGHT_NODEJS_PATH = (Get-Command node).Source
$env:AUDIT_CHROME = 'C:\Program Files\Google\Chrome\Application\chrome.exe'
python -X utf8 -u scratch/audit/check_main_storefront.py
python -m pip check
python -m pip_audit --no-deps --disable-pip -r requirements.txt
npm.cmd audit --prefix frontend
```

- All 11 backend test methods passed. These include the existing catalogue, category, author, publisher, CMS and media workflows, plus the role, order, concurrency and privacy assertions.
- The TypeScript no-emit check and Vite production build passed. Chrome exercised registration, login, details, cart, blocked/retried checkout, reader profiles and admin search at 1280×720, 768×1024 and 390×844.
- The baseline query measurement used the archived `main` backend and separate SQLite files with 24 titles, each having its own author, primary category and publisher. SQLAlchemy's statement listener counted the list query and serialization. This measures query count, not production latency.
- A separate upgrade check created a synthetic reader and JSON-only purchase using the archived baseline models. After initialization and a second migration, the original order number, two line copies, ₹990, address and owner-scoped history were intact.
- A local production-mode process pointed at an unreachable loopback PostgreSQL endpoint verified the outage response and exact-origin CORS. Missing-key startup was checked separately. The live Supabase utility was excluded.
- Windows application control blocked the native SQLAlchemy extension and the downloaded Python 3.13 runtime. The successful checks used Python 3.15 and the official SQLAlchemy source distribution built with `DISABLE_SQLALCHEMY_CEXT=1` and `pip install --no-binary=sqlalchemy SQLAlchemy==2.1.9`. Other key installed versions were FastAPI 0.165.0, Pydantic 2.14.4, bcrypt 5.0.0, PyJWT 2.15.1 and Pillow 13.0.0.
- Both dependency scans reported zero known vulnerabilities in the tested resolutions. The upstream multipart advisory identifies 0.0.18 as its first patched release. [python-multipart advisory](https://github.com/Kludex/python-multipart/security/advisories/GHSA-59g5-xgcq-4qw3)

## Owner rollout

1. Identify the deployed Vercel SHA and create a recoverable database backup. Rehearse the migration and concurrent checkout tests on a disposable PostgreSQL clone. Verify the configured public storage bucket with a new test upload and a second instance.
2. Set `APP_ENV=production`, a PostgreSQL `DATABASE_URL` or `SUPABASE_DATABASE_URL`, a random `JWT_SECRET_KEY` of at least 32 bytes, `PUBLIC_SITE_URL` to the canonical HTTPS origin, and explicit cross-origin frontend origins in `CORS_ORIGINS` if needed. Set `SUPABASE_URL`, a server-side storage credential and `SUPABASE_STORAGE_BUCKET`. Existing stored assets need durable URLs. Inventory any historical local or SVG uploads.
3. Run `python -m backend.app.main` once using the release configuration and a database account allowed to create tables, add columns and create indexes. It adds reader likes, session versions and nullable checkout identity columns with a unique reader/key index. Existing order numbers and archived line data are preserved. The production web import performs no schema writes.
4. Provision a first administrator only when needed, using temporary `BOOTSTRAP_ADMIN_EMAIL` and `BOOTSTRAP_ADMIN_PASSWORD` for the initialization command. Remove those values afterward. Review and retire the audit login and rotate any previously used fixed credentials through the owner's secret-management process. Existing tokens require a new sign-in after this release.
5. Release the frontend and API together. Confirming clients must send a stable UUID `checkout_key` for each logical cart. Legacy price and total fields serve as review checks. The checkout accepts 1–99 copies per title, in-stock and pre-order availability, INR, and the existing two pay-on-delivery methods. Staff status updates must include `expected_status`. Check the real deployment's initial book HTML, canonical origin and sitemap after release.

## Publisher handoff

Supply the approved edition jacket and authoritative byline for *Foundations of Computational Mathematics* at a new asset URL. Supply the missing jacket for *Computational Fluid Dynamics* and an approved edition-specific jacket for *Constitutional Law*. The audit described three admin rows with pending ISBNs without identifying their titles. Match those rows in the publisher's catalogue and supply each edition's assigned ISBN and credited authors. For each title intended to offer a sample, supply a rights-cleared excerpt, contents or chapter, its edition and permitted page range. The remediation used no live customer or catalogue data to guess those mappings.

Production PostgreSQL contention, Vercel routing, cloud storage persistence, actual mail delivery, real payments and assistive-technology hardware remain outside the local evidence. No deployment, push or live credential change was performed.
