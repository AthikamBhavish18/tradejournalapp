from pydantic import BaseModel, ConfigDict


class ORMModel(BaseModel):
    """Base for response schemas read directly off SQLAlchemy model instances."""

    model_config = ConfigDict(from_attributes=True)
