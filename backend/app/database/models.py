from datetime import datetime, timezone
from uuid import uuid4

from sqlalchemy import (
    Boolean, CheckConstraint, Column, DateTime, ForeignKey, ForeignKeyConstraint,
    Index, Integer, JSON, String, Text, UniqueConstraint, Uuid, func,
)
from sqlalchemy.orm import relationship
from sqlalchemy.types import TypeDecorator

from app.database.database import Base


class UTCDateTime(TypeDecorator):
    """SQLite drops offsets, so restore UTC on reads."""
    impl = DateTime(timezone=True)
    cache_ok = True

    def process_bind_param(self, value, dialect):
        if value is None:
            return None
        if value.utcoffset() is None:
            raise ValueError("Expected an aware timestamp")
        return value.astimezone(timezone.utc)

    def process_result_value(self, value, dialect):
        if value is None:
            return None
        return value.replace(tzinfo=timezone.utc) if value.tzinfo is None else value.astimezone(timezone.utc)


class Timestamped:
    created_at = Column(UTCDateTime(), nullable=False, server_default=func.now())


class User(Timestamped, Base):
    __tablename__ = "users"
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, nullable=False)
    email = Column(String, unique=True, index=True, nullable=False)
    hashed_password = Column(String, nullable=False)
    session_version = Column(Integer, nullable=False, server_default="0")
    reset_digest = Column(String(64), unique=True, index=True)
    reset_until = Column(UTCDateTime())
    history = relationship("ChatHistory", back_populates="user", passive_deletes="all")


class ChatHistory(Timestamped, Base):
    __tablename__ = "chat_history"
    __table_args__ = (Index("ix_history_owner_time", "user_email", "created_at", "id"),)
    id = Column(Integer, primary_key=True, index=True)
    user_email = Column(String, ForeignKey("users.email"), nullable=False, index=True)
    question = Column(Text, nullable=False)
    answer = Column(Text, nullable=False)
    user = relationship("User", back_populates="history")


class Owned(Timestamped):
    id = Column(Uuid, primary_key=True, default=uuid4)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)


def parent_fk(column, table):
    return ForeignKeyConstraint(
        ["user_id", column], [f"{table}.user_id", f"{table}.id"], ondelete="CASCADE"
    )


class Document(Owned, Base):
    __tablename__ = "documents"
    __table_args__ = (
        UniqueConstraint("user_id", "id"),
        UniqueConstraint("user_id", "filename"),
        Index("ix_documents_owner_checksum", "user_id", "checksum", unique=True),
        CheckConstraint("page_count > 0"),
        CheckConstraint("status IN ('queued','processing','ready','failed','deleting','delete_failed')",
                        name="ck_document_status"),
    )
    filename = Column(String(255), nullable=False)
    object_key = Column(String(512), unique=True, nullable=False)
    page_count = Column(Integer)
    embedding_model = Column(String(512))
    checksum = Column(String(64))
    storage = Column(String(16), nullable=False, server_default="local")
    status = Column(String(16), nullable=False, server_default="ready", index=True)
    error = Column(String(240))
    attempts = Column(Integer, nullable=False, server_default="0")
    chunks = relationship("DocumentChunk", back_populates="document", passive_deletes="all")


class DocumentChunk(Owned, Base):
    __tablename__ = "document_chunks"
    __table_args__ = (
        parent_fk("document_id", "documents"),
        UniqueConstraint("document_id", "position"),
        CheckConstraint("position >= 0 AND page > 0"),
    )
    document_id = Column(Uuid, nullable=False)
    position = Column(Integer, nullable=False)
    page = Column(Integer, nullable=False)
    vector_key = Column(String(256), nullable=False)
    document = relationship("Document", back_populates="chunks")


