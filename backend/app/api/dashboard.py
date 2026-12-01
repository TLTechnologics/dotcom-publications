import json
from collections import defaultdict
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session
from datetime import date
from sqlalchemy import func, case, extract

try:
    from backend.app.core.database import get_db
    from backend.app.core.deps import require_admin
    from backend.app.models.models import Book, Author, Category, Publisher, ActivityLog, Order, OrderItem, User
    from backend.app.schemas.schemas import (
        DashboardStats, ActivityLogResponse, DashboardAnalytics,
        MonthlyRevenueItem, OrderStatusCount, TopSellingBook, OrderResponse, OrderItemBrief
    )
    from backend.app.api.books import BOOK_RELATIONS, serialize_book
except ImportError:
    from app.core.database import get_db
    from app.core.deps import require_admin
    from app.models.models import Book, Author, Category, Publisher, ActivityLog, Order, OrderItem, User
    from app.schemas.schemas import (
        DashboardStats, ActivityLogResponse, DashboardAnalytics,
        MonthlyRevenueItem, OrderStatusCount, TopSellingBook, OrderResponse, OrderItemBrief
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
        recently_added_books=[serialize_book(b) for b in recent_books],
        featured_books=[serialize_book(b) for b in featured_books],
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

    return DashboardAnalytics(
        monthly_revenue=monthly_revenue,
        order_status_distribution=status_distribution,
        top_selling_books=top_books,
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
