"""Public HTML and sitemap served before the bookstore JavaScript loads."""
import json
from html import escape
from urllib.parse import urljoin, urlsplit
from xml.etree import ElementTree as ET

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import HTMLResponse, Response
from sqlalchemy.orm import Session
from ..core.config import settings
from ..core.database import get_db
from ..models.models import Book

router = APIRouter()

def origin():
    if urlsplit(settings.PUBLIC_SITE_URL).scheme not in {"http", "https"}:
        raise HTTPException(503, "Publication URLs are not configured.")
    return settings.PUBLIC_SITE_URL

@router.get("/sitemap.xml")
def sitemap(db: Session = Depends(get_db)):
    base = origin()
    root = ET.Element("urlset", xmlns="http://www.sitemaps.org/schemas/sitemap/0.9")
    for (book_id,) in db.query(Book.id).filter_by(is_draft=False).order_by(Book.id):
        ET.SubElement(ET.SubElement(root, "url"), "loc").text = f"{base}/books/{book_id}"
    return Response(ET.tostring(root, encoding="utf-8", xml_declaration=True), media_type="application/xml")

@router.get("/books/{book_id}", response_class=HTMLResponse)
def publication_page(book_id: int, db: Session = Depends(get_db)):
    book = db.query(Book).filter_by(id=book_id, is_draft=False).first()
    if not book:
        raise HTTPException(404, "Title unavailable.")
    base = origin()
    url = f"{base}/books/{book.id}"
    title = book.seo_title or book.title
    description = book.seo_description or book.short_description or book.full_description or ""
    data = {"@context": "https://schema.org", "@type": "Book", "name": book.title, "url": url,
            "description": description}
    if book.isbn and book.isbn.strip().lower() != "pending":
        data["isbn"] = book.isbn
    if book.authors:
        data["author"] = [{"@type": "Person", "name": a.name} for a in book.authors]
    cover = book.cover_image or ""
    if cover and not any(marker in cover.lower() for marker in ("placeholder", "placehold.co", "unsplash.com", "/covers/clinical-neuroanatomy.", "/covers/clinical-psychology.", "/covers/computational-mathematics.", "/covers/environmental-law.", "/covers/macroeconomic-modeling.", "/covers/modern-deep-learning.")):
        image_url = urljoin(base + "/", cover)
        if urlsplit(image_url).scheme in {"https", "http"}:
            data["image"] = image_url
    meta = {"og:type": "book", "og:title": title, "og:description": description, "og:url": url,
            "og:image": data.get("image", base + "/logo.jpg")}
    tags = "".join(f'<meta data-publication-meta property="{key}" content="{escape(value)}">' for key, value in meta.items())
    structured = json.dumps(data, ensure_ascii=False).replace("<", "\\u003c")
    return HTMLResponse(f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1"><title>{escape(title)}</title>
<meta name="publisher-origin" content="{escape(base)}"><meta data-publication-meta name="description" content="{escape(description)}"><link data-publication-meta rel="canonical" href="{escape(url)}">
{tags}<meta name="twitter:card" content="summary"><script data-publication-meta type="application/ld+json">{structured}</script>
</head><body><div id="root"><main><h1>{escape(book.title)}</h1><p>{escape(description)}</p>
<a href="/books">Browse books</a></main></div><script type="module" src="/assets/publication.js"></script></body></html>""")
