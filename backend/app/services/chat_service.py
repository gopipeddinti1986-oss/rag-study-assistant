from app.database.database import transaction
from app.database.models import ChatHistory


def save_chat(db, user_email, question, answer):
    with transaction(db):
        chat = ChatHistory(user_email=user_email, question=question, answer=answer)
        db.add(chat)
    return chat
