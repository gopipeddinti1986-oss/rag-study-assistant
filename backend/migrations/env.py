from alembic import context
from app.database.database import engine
from app.database.models import Base


def include_object(obj, name, kind, reflected, compare_to):
    # Ignore tables from other applications on a shared PostgreSQL database.
    return not (kind == "table" and reflected and compare_to is None)


with engine.connect() as connection:
    sqlite = engine.dialect.name == "sqlite"
    if sqlite:
        # Batch rebuilds temporarily remove the referenced users table.
        connection.exec_driver_sql("PRAGMA foreign_keys=OFF")
        connection.exec_driver_sql("BEGIN IMMEDIATE")
    else:
        connection.exec_driver_sql("SET LOCAL TIME ZONE 'UTC'")
    context.configure(connection=connection, target_metadata=Base.metadata,
                      include_object=include_object, render_as_batch=engine.dialect.name == "sqlite")
    with context.begin_transaction():
        context.run_migrations()
    if sqlite and connection.exec_driver_sql("PRAGMA foreign_key_check").first():
        raise RuntimeError("Foreign key violation during migration")
    connection.commit()
    if sqlite:
        connection.exec_driver_sql("PRAGMA foreign_keys=ON")
