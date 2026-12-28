"""Record the embedding namespace of each indexed document."""
from alembic import op
import sqlalchemy as sa

revision = "0005"
down_revision = "0004"


def upgrade():
    op.add_column("documents", sa.Column("embedding_model", sa.String(512)))


def downgrade():
    op.drop_column("documents", "embedding_model")