class Conversation(Owned, Base):
    __tablename__ = "conversations"
    __table_args__ = (UniqueConstraint("user_id", "id"),)
    title = Column(String(255), nullable=False)
    # Keep a missing document pinned until the owner explicitly changes scope.
    document_id = Column(Uuid)
    revision = Column(Integer, nullable=False, server_default="0")
    history_from = Column(Integer, nullable=False, server_default="0")
    updated_at = Column(UTCDateTime())
    messages = relationship("Message", order_by="Message.position", passive_deletes="all")


class Message(Owned, Base):
    __tablename__ = "messages"
    __table_args__ = (
        parent_fk("conversation_id", "conversations"),
        UniqueConstraint("conversation_id", "position"),
        CheckConstraint("position >= 0 AND role IN ('user','assistant','system')"),
    )
    conversation_id = Column(Uuid, nullable=False)
    position = Column(Integer, nullable=False)
    role = Column(String(16), nullable=False)
    imported = Column(Boolean, nullable=False, server_default="0")
    content = Column(Text, nullable=False)
    citations = Column(JSON)


class Quiz(Owned, Base):
    __tablename__ = "quizzes"
    __table_args__ = (UniqueConstraint("user_id", "id"),)
    title = Column(String(255), nullable=False)
    settings = Column(JSON)
    questions = relationship("QuizQuestion", order_by="QuizQuestion.position", passive_deletes="all")
    attempts = relationship("QuizAttempt", passive_deletes="all")


class QuizQuestion(Owned, Base):
    __tablename__ = "quiz_questions"
    __table_args__ = (
        parent_fk("quiz_id", "quizzes"),
        UniqueConstraint("quiz_id", "position"),
        CheckConstraint("position >= 0"),
    )
    quiz_id = Column(Uuid, nullable=False)
    position = Column(Integer, nullable=False)
    question = Column(Text, nullable=False)
    answer = Column(Text, nullable=False)
    details = Column(JSON)


class QuizAttempt(Owned, Base):
    __tablename__ = "quiz_attempts"
    __table_args__ = (
        parent_fk("quiz_id", "quizzes"),
        Index("ix_attempt_quiz_time", "quiz_id", "created_at"),
        CheckConstraint("total > 0 AND score BETWEEN 0 AND total"),
    )
    quiz_id = Column(Uuid, nullable=False)
    score = Column(Integer, nullable=False)
    total = Column(Integer, nullable=False)
    responses = Column(JSON)


class Flashcard(Owned, Base):
    __tablename__ = "flashcards"
    front = Column(Text, nullable=False)
    back = Column(Text, nullable=False)
    deck_id = Column(Uuid)
    details = Column(JSON)
    right_count = Column(Integer, nullable=False, server_default="0")
    wrong_count = Column(Integer, nullable=False, server_default="0")
    interval_days = Column(Integer, nullable=False, server_default="0")
    due_at = Column(UTCDateTime())
    __table_args__ = (Index("ix_flashcards_owner_deck", "user_id", "deck_id"),
                      Index("ix_card_owner_id", "user_id", "id", unique=True))


class CardReview(Owned, Base):
    __tablename__ = "card_reviews"
    __table_args__ = (parent_fk("card_id", "flashcards"),)
    card_id = Column(Uuid, nullable=False)
    correct = Column(Boolean, nullable=False)


class StudyNote(Owned, Base):
    __tablename__ = "study_notes"
    title = Column(String(255), nullable=False)
    body = Column(Text, nullable=False)
    details = Column(JSON)


class UserProgress(Owned, Base):
    __tablename__ = "user_progress"
    __table_args__ = (
        UniqueConstraint("user_id", "topic"),
        CheckConstraint("percent BETWEEN 0 AND 100"),
    )
    topic = Column(String(255), nullable=False)
    percent = Column(Integer, nullable=False)
    updated_at = Column(UTCDateTime(), nullable=False, server_default=func.now(), onupdate=func.now())


for model in (Document, Conversation, Message, QuizAttempt, CardReview, StudyNote):
    Index(f"ix_{model.__tablename__}_activity", model.user_id, model.created_at, model.id)
