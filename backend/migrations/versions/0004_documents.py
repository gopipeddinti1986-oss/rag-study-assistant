"""Document ingestion queue and owner-scoped content deduplication."""
from alembic import op
import sqlalchemy as sa

revision = "0004"
down_revision = "0003"


def documents():
    # SQLite batch rebuilds omit reflected unnamed check constraints.
    extra = (sa.CheckConstraint("page_count > 0"),) if op.get_bind().dialect.name == "sqlite" else ()
    return op.batch_alter_table("documents", table_args=extra)


def upgrade():
    with documents() as batch:
        batch.alter_column("page_count", existing_type=sa.Integer, nullable=True)
        batch.add_column(sa.Column("checksum", sa.String(64)))
        batch.add_column(sa.Column("storage", sa.String(16), nullable=False, server_default="local"))
        batch.add_column(sa.Column("status", sa.String(16), nullable=False, server_default="ready"))
        batch.add_column(sa.Column("error", sa.String(240)))
        batch.add_column(sa.Column("attempts", sa.Integer, nullable=False, server_default="0"))
        batch.create_check_constraint("ck_document_status",
            "status IN ('queued','processing','ready','failed','deleting','delete_failed')")
        batch.create_index("ix_documents_status", ["status"])
        batch.create_index("ix_documents_owner_checksum", ["user_id", "checksum"], unique=True)


def downgrade():
    if op.get_bind().scalar(sa.text("SELECT count(*) FROM documents WHERE page_count IS NULL")):
        raise RuntimeError("Finish or remove pending documents before downgrade")
    with documents() as batch:
        batch.drop_index("ix_documents_owner_checksum")
        batch.drop_index("ix_documents_status")
        batch.drop_constraint("ck_document_status", type_="check")
        for column in ("attempts", "error", "status", "storage", "checksum"):
            batch.drop_column(column)
        batch.alter_column("page_count", existing_type=sa.Integer, nullable=False)
