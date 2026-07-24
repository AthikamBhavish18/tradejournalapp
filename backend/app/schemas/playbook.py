from pydantic import BaseModel

from app.schemas.common import ORMModel


class PlaybookRuleCreate(BaseModel):
    text: str
    sort_order: int = 0


class PlaybookRuleUpdate(BaseModel):
    text: str | None = None
    sort_order: int | None = None
    is_active: bool | None = None


class PlaybookRuleRead(ORMModel):
    id: int
    playbook_id: int
    text: str
    sort_order: int
    is_active: bool


class PlaybookCreate(BaseModel):
    name: str
    description: str | None = None
    market: str | None = None
    is_active: bool = True
    rules: list[PlaybookRuleCreate] = []


class PlaybookUpdate(BaseModel):
    name: str | None = None
    description: str | None = None
    market: str | None = None
    is_active: bool | None = None


class PlaybookRead(ORMModel):
    id: int
    name: str
    description: str | None
    market: str | None
    is_active: bool
    rules: list[PlaybookRuleRead]


class TradeRuleCheckIn(BaseModel):
    rule_id: int
    followed: bool


class TradeRuleCheckRead(ORMModel):
    trade_id: int
    rule_id: int
    followed: bool
