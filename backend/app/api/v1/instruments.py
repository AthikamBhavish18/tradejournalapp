from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.models.instrument import Instrument
from app.schemas.instrument import InstrumentRead, InstrumentUpdate

router = APIRouter(tags=["instruments"])


@router.get("/instruments", response_model=list[InstrumentRead])
def list_instruments(db: Session = Depends(get_db)) -> list[Instrument]:
    return list(db.scalars(select(Instrument)))


@router.get("/instruments/{instrument_id}", response_model=InstrumentRead)
def get_instrument(instrument_id: int, db: Session = Depends(get_db)) -> Instrument:
    instrument = db.get(Instrument, instrument_id)
    if instrument is None:
        raise HTTPException(404, "instrument not found")
    return instrument


@router.patch("/instruments/{instrument_id}", response_model=InstrumentRead)
def update_instrument(instrument_id: int, payload: InstrumentUpdate, db: Session = Depends(get_db)) -> Instrument:
    """PRD §2.3: instrument reference data is user-editable — exchanges change contract specs."""
    instrument = db.get(Instrument, instrument_id)
    if instrument is None:
        raise HTTPException(404, "instrument not found")
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(instrument, field, value)
    db.commit()
    db.refresh(instrument)
    return instrument
