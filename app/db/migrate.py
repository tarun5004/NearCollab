"""Apply pending migrations in filename order in one transaction."""

from pathlib import Path

from app.db.connection import connect

MIGRATIONS = Path(__file__).resolve().parents[2] / "migrations"


def main() -> None:
    with connect() as connection:
        connection.execute("SELECT pg_advisory_xact_lock(792071330)")
        connection.execute("CREATE TABLE IF NOT EXISTS schema_migrations (filename text PRIMARY KEY)")
        applied = {
            row["filename"] for row in connection.execute("SELECT filename FROM schema_migrations")
        }
        for migration in sorted(MIGRATIONS.glob("[0-9][0-9][0-9]_*.sql")):
            if migration.name not in applied:
                connection.execute(migration.read_text(), prepare=False)
                connection.execute("INSERT INTO schema_migrations VALUES (%s)", (migration.name,))
                print(f"Applied {migration.name}")


if __name__ == "__main__":
    main()
