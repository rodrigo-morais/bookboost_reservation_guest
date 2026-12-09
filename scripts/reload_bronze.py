"""Replace the six Bronze tables in the local Bookboost database."""

import argparse
import csv
import os
from contextlib import closing
from dataclasses import dataclass
from pathlib import Path

import psycopg2
from psycopg2 import sql


TABLE_COLUMNS = {
    "properties": (
        "property_uuid property_name property_group_uuid property_group_name city "
        "country_code currency timezone opened_on"
    ).split(),
    "guests": (
        "guest_uuid first_name last_name date_of_birth language_code country_code "
        "created_at updated_at"
    ).split(),
    "guest_emails": "guest_email_uuid guest_uuid email is_primary created_at".split(),
    "guest_phones": (
        "guest_phone_uuid guest_uuid phone_number raw_phone is_primary created_at"
    ).split(),
    "reservations": (
        "reservation_uuid property_uuid status booked_on arrival_date departure_date "
        "adults children currency total_gross_amount total_net_amount room_type "
        "source_reservation_id created_at updated_at"
    ).split(),
    "reservation_guests": (
        "reservation_guest_uuid reservation_uuid guest_uuid is_primary role created_at"
    ).split(),
}


@dataclass(frozen=True)
class InputFile:
    path: Path
    columns: list[str]
    rows: int


def inspect_files(directory: Path) -> list[InputFile]:
    files = []
    for table, expected_columns in TABLE_COLUMNS.items():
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
                    sql.SQL("{} text").format(sql.Identifier(column))
                    for column in TABLE_COLUMNS[item.path.stem]
                )
                cursor.execute(
                    sql.SQL("CREATE TABLE IF NOT EXISTS {} ({})").format(table, column_defs)
                )

            cursor.execute(sql.SQL("TRUNCATE TABLE {}").format(sql.SQL(", ").join(tables)))

            for table, item in zip(tables, files, strict=True):
                # Match the file's column order and stream the original bytes to Postgres.
                copy_sql = sql.SQL(
                    "COPY {} ({}) FROM STDIN WITH (FORMAT csv, HEADER true, ENCODING 'UTF8')"
                ).format(table, sql.SQL(", ").join(map(sql.Identifier, item.columns)))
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
