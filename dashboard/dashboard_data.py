import json
import os
import subprocess
from contextlib import closing
from pathlib import Path
from threading import Lock

import psycopg2
from psycopg2.extras import RealDictCursor


PROJECT_DIR = Path(__file__).resolve().parents[1]
_rebuild_lock = Lock()


def read_gold():
    with closing(psycopg2.connect(
        host="postgres",
        dbname="bookboost",
        user="bookboost",
        password=os.environ["BOOKBOOST_POSTGRES_PASSWORD"],
        connect_timeout=5,
        options="-c default_transaction_read_only=on",
    )) as connection, connection.cursor(cursor_factory=RealDictCursor) as cursor:
        cursor.execute("""
            select start_date, end_date, guest_uuid, first_name, last_name,
                   total_spend_eur, reservations_with_amount
            from gold.top_guest_spend
            order by last_name, first_name, guest_uuid
        """)
        spend = cursor.fetchall()

        cursor.execute("""
            select average_reservations_per_guest, guest_count,
                   reservation_count, guests_without_reservations
            from gold.average_reservations_per_guest
        """)
        bookings = cursor.fetchone()

        cursor.execute("""
            select month, alos, average_lead_time_days, room_nights,
                   booking_count, lead_time_booking_count
            from gold.monthly_reservation_metrics
            order by month
        """)
        return spend, bookings, cursor.fetchall()


def rebuild_spend(start_date, end_date):
    period = {"start_date": start_date.isoformat(), "end_date": end_date.isoformat()}
    with _rebuild_lock:
        subprocess.run(
            ["dbt", "build", "--select", "top_guest_spend", "--vars", json.dumps(period)],
            cwd=PROJECT_DIR,
            check=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            timeout=120,
        )
        spend, _, _ = read_gold()
        return spend
