"""Bounded, owner-scoped aggregates. No question answers or file bodies leave SQL."""
from datetime import datetime, timezone

from sqlalchemy import Integer, String, and_, case, cast, func, literal, select, union_all

from app.database.models import (
    CardReview, ChatHistory, Conversation, Document, Flashcard, Message, Quiz, QuizAttempt, StudyNote,
)


def percent(n, total):
    return round(100 * n / total, 1) if total else None


class Report:
    def __init__(self, db, user, start, stop):
        self.db, self.user = db, user
        self.start, self.stop = start, stop

    def filters(self, model):
        conditions = [ChatHistory.user_email == self.user.email if model is ChatHistory
                      else model.user_id == self.user.id]
        if model is Message:
            conditions.extend([Message.role == "user", Message.imported.is_(False)])
        if self.start is not None:
            conditions.append(model.created_at >= literal(self.start))
        if self.stop is not None:
            conditions.append(model.created_at < literal(self.stop))
        return conditions

    def count(self, model):
        return select(func.count()).select_from(model).where(*self.filters(model)).scalar_subquery()

    def attempts(self, *columns):
        return select(*columns).select_from(QuizAttempt).join(Quiz, and_(
            Quiz.id == QuizAttempt.quiz_id, Quiz.user_id == QuizAttempt.user_id
        )).where(*self.filters(QuizAttempt))

    def topics(self):
        name = func.coalesce(func.nullif(func.trim(Quiz.settings["topic"].as_string()), ""), Quiz.title)
        grouped = self.attempts(
            func.min(name).label("topic"), func.sum(QuizAttempt.score).label("correct"),
            func.sum(QuizAttempt.total).label("total")
        ).group_by(func.lower(name)).cte("topics")
        c = grouped.c
        rate = 100.0 * c.correct / c.total
        groups = []
        for key, condition, order in [
            ("weak", rate < 60, rate.asc()), ("strong", rate >= 80, rate.desc())
        ]:
            top = select(grouped).where(condition).order_by(order, c.total.desc(), c.topic).limit(5).subquery()
            groups.append(select(literal(key).label("band"), top))
        result = {"weak": [], "strong": []}
        ranked = union_all(*groups).subquery()
        cols = ranked.c
        rank = case((cols.band == "weak", cols.correct), else_=-cols.correct) * 1.0 / cols.total
        for row in self.db.execute(select(ranked).order_by(cols.band, rank, cols.total.desc(), cols.topic)):
            result[row.band].append(dict(topic=row.topic, correct=row.correct, total=row.total,
                                         accuracy=percent(row.correct, row.total)))
        return result

    def cards(self):
        due = (Flashcard.due_at.is_(None) | (Flashcard.due_at <= datetime.now(timezone.utc)))
        total, due_now, right, wrong, reviewed = self.db.execute(select(
            func.count(), func.count().filter(due), func.sum(Flashcard.right_count),
            func.sum(Flashcard.wrong_count),
            func.count().filter(Flashcard.right_count + Flashcard.wrong_count > 0)
        ).select_from(Flashcard).where(Flashcard.user_id == self.user.id)).one()
        if self.start is not None or self.stop is not None:
            right, wrong, reviewed = self.db.execute(select(
                func.count().filter(CardReview.correct.is_(True)),
                func.count().filter(CardReview.correct.is_(False)),
                func.count(func.distinct(CardReview.card_id))
            ).where(*self.filters(CardReview))).one()
        right, wrong = right or 0, wrong or 0
        return dict(total_now=total, due_now=due_now, reviewed=reviewed, correct=right,
                    incorrect=wrong, recall=percent(right, right + wrong))

    def summary(self):
        documents, conversations, questions = self.db.execute(select(
            self.count(Document), self.count(Conversation), self.count(Message) + self.count(ChatHistory)
        )).one()
        completed, attempts, correct, total, average = self.db.execute(self.attempts(
            func.count(func.distinct(QuizAttempt.quiz_id)), func.count(),
            func.sum(QuizAttempt.score), func.sum(QuizAttempt.total),
            func.avg(100.0 * QuizAttempt.score / QuizAttempt.total)
        )).one()
        return dict(documents=documents, conversations=conversations, questions=questions,
                    quizzes_completed=completed, attempts=attempts, correct=correct or 0,
                    total=total or 0, accuracy=percent(correct, total),
                    average_score=round(float(average), 1) if attempts else None,
                    topics=self.topics() if attempts else {"weak": [], "strong": []},
                    cards=self.cards())

    def activity(self, offset, limit):
        def events(model, kind, title, score=None, total=None):
            columns = (model.created_at.label("at"), literal(kind).label("kind"),
                       cast(model.id, String).label("key"), func.substr(title, 1, 160).label("title"),
                       score.label("score") if score is not None else cast(None, Integer).label("score"),
                       total.label("total") if total is not None else cast(None, Integer).label("total"))
            query = (self.attempts(*columns) if model is QuizAttempt
                     else select(*columns).where(*self.filters(model)))
            # Each source only needs to contribute its newest page candidates.
            newest = query.order_by(model.created_at.desc(), columns[2].desc()).limit(offset + limit + 1)
            return select(newest.subquery())

        feed = union_all(
            events(Document, "upload", Document.filename),
            events(Conversation, "conversation", Conversation.title),
            events(Message, "question", Message.content),
            events(ChatHistory, "legacy", ChatHistory.question),
            events(StudyNote, "note", StudyNote.title),
            events(QuizAttempt, "quiz", Quiz.title, QuizAttempt.score, QuizAttempt.total),
            events(CardReview, "review", case((CardReview.correct, "Correct"), else_="Incorrect")),
        ).subquery()
        rows = self.db.execute(select(feed).order_by(feed.c.at.desc(), feed.c.kind, feed.c.key.desc())
                               .offset(offset).limit(limit + 1)).mappings().all()
        return dict(items=[dict(r) for r in rows[:limit]],
                    next_offset=offset + limit if len(rows) > limit else None)
