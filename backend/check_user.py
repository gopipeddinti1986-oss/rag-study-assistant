"""Report only an aggregate count when invoked explicitly."""
from sqlalchemy import func, select
from app.database.database import SessionLocal
from app.database.models import User

if __name__ == "__main__":
    with SessionLocal() as db:
        print("Registered users", db.scalar(select(func.count(User.id))))
