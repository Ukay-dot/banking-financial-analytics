"""Create the BankFinance database, deploy the scripts in sql/ and load the CSV files.

    python -m bankfin.deploy --recreate
"""

from __future__ import annotations

import argparse

from bankfin.db import DATABASE, SERVER_DATA_ROOT, SQL_DIR, connect, split_batches


def drop_database() -> None:
    with connect("master") as conn, conn.cursor() as cursor:
        cursor.execute(f"""
            IF DB_ID(N'{DATABASE}') IS NOT NULL
            BEGIN
                ALTER DATABASE {DATABASE} SET SINGLE_USER WITH ROLLBACK IMMEDIATE;
                DROP DATABASE {DATABASE};
            END""")


def deploy(recreate: bool = False, data_path: str = SERVER_DATA_ROOT) -> None:
    """Deploy every script, then load the CSV files from data_path (as SQL Server sees it)."""
    scripts = sorted(SQL_DIR.glob("*.sql"))
    create_db, objects = scripts[0], scripts[1:]

    with connect("master") as conn, conn.cursor() as cursor:
        cursor.execute("SELECT DB_ID(%s)", (DATABASE,))
        exists = cursor.fetchone()[0] is not None
    if exists and not recreate:
        raise SystemExit(f"{DATABASE} already exists. Use --recreate to drop and rebuild it.")
    if exists:
        drop_database()

    with connect("master") as conn, conn.cursor() as cursor:
        for batch in split_batches(create_db.read_text()):
            cursor.execute(batch)

    with connect() as conn, conn.cursor() as cursor:
        for script in objects:
            for batch in split_batches(script.read_text()):
                try:
                    cursor.execute(batch)
                except Exception as error:
                    raise SystemExit(f"{script.name} failed: {error}") from error
        cursor.execute("EXEC dw.usp_load_from_csv %s", (data_path,))


def main() -> None:
    parser = argparse.ArgumentParser(description="Deploy the BankFinance database and load the data.")
    parser.add_argument("--recreate", action="store_true", help="drop the database first if it exists")
    deploy(parser.parse_args().recreate)
    print("deployed and loaded")


if __name__ == "__main__":
    main()
