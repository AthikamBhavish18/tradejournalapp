from pydantic import BaseModel

from app.models.enums import TagKind
from app.schemas.common import ORMModel


class TagCreate(BaseModel):
    name: str
    kind: TagKind
    color: str


class TagRead(ORMModel):
    id: int
    name: str
    kind: TagKind
    color: str
