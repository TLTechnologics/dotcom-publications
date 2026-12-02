import json
import uuid
import hashlib
from decimal import Decimal
from fastapi.responses import StreamingResponse
from sqlalchemy.exc import IntegrityError
import csv
import io
from typing import List, Optional
from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException, Query, status, Response
from sqlalchemy.orm import Session, selectinload
from sqlalchemy import or_, func, case, update
from pydantic import BaseModel

try:
    from backend.app.core.database import get_db
    from backend.app.core.deps import require_order_manager, get_current_user
    from backend.app.models.models import Order, OrderItem, ActivityLog, Book, Notification, User
    from backend.app.schemas.schemas import OrderCreate, OrderResponse, PaginatedOrdersResponse, OrderItemBrief
    from backend.app.core.pricing import customer_price
except ImportError:
    from app.core.database import get_db
    from app.core.deps import require_order_manager, get_current_user
    from app.models.models import Order, OrderItem, ActivityLog, Book, Notification, User
    from app.schemas.schemas import OrderCreate, OrderResponse, PaginatedOrdersResponse, OrderItemBrief
    from app.core.pricing import customer_price

router = APIRouter(prefix="/orders", tags=["Orders"])

VALID_STATUSES = ["Pending", "Confirmed", "Processing", "Shipped", "Delivered", "Cancelled"]

ALLOWED_TRANSITIONS = {
    "Pending": {"Confirmed", "Cancelled"},
    "Confirmed": {"Processing", "Cancelled"},
    "Processing": {"Shipped", "Cancelled"},
    "Shipped": {"Delivered", "Cancelled"},
    "Delivered": set(),
    "Cancelled": set()
}

class OrderStatusUpdate(BaseModel):
    expected_status: str
    status: str

def serialize_order(order: Order) -> OrderResponse:
    """Helper to convert Order DB model to OrderResponse including items."""
    items_list = []
    # First try relation
    if order.items:
        items_list = [
            OrderItemBrief(
                id=item.id,
                book_id=item.book_id,
                title=item.title,
                price=float(item.price),
                quantity=item.quantity,
                cover_image=item.cover_image
            )
            for item in order.items
        ]
    elif order.items_json:
        try:
            raw = json.loads(order.items_json)
            items_list = [OrderItemBrief(**it) for it in raw]
        except Exception:
            items_list = []

    return OrderResponse(
        id=order.id,
        order_number=order.order_number,
        customer_name=order.customer_name,
        customer_email=order.customer_email,
        customer_phone=order.customer_phone,
        shipping_address=order.shipping_address,
        city=order.city,
        state=order.state,
        pincode=order.pincode,
        items_json=order.items_json,
        items=items_list,
        total_amount=float(order.total_amount),
        payment_method=order.payment_method,
        status=order.status,
        created_at=order.created_at
    )

