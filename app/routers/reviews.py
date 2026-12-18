from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import Response
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..db import get_db
from ..deps import get_current_user, require_owner_or_admin
from ..models import Restaurant, Review, User
from ..schemas import ReviewCreate, ReviewOut
from ..csrf import check_csrf

router = APIRouter(prefix="/api/restaurants", tags=["reviews"])


@router.post("/{rid}/reviews", status_code=201, response_model=ReviewOut)
def create_review(
    rid: int, payload: ReviewCreate, request: Request,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    if request.cookies.get("session"):
        check_csrf(request)
    if db.get(Restaurant, rid) is None:
        raise HTTPException(status_code=404, detail="restaurant not found")

    review = Review(restaurant_id=rid, owner_id=user.id, **payload.model_dump())
    db.add(review)
    try:
        db.flush()
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail={"error": "этот автор уже оставлял отзыв на этот ресторан", "field": "author"},
        )
    db.refresh(review)
    return review


@router.get("/{rid}/reviews", response_model=list[ReviewOut])
def list_reviews(rid: int, db: Session = Depends(get_db)):
    if db.get(Restaurant, rid) is None:
        raise HTTPException(status_code=404, detail="restaurant not found")
    stmt = select(Review).where(Review.restaurant_id == rid).order_by(Review.id)
    return db.execute(stmt).scalars().all()


@router.patch("/{rid}/reviews/{rev_id}", response_model=ReviewOut)
def update_review(
    rid: int, rev_id: int, payload: ReviewCreate, request: Request,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    if request.cookies.get("session"):
        check_csrf(request)
    rv = db.get(Review, rev_id)
    if rv is None or rv.restaurant_id != rid:
        raise HTTPException(status_code=404, detail="not found")
    require_owner_or_admin(rv.owner_id, user)
    for k, v in payload.model_dump().items():
        setattr(rv, k, v)
    db.commit()
    db.refresh(rv)
    return rv


@router.delete("/{rid}/reviews/{rev_id}", status_code=204)
def delete_review(
    rid: int, rev_id: int, request: Request,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    if request.cookies.get("session"):
        check_csrf(request)
    rv = db.get(Review, rev_id)
    if rv is None or rv.restaurant_id != rid:
        raise HTTPException(status_code=404, detail="not found")
    require_owner_or_admin(rv.owner_id, user)
    db.delete(rv)
    db.commit()
    return Response(status_code=204)