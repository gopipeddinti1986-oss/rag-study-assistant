from datetime import date, datetime, time, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.auth.jwt import get_current_user
from app.database.database import get_db
from app.database.models import User
from app.repositories.analytics import Report

router = APIRouter(prefix="/analytics", tags=["Analytics"])


def report(start: date | None = None, end: date | None = None,
           user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    if start and end and start > end:
        raise HTTPException(422, "Start date must be on or before end date.")

    def midnight(day):
        if not day:
            return None
        value = datetime.combine(day, time.min, timezone.utc)
        # SQLite CURRENT_TIMESTAMP has no fractional suffix at midnight.
        if db.get_bind().dialect.name == "sqlite":
            return value.strftime("%Y-%m-%d %H:%M:%S")
        return value

    stop = end + timedelta(days=1) if end and end < date.max else None
    return Report(db, user, midnight(start), midnight(stop))


@router.get("")
def summary(data: Report = Depends(report)):
    return data.summary()


@router.get("/activity")
def history(offset: int = Query(0, ge=0, le=2147483647), limit: int = Query(10, ge=1, le=50),
            data: Report = Depends(report)):
    return data.activity(offset, limit)
