import json
from collections import defaultdict
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session
from datetime import date, datetime, timedelta, timezone
from sqlalchemy import func, case, extract

try:
    from backend.app.core.database import get_db
    from backend.app.core.deps import require_admin
    from backend.app.models.models import Book, Author, Category, Publisher, ActivityLog, Order, OrderItem, User
    from backend.app.schemas.schemas import (
        DashboardStats, ActivityLogResponse, DashboardAnalytics,
        MonthlyRevenueItem, OrderStatusCount, TopSellingBook, SalesMetric, OrderResponse, OrderItemBrief
    )
    from backend.app.api.books import BOOK_RELATIONS, serialize_book
except ImportError:
    from app.core.database import get_db
    from app.core.deps import require_admin
    from app.models.models import Book, Author, Category, Publisher, ActivityLog, Order, OrderItem, User
    from app.schemas.schemas import (
        DashboardStats, ActivityLogResponse, DashboardAnalytics,
        MonthlyRevenueItem, OrderStatusCount, TopSellingBook, SalesMetric, OrderResponse, OrderItemBrief
    )
    from app.api.books import BOOK_RELATIONS, serialize_book

router = APIRouter(prefix="/dashboard", tags=["Dashboard"])

@router.get("/stats", response_model=DashboardStats)
def get_dashboard_stats(
    current_user: User = Depends(require_admin),
    db: Session = Depends(get_db)
):
    """Retrieve comprehensive publishing house metrics calculated from live database records."""
    total_books = db.query(Book).count()
    published_books = db.query(Book).filter(Book.is_draft == False).count()
    draft_books = db.query(Book).filter(Book.is_draft == True).count()
    total_authors = db.query(Author).count()
    total_categories = db.query(Category).count()
    total_publishers = db.query(Publisher).count()

    # Order and Revenue Metrics
    total_orders = db.query(Order).count()
    revenue_sum = db.query(func.sum(Order.total_amount)).filter(Order.status != "Cancelled").scalar()
    total_revenue = float(revenue_sum or 0.0)

    pending_orders = db.query(Order).filter(Order.status == "Confirmed").count()
    processing_orders = db.query(Order).filter(Order.status == "Processing").count()
    completed_orders = db.query(Order).filter(Order.status.in_(["Shipped", "Delivered"])).count()
    cancelled_orders = db.query(Order).filter(Order.status == "Cancelled").count()

    recent_books = db.query(Book).options(*BOOK_RELATIONS).order_by(Book.created_at.desc()).limit(6).all()
    featured_books = db.query(Book).options(*BOOK_RELATIONS).filter(Book.is_featured == True).order_by(Book.updated_at.desc()).limit(6).all()
    low_stock_books = db.query(Book).options(*BOOK_RELATIONS).filter(Book.is_draft.is_(False),
        Book.stock_quantity.isnot(None), Book.stock_quantity <= 3).order_by(Book.stock_quantity, Book.title).all()
    activities = db.query(ActivityLog).order_by(ActivityLog.timestamp.desc()).limit(10).all()

    return DashboardStats(
        total_books=total_books,
        published_books=published_books,
        draft_books=draft_books,
        total_authors=total_authors,
        total_categories=total_categories,
        total_publishers=total_publishers,
        total_orders=total_orders,
        total_revenue=total_revenue,
        pending_orders=pending_orders,
        processing_orders=processing_orders,
        completed_orders=completed_orders,
        cancelled_orders=cancelled_orders,
        recently_added_books=[serialize_book(b, include_cost=True) for b in recent_books],
        featured_books=[serialize_book(b, include_cost=True) for b in featured_books],
        low_stock_books=[serialize_book(b, include_cost=True) for b in low_stock_books],
        recent_activity=[
            ActivityLogResponse(
                id=a.id,
                user_id=a.user_id,
                user_name=a.user_name,
                action_type=a.action_type,
                entity_type=a.entity_type,
                entity_id=a.entity_id,
                entity_name=a.entity_name,
                description=a.description,
                ip_address=a.ip_address,
                timestamp=a.timestamp
            )
            for a in activities
        ]
    )