@router.get("/mine", response_model=List[OrderResponse])
def get_my_orders(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    if current_user.role != "customer":
        raise HTTPException(status_code=403, detail="Customer account required.")
    orders = db.query(Order).options(selectinload(Order.items)).filter(Order.user_id == current_user.id).order_by(Order.created_at.desc()).all()
    return [serialize_order(order) for order in orders]

@router.post("", response_model=OrderResponse, status_code=status.HTTP_201_CREATED)
def create_order(
    payload: OrderCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Create an order for its authenticated customer and keep a purchase history."""
    if current_user.role != "customer":
        raise HTTPException(status_code=403, detail="Sign in with a customer account to place an order.")
    key = str(payload.checkout_key)
    fingerprint = hashlib.sha256(payload.model_dump_json().encode()).hexdigest()

    def replay():
        existing = db.query(Order).filter_by(user_id=current_user.id, checkout_key=key).first()
        if existing and existing.request_hash != fingerprint:
            raise HTTPException(409, "Checkout details changed. Review the cart and confirm again.")
        return serialize_order(existing) if existing else None

    previous = replay()
    if previous:
        return previous
    ids = [item.book_id for item in payload.items]
    if len(set(ids)) != len(ids):
        raise HTTPException(422, "Each title must appear once in the cart.")
    books = {b.id: b for b in db.query(Book).filter(Book.id.in_(ids), Book.is_draft.is_(False))
             .order_by(Book.id).with_for_update().all()}
    lines = []
    calculated_total = Decimal("0.00")
    changed = False
    for item in payload.items:
        book = books.get(item.book_id)
        if not book or book.availability_status not in {"in_stock", "pre_order"}:
            raise HTTPException(409, f"Cart title #{item.book_id} is unavailable. Remove it before confirming.")
        if book.stock_quantity is None or book.stock_quantity < item.quantity:
            raise HTTPException(409, {"message": f"Only {book.stock_quantity or 0} copies of {book.title} remain. Reduce the quantity and try again.",
                "updates": [{"book_id": book.id, "title": book.title, "cover_image": book.cover_image,
                    "price": float(customer_price(book.selling_price, book.discount_percent)),
                    "stock_quantity": book.stock_quantity or 0, "availability_status": book.availability_status}]})
        if book.currency != "INR" or book.selling_price < 0:
            raise HTTPException(409, "Pricing unavailable. Please contact the publisher.")
        price = customer_price(book.selling_price, book.discount_percent)
        changed |= item.title is not None and item.title != book.title
        changed |= item.price is not None and item.price != price
        changed |= (item.availability_status or "in_stock") != book.availability_status
        lines.append(dict(book_id=book.id, title=book.title, price=price, quantity=item.quantity,
                          unit_cost=book.cost_price, publisher_id_at_sale=book.publisher_id,
                          author_ids_at_sale=json.dumps([author.id for author in book.authors]), cover_image=book.cover_image))
        calculated_total += price * item.quantity
    if changed or (payload.total_amount is not None and payload.total_amount != calculated_total):
        raise HTTPException(409, {"message": "Catalogue details changed. Review your updated cart and confirm again.",
                                  "updates": [{"book_id": i, "title": b.title, "cover_image": b.cover_image,
                                               "price": float(customer_price(b.selling_price, b.discount_percent)),
                                               "stock_quantity": b.stock_quantity,
                                               "availability_status": b.availability_status} for i, b in books.items()]})
    if calculated_total > Decimal("99999999.99"):
        raise HTTPException(422, "Order exceeds the supported total.")
    for item in sorted(payload.items, key=lambda line: line.book_id):
        changed_stock = db.execute(update(Book).where(Book.id == item.book_id,
            Book.stock_quantity >= item.quantity).values(stock_quantity=Book.stock_quantity - item.quantity))
        if changed_stock.rowcount != 1:
            db.rollback()
            raise HTTPException(409, f"Only limited stock remains for title #{item.book_id}. Refresh your cart.")
    order_num = f"DCP-{datetime.now(timezone.utc).year}-{uuid.uuid4().hex.upper()}"
    items_serialized = json.dumps([{key: float(value) if key == "price" else value
        for key, value in line.items() if key not in {"unit_cost", "publisher_id_at_sale", "author_ids_at_sale"}} for line in lines])
    order = Order(
        order_number=order_num,
        checkout_key=key,
        request_hash=fingerprint,
        customer_name=payload.customer_name.strip(),
        customer_email=current_user.email,
        customer_phone=payload.customer_phone.strip(),
        shipping_address=payload.shipping_address.strip(),
        city=payload.city or "",
        state=payload.state or "",
        pincode=payload.pincode or "",
        items_json=items_serialized,
        total_amount=calculated_total,
        payment_method=payload.payment_method,
        status="Confirmed",
        created_at=datetime.now(timezone.utc),
        user_id=current_user.id,
    )
    db.add(order)
    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        previous = replay()
        if previous:
            return previous
        raise
    for line in lines:
        db.add(OrderItem(order_id=order.id, **line))

    # Activity log
    log = ActivityLog(
        action_type="create",
        entity_type="order",
        entity_id=order.id,
        entity_name=order_num,
        description=f"New book order placed by {payload.customer_name} ({len(payload.items)} items, ₹{calculated_total:.2f})"
    )
    db.add(log)

    # Trigger admin notification
    notif = Notification(
        title=f"New Order #{order_num}",
        message=f"Received order from {payload.customer_name} for ₹{calculated_total:.2f}.",
        type="order",
        link="/admin/orders"
    )
    db.add(notif)

    db.commit()
    db.refresh(order)
    return serialize_order(order)

def filtered_orders(db, search, status_filter):
    query = db.query(Order)
    if search:
        search_filter = f"%{search.strip()}%"
        query = query.filter(
            or_(
                Order.order_number.ilike(search_filter),
                Order.customer_name.ilike(search_filter),
                Order.customer_email.ilike(search_filter),
                Order.customer_phone.ilike(search_filter),
                Order.city.ilike(search_filter)
            )
        )
    if status_filter and status_filter != "all":
        query = query.filter(Order.status == status_filter)

    return query

@router.get("", response_model=PaginatedOrdersResponse)
def get_orders(
    search: Optional[str] = None,
    status_filter: Optional[str] = Query(None, alias="status"),
    page: int = Query(1, ge=1),
    limit: int = Query(20, ge=1, le=100),
    current_admin: User = Depends(require_order_manager),
    db: Session = Depends(get_db)
):
    """Retrieve paginated customer book orders (Authorized administrators only)."""
    query = filtered_orders(db, search, status_filter)
    revenue, active, delivered = query.with_entities(
        func.sum(case((Order.status != "Cancelled", Order.total_amount), else_=0)),
        func.count(case((Order.status.in_(["Confirmed", "Processing", "Shipped"]), 1))),
        func.count(case((Order.status == "Delivered", 1))),
    ).one()
    total = query.count()
    offset = (page - 1) * limit
    orders = query.options(selectinload(Order.items)).order_by(Order.created_at.desc(), Order.id.desc()).offset(offset).limit(limit).all()

    return PaginatedOrdersResponse(
        items=[serialize_order(o) for o in orders],
        total=total, revenue=revenue or 0, active=active, delivered=delivered,
        page=page,
        limit=limit,
        pages=(total + limit - 1) // limit if total > 0 else 1
    )

@router.get("/export/csv")
def export_orders_csv(
    search: Optional[str] = None,
    status_filter: Optional[str] = Query(None, alias="status"),
    current_admin: User = Depends(require_order_manager),
    db: Session = Depends(get_db)
):
    """Export orders to a downloadable CSV spreadsheet."""
    orders = filtered_orders(db, search, status_filter).order_by(Order.created_at.desc(), Order.id.desc())

    def safe_cell(value):
        if isinstance(value, str) and (value.lstrip().startswith(("=", "+", "-", "@")) or value.startswith(("\t", "\r", "\n"))):
            return "'" + value
        return value

    def rows():
        yield ["Order Number", "Date", "Customer Name", "Email", "Phone", "Shipping Address",
               "City", "State", "Pincode", "Total Amount (INR)", "Payment Method", "Status"]
        for order in orders.yield_per(500):
            yield [order.order_number, order.created_at.strftime("%Y-%m-%d %H:%M:%S"), order.customer_name,
                   order.customer_email, order.customer_phone, order.shipping_address, order.city, order.state,
                   order.pincode, f"{order.total_amount:.2f}", order.payment_method, order.status]

    def stream():
        output = io.StringIO()
        writer = csv.writer(output)
        for row in rows():
            writer.writerow(safe_cell(value) for value in row)
            yield output.getvalue()
            output.seek(0)
            output.truncate()

    return StreamingResponse(
        stream(),
        media_type="text/csv",
        headers={"Content-Disposition": f"attachment; filename=dotcom_orders_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"}
    )

@router.get("/{order_id}", response_model=OrderResponse)
def get_order_details(
    order_id: int,
    current_admin: User = Depends(require_order_manager),
    db: Session = Depends(get_db)
):
    """Get single customer order details with line items."""
    order = db.query(Order).filter(Order.id == order_id).first()
    if not order:
        raise HTTPException(status_code=404, detail="Order not found")
    return serialize_order(order)

@router.patch("/{order_id}/status", response_model=OrderResponse)
def update_order_status(
    order_id: int,
    payload: OrderStatusUpdate,
    current_admin: User = Depends(require_order_manager),
    db: Session = Depends(get_db)
):
    """Update order fulfillment status with state machine transition validation."""
    order = db.query(Order).filter(Order.id == order_id).first()
    if not order:
        raise HTTPException(status_code=404, detail="Order not found")
    
    new_status = payload.status
    if new_status not in VALID_STATUSES:
        raise HTTPException(
            status_code=400,
            detail=f"Invalid status '{new_status}'. Allowed: {', '.join(VALID_STATUSES)}"
        )

    # Validate transition
    if order.status == new_status:
        return serialize_order(order)
    if order.status != payload.expected_status:
        raise HTTPException(409, "Order status changed. Refresh orders before updating.")
    allowed = ALLOWED_TRANSITIONS.get(order.status, set())
    if new_status != order.status and new_status not in allowed:
        raise HTTPException(
            status_code=400,
            detail=f"Cannot transition order from '{order.status}' to '{new_status}'. Allowed transitions: {', '.join(allowed) or 'None'}"
        )

    prev_status = order.status
    if db.query(Order).filter_by(id=order.id, status=prev_status).update({"status": new_status}) != 1:
        db.rollback()
        raise HTTPException(409, "Order status changed. Refresh orders before updating.")
    if new_status == "Cancelled":
        for item in order.items:
            if item.book_id is not None:
                db.execute(update(Book).where(Book.id == item.book_id).values(
                    stock_quantity=Book.stock_quantity + item.quantity))
    
    log = ActivityLog(
        user_id=current_admin.id,
        user_name=current_admin.username,
        action_type="update",
        entity_type="order",
        entity_id=order.id,
        entity_name=order.order_number,
        description=f"Order {order.order_number} status updated from '{prev_status}' to '{new_status}' by {current_admin.username}"
    )
    db.add(log)
    db.commit()
    db.refresh(order)
    return serialize_order(order)
