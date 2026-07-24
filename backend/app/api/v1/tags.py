from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.models.tag import Tag, TradeTag
from app.models.trade import Trade
from app.schemas.tag import TagCreate, TagRead

router = APIRouter(tags=["tags"])


@router.post("/tags", response_model=TagRead, status_code=201)
def create_tag(payload: TagCreate, db: Session = Depends(get_db)) -> Tag:
    tag = Tag(**payload.model_dump())
    db.add(tag)
    db.commit()
    db.refresh(tag)
    return tag


@router.get("/tags", response_model=list[TagRead])
def list_tags(db: Session = Depends(get_db)) -> list[Tag]:
    return list(db.scalars(select(Tag)))


@router.delete("/tags/{tag_id}", status_code=204)
def delete_tag(tag_id: int, db: Session = Depends(get_db)) -> None:
    tag = db.get(Tag, tag_id)
    if tag is None:
        raise HTTPException(404, "tag not found")
    db.delete(tag)
    db.commit()


@router.get("/trades/{trade_id}/tags", response_model=list[TagRead])
def get_trade_tags(trade_id: int, db: Session = Depends(get_db)) -> list[Tag]:
    if db.get(Trade, trade_id) is None:
        raise HTTPException(404, "trade not found")
    return list(
        db.scalars(select(Tag).join(TradeTag, TradeTag.tag_id == Tag.id).where(TradeTag.trade_id == trade_id))
    )


@router.put("/trades/{trade_id}/tags", response_model=list[TagRead])
def set_trade_tags(trade_id: int, payload: list[int], db: Session = Depends(get_db)) -> list[Tag]:
    """Replaces every tag on this trade with exactly the set given — same
    replace-all pattern as /trades/{id}/rule-checks."""
    if db.get(Trade, trade_id) is None:
        raise HTTPException(404, "trade not found")

    tag_ids = set(payload)
    if tag_ids:
        found = set(db.scalars(select(Tag.id).where(Tag.id.in_(tag_ids))))
        missing = tag_ids - found
        if missing:
            raise HTTPException(422, f"unknown tag_id values: {sorted(missing)}")

    db.execute(delete(TradeTag).where(TradeTag.trade_id == trade_id))
    db.add_all([TradeTag(trade_id=trade_id, tag_id=tag_id) for tag_id in tag_ids])
    db.commit()
    return list(
        db.scalars(select(Tag).join(TradeTag, TradeTag.tag_id == Tag.id).where(TradeTag.trade_id == trade_id))
    )