@router.get("/analytics", response_model=DashboardAnalytics)
def get_dashboard_analytics(
    current_user: User = Depends(require_admin),
    db: Session = Depends(get_db)
):
    """Retrieve detailed charts and sales analytics aggregated from orders."""
    counts = dict(db.query(Order.status, func.count(Order.id)).group_by(Order.status).all())
    status_distribution = [OrderStatusCount(status=status, count=counts.get(status, 0))
                           for status in ["Pending", "Confirmed", "Processing", "Shipped", "Delivered", "Cancelled"]]
    year, month = extract("year", Order.created_at), extract("month", Order.created_at)
    revenue = func.sum(case((Order.status != "Cancelled", Order.total_amount), else_=0))
    monthly_revenue = [
        MonthlyRevenueItem(month=date(int(y), int(m), 1).strftime("%b %Y"), revenue=amount, orders_count=count)
        for y, m, amount, count in db.query(year, month, revenue, func.count(Order.id))
            .group_by(year, month).order_by(year, month)
    ]
    sales = {}
    for book_id, title, cover, units, amount in (
        db.query(OrderItem.book_id, func.max(OrderItem.title), func.max(OrderItem.cover_image),
                 func.sum(OrderItem.quantity), func.sum(OrderItem.quantity * OrderItem.price))
        .join(Order).filter(Order.status != "Cancelled", OrderItem.book_id.isnot(None)).group_by(OrderItem.book_id)
    ):
        sales[book_id] = TopSellingBook(book_id=book_id, title=title, cover_image=cover, units_sold=units, total_revenue=amount)
    # Older orders may predate normalized line items.
    for (snapshot,) in db.query(Order.items_json).filter(~Order.items.any(), Order.status != "Cancelled").yield_per(200):
        try:
            lines = [OrderItemBrief(**item) for item in json.loads(snapshot)]
        except (ValueError, TypeError):
            continue
        for line in lines:
            if line.book_id:
                book = sales.setdefault(line.book_id, TopSellingBook(book_id=line.book_id, title=line.title,
                    cover_image=line.cover_image, units_sold=0, total_revenue=0))
                book.units_sold += line.quantity
                book.total_revenue += line.quantity * line.price
    top_books = sorted(sales.values(), key=lambda book: book.total_revenue, reverse=True)[:5]
    recent_orders = db.query(Order.id, Order.order_number, Order.status, Order.total_amount, Order.created_at).order_by(
        Order.created_at.desc(), Order.id.desc()).limit(5).all()

    books = db.query(Book).options(*BOOK_RELATIONS).all()
    authors = db.query(Author).all()
    publishers = db.query(Publisher).all()
    book_sales = {b.id: SalesMetric(id=b.id, name=b.title) for b in books}
    author_sales = {a.id: SalesMetric(id=a.id, name=a.name) for a in authors}
    publisher_sales = {p.id: SalesMetric(id=p.id, name=p.name) for p in publishers}
    book_lookup = {b.id: b for b in books}
    cutoff = datetime.now(timezone.utc).replace(tzinfo=None) - timedelta(days=30)
    orders_seen = defaultdict(set)
    total_profit = 0.0
    profit_known = False
    unknown_profit = False
    unknown_metrics = set()
    for item, order_date in db.query(OrderItem, Order.created_at).join(Order).filter(Order.status != "Cancelled").all():
        line_revenue = float(item.price * item.quantity)
        line_profit = float((item.price - item.unit_cost) * item.quantity) if item.unit_cost is not None else None
        if line_profit is not None:
            total_profit += line_profit
            profit_known = True
        else:
            unknown_profit = True
        book = book_lookup.get(item.book_id)
        if not book:
            continue
        targets = [("book", book_sales[book.id])]
        try:
            author_ids = json.loads(item.author_ids_at_sale) if item.author_ids_at_sale else [a.id for a in book.authors]
        except (ValueError, TypeError):
            author_ids = []
        targets += [("author", author_sales[author_id]) for author_id in author_ids if author_id in author_sales]
        publisher_id = item.publisher_id_at_sale or book.publisher_id
        if publisher_id in publisher_sales:
            targets.append(("publisher", publisher_sales[publisher_id]))
        for kind, metric in targets:
            metric.units_sold += item.quantity
            metric.revenue += line_revenue
            orders_seen[(kind, metric.id)].add(item.order_id)
            if order_date and order_date >= cutoff:
                metric.units_last_30_days += item.quantity
            if line_profit is None:
                unknown_metrics.add((kind, metric.id))
                metric.gross_profit = None
            elif (kind, metric.id) not in unknown_metrics:
                metric.gross_profit = (metric.gross_profit or 0) + line_profit
    for kind, metrics in (("book", book_sales), ("author", author_sales), ("publisher", publisher_sales)):
        for metric in metrics.values():
            metric.order_count = len(orders_seen[(kind, metric.id)])
    if db.query(Order.id).filter(Order.status != "Cancelled", ~Order.items.any()).first():
        unknown_profit = True

    return DashboardAnalytics(
        monthly_revenue=monthly_revenue,
        order_status_distribution=status_distribution,
        top_selling_books=top_books,
        book_sales=sorted(book_sales.values(), key=lambda metric: metric.units_sold, reverse=True),
        author_sales=sorted(author_sales.values(), key=lambda metric: metric.units_sold, reverse=True),
        publisher_sales=sorted(publisher_sales.values(), key=lambda metric: metric.units_sold, reverse=True),
        gross_profit=total_profit if profit_known and not unknown_profit else None,
        recent_orders=recent_orders
    )

@router.get("/activity", response_model=list[ActivityLogResponse])
def get_all_activity(
    limit: int = Query(50, ge=1, le=200),
    current_user: User = Depends(require_admin),
    db: Session = Depends(get_db)
):
    """Retrieve historical administrator activity log."""
    activities = db.query(ActivityLog).order_by(ActivityLog.timestamp.desc()).limit(limit).all()
    return [
        ActivityLogResponse(
            id=a.id,
            user_id=a.user_id,
            user_name=a.user_name,
            action_type=a.action_type,
            entity_type=a.entity_type,
            entity_id=a.entity_id,
            entity_name=a.entity_name,
            description=a.description,
            ip_address=a.ip_address,
            timestamp=a.timestamp
        )
        for a in activities
    ]
