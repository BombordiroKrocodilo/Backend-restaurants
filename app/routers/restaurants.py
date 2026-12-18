from fastapi import APIRouter, Depends, Query, HTTPException, Request, Response
from fastapi.responses import Response as FastAPIResponse
from sqlalchemy import select, func
from sqlalchemy.orm import Session
from typing import Optional

from ..db import get_db
from ..deps import get_current_user, get_current_user_optional, require_owner_or_admin
from ..models import Restaurant, Review, User
from ..schemas import RestaurantCreate, RestaurantUpdate, RestaurantOut
from ..csrf import check_csrf
from ..services.reports_client import notify_report, ReportsUnavailable
from ..events import publish_restaurant_created
from ..cache import get_json, set_json, invalidate_stats

router = APIRouter(prefix="/api/restaurants", tags=["restaurants"])


@router.post("", status_code=201, response_model=RestaurantOut)
def create_restaurant(
    payload: RestaurantCreate,
    request: Request,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    if request.cookies.get("session"):
        check_csrf(request)
    r = Restaurant(**payload.model_dump(), owner_id=user.id)
    db.add(r)
    db.commit()
    db.refresh(r)

    try:
        notify_report(r.id)
    except ReportsUnavailable:
        raise HTTPException(status_code=503, detail="reports service unavailable")

    publish_restaurant_created(r.id, r.title)
    invalidate_stats()
    return r


@router.get("", response_model=list[RestaurantOut])
def list_restaurants(
    limit: Optional[int] = None,
    offset: int = 0,
    cuisine: Optional[str] = None,
    q: Optional[str] = Query(None, description="Поиск по названию без учёта регистра"),
    db: Session = Depends(get_db),
    _: User | None = Depends(get_current_user_optional),
):
    stmt = select(Restaurant)
    if cuisine is not None:
        stmt = stmt.where(Restaurant.cuisine == cuisine)
    if q:
        stmt = stmt.where(func.lower(Restaurant.title).like(f"{q.lower()}%"))
    stmt = stmt.order_by(Restaurant.id).offset(offset)
    if limit is not None:
        stmt = stmt.limit(limit)
    return db.execute(stmt).scalars().all()


@router.get("/stats")
def stats(response: FastAPIResponse, db: Session = Depends(get_db)):
    cached = get_json("stats:restaurants")
    if cached is not None:
        response.headers["X-Cache"] = "HIT"
        return cached

    rows = db.execute(
        select(
            Restaurant.id, Restaurant.title,
            func.count(Review.id).label("reviews_count"),
            func.avg(Review.rating).label("avg_rating"),
        )
        .outerjoin(Review, Review.restaurant_id == Restaurant.id)
        .group_by(Restaurant.id, Restaurant.title)
        .order_by(Restaurant.id)
    ).all()

    result = [
        {
            "restaurant_id": r.id,
            "title": r.title,
            "reviews_count": int(r.reviews_count or 0),
            "avg_rating": float(r.avg_rating) if r.avg_rating is not None else None,
        }
        for r in rows
    ]
    set_json("stats:restaurants", result, ttl=60)
    response.headers["X-Cache"] = "MISS"
    return result


@router.get("/{rid}", response_model=RestaurantOut)
def get_restaurant(rid: int, db: Session = Depends(get_db)):
    r = db.get(Restaurant, rid)
    if r is None:
        raise HTTPException(status_code=404, detail="not found")
    return r


@router.patch("/{rid}", response_model=RestaurantOut)
def update_restaurant(
    rid: int, payload: RestaurantUpdate, request: Request,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    if request.cookies.get("session"):
        check_csrf(request)
    r = db.get(Restaurant, rid)
    if r is None:
        raise HTTPException(status_code=404, detail="not found")
    require_owner_or_admin(r.owner_id, user)
    for k, v in payload.model_dump(exclude_unset=True).items():
        setattr(r, k, v)
    db.commit()
    db.refresh(r)
    invalidate_stats()
    return r


@router.put("/{rid}", response_model=RestaurantOut)
def replace_restaurant(
    rid: int, payload: RestaurantCreate, request: Request,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    if request.cookies.get("session"):
        check_csrf(request)
    r = db.get(Restaurant, rid)
    if r is None:
        raise HTTPException(status_code=404, detail="not found")
    require_owner_or_admin(r.owner_id, user)
    for k, v in payload.model_dump().items():
        setattr(r, k, v)
    db.commit()
    db.refresh(r)
    invalidate_stats()
    return r


@router.delete("/{rid}", status_code=204)
def delete_restaurant(
    rid: int, request: Request,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    if request.cookies.get("session"):
        check_csrf(request)
    r = db.get(Restaurant, rid)
    if r is None:
        raise HTTPException(status_code=404, detail="not found")
    require_owner_or_admin(r.owner_id, user)
    db.delete(r)
    db.commit()
    invalidate_stats()
    return Response(status_code=204)