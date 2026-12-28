from sqlalchemy import select
from app.database.models import ChatHistory, Owned, User


def find_user(db, email):
    return db.scalar(select(User).where(User.email == email))


def history_for(db, email, limit):
    return db.scalars(select(ChatHistory).where(ChatHistory.user_email == email)
                      .order_by(ChatHistory.created_at.desc(), ChatHistory.id.desc())
                      .limit(limit)).all()


class OwnedRepository:
    """Bind to the authenticated principal once per request."""
    def __init__(self, db, user):
        if user.id is None:
            raise ValueError("A persisted user is required")
        self.db = db
        self.owner = user.id

    def _query(self, model):
        if not issubclass(model, Owned):
            raise TypeError("Expected an owned model")
        return select(model).where(model.user_id == self.owner)

    def get(self, model, key):
        return self.db.scalar(self._query(model).where(model.id == key))

    def list(self, model, limit=50):
        return self.db.scalars(self._query(model).order_by(model.created_at.desc(), model.id)
                               .limit(max(1, min(limit, 100)))).all()

    def create(self, model, **fields):
        self._query(model)
        row = model(user_id=self.owner, **fields)
        self.db.add(row)
        self.db.flush()
        return row

    def update(self, model, key, **fields):
        allowed = {c.name for c in model.__table__.columns if not c.foreign_keys}
        if fields.keys() - (allowed - {"id", "created_at", "updated_at"}):
            raise ValueError("Cannot modify identity, ownership or relationships")
        row = self.get(model, key)
        if row is not None:
            for name, value in fields.items():
                setattr(row, name, value)
            self.db.flush()
        return row

    def delete(self, model, key):
        row = self.get(model, key)
        if row is None:
            return False
        self.db.delete(row)
        self.db.flush()
        return True
