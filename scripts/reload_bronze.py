"""Replace the six Bronze tables in the local Bookboost database."""

import argparse
import csv
import os
from contextlib import closing
from dataclasses import dataclass
from pathlib import Path

import psycopg2
from psycopg2 import sql


TABLE_SCHEMAS = {
    "properties": {
        "property_uuid": "uuid",
        "property_name": "text",
        "property_group_uuid": "uuid",
        "property_group_name": "text",
        "city": "text",
        "country_code": "text",
        "currency": "text",
        "timezone": "text",
        "opened_on": "date",
    },
    "guests": {
        "guest_uuid": "uuid",
        "first_name": "text",
        "last_name": "text",
        "date_of_birth": "date",
        "language_code": "text",
        "country_code": "text",
        "created_at": "timestamp without time zone",
        "updated_at": "timestamp without time zone",
    },
    "guest_emails": {
        "guest_email_uuid": "uuid",
        "guest_uuid": "uuid",
        "email": "text",
        "is_primary": "boolean",
        "created_at": "timestamp without time zone",
    },
    "guest_phones": {
        "guest_phone_uuid": "uuid",
        "guest_uuid": "uuid",
        "phone_number": "text",
        "raw_phone": "text",
        "is_primary": "boolean",
        "created_at": "timestamp without time zone",
    },
    "reservations": {
        "reservation_uuid": "uuid",
        "property_uuid": "uuid",
        "status": "text",
        "booked_on": "date",
        "arrival_date": "date",
        "departure_date": "date",
        "adults": "integer",
        "children": "integer",
        "currency": "text",
        "total_gross_amount": "numeric",
        "total_net_amount": "numeric",
        "room_type": "text",
        "source_reservation_id": "text",
        "created_at": "timestamp without time zone",
        "updated_at": "timestamp without time zone",
    },
    "reservation_guests": {
        "reservation_guest_uuid": "uuid",
        "reservation_uuid": "uuid",
        "guest_uuid": "uuid",
        "is_primary": "boolean",
        "role": "text",
        "created_at": "timestamp without time zone",
    },
}


@dataclass(frozen=True)
class InputFile:
    path: Path
    columns: list[str]
    rows: int


def inspect_files(directory: Path) -> list[InputFile]:
    files = []
    for table, expected_columns in TABLE_SCHEMAS.items():
        path = directory / f"{table}.csv"
        with path.open(encoding="utf-8-sig", newline="") as stream:
            reader = csv.reader(stream, strict=True)
            columns = next(reader, [])
            if sorted(columns) != sorted(expected_columns):
                raise ValueError(f"{path}: expected columns {', '.join(expected_columns)}")

            rows = 0
            for row in reader:
                if len(row) != len(columns):
                    raise ValueError(
                        f"{path}, line {reader.line_num}: "
                        f"expected {len(columns)} fields, found {len(row)}"
                    )
                rows += 1
        files.append(InputFile(path, columns, rows))
    return files


def align_column_types(cursor, table_name: str) -> None:
    """Upgrade an existing Bronze table after it has been emptied in the reload transaction."""
    column_types = TABLE_SCHEMAS[table_name]
    cursor.execute(
        """
        select column_name, data_type
        from information_schema.columns
        where table_schema = 'bronze' and table_name = %s
        """,
        (table_name,),
    )
    existing_types = dict(cursor.fetchall())
    if existing_types.keys() != column_types.keys():
        raise ValueError(f"bronze.{table_name} does not have the expected columns")

    changes = [
        sql.SQL("ALTER COLUMN {column} TYPE {type} USING CAST({column} AS {type})").format(
            column=sql.Identifier(column), type=sql.SQL(data_type)
        )
        for column, data_type in column_types.items()
        if existing_types[column] != data_type
    ]
    if changes:
        cursor.execute(
            sql.SQL("ALTER TABLE {} {}").format(
                sql.Identifier("bronze", table_name), sql.SQL(", ").join(changes)
            )
        )


def reload_bronze(files: list[InputFile]) -> None:
    tables = [sql.Identifier("bronze", item.path.stem) for item in files]
    with closing(
        psycopg2.connect(
            host="postgres",
            port=5432,
            dbname="bookboost",
            user="bookboost",
            password=os.environ.get("BOOKBOOST_POSTGRES_PASSWORD", "bookboost-local"),
            connect_timeout=5,
        )
    ) as connection:
        with connection, connection.cursor() as cursor:
            cursor.execute("CREATE SCHEMA IF NOT EXISTS bronze")
            for table, item in zip(tables, files, strict=True):
                column_defs = sql.SQL(", ").join(
                    sql.SQL("{} {}").format(sql.Identifier(column), sql.SQL(data_type))
                    for column, data_type in TABLE_SCHEMAS[item.path.stem].items()
                )
                cursor.execute(
                    sql.SQL("CREATE TABLE IF NOT EXISTS {} ({})").format(table, column_defs)
                )

            cursor.execute(sql.SQL("TRUNCATE TABLE {}").format(sql.SQL(", ").join(tables)))

            for table, item in zip(tables, files, strict=True):
                align_column_types(cursor, item.path.stem)
                # Match the file's column order and stream the original bytes to Postgres.
                typed_columns = [
                    sql.Identifier(column)
                    for column in item.columns
                    if TABLE_SCHEMAS[item.path.stem][column] != "text"
                ]
                copy_sql = sql.SQL(
                    "COPY {} ({}) FROM STDIN WITH "
                    "(FORMAT csv, HEADER true, ENCODING 'UTF8', FORCE_NULL ({}))"
                ).format(
                    table,
                    sql.SQL(", ").join(map(sql.Identifier, item.columns)),
                    sql.SQL(", ").join(typed_columns),
                )
                with item.path.open("rb") as stream:
                    cursor.copy_expert(copy_sql.as_string(cursor), stream)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path, help="directory with the six unmodified CSVs")
    parser.add_argument("--check-only", action="store_true", help="validate CSVs without Postgres")
    args = parser.parse_args()

    try:
        files = inspect_files(args.directory)
        if not args.check_only:
            reload_bronze(files)
    except (OSError, ValueError, csv.Error, psycopg2.Error) as error:
        parser.exit(1, f"Bronze load failed: {error}\n")

    action = "Validated" if args.check_only else "Loaded"
    for item in files:
        print(f"{action} bronze.{item.path.stem}: {item.rows} rows")


if __name__ == "__main__":
    main()
