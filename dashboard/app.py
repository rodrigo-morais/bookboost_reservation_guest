import logging
from datetime import date
from subprocess import CalledProcessError, TimeoutExpired

import pandas as pd
import psycopg2
import streamlit as st
import yaml

from dashboard_data import PROJECT_DIR, read_gold, rebuild_spend


def show_spend(spend):
    st.subheader("Highest-spending guests")
    if "initial_report_dates" not in st.session_state:
        if spend:
            initial_dates = spend[0]["start_date"], spend[0]["end_date"]
        else:
            config = yaml.safe_load((PROJECT_DIR / "dbt_project.yml").read_text())["vars"]
            initial_dates = (
                date.fromisoformat(config["report_default_start_date"]),
                date.fromisoformat(config["report_default_end_date"]),
            )
        st.session_state.initial_report_dates = initial_dates

    initial_start, initial_end = st.session_state.initial_report_dates
    with st.form("guest_spend_period", enter_to_submit=False):
        start, end = st.columns(2)
        start_date = start.date_input("Start date", value=initial_start)
        end_date = end.date_input("End date", value=initial_end)
        rebuild = st.form_submit_button("Rebuild report", type="primary")

    if rebuild:
        if start_date > end_date:
            st.error("Start date must be on or before end date.")
        else:
            try:
                with st.spinner("Rebuilding the spend report…"):
                    spend = rebuild_spend(start_date, end_date)
                if not spend:
                    st.info(f"No qualifying reservations from {start_date:%d %b %Y} to {end_date:%d %b %Y}.")
                    return
            except (CalledProcessError, TimeoutExpired, psycopg2.Error) as error:
                logging.exception("Guest spend refresh failed")
                st.error("Could not refresh the spend report. Check the dashboard logs for details.")
                if isinstance(error, CalledProcessError) and error.stdout:
                    with st.expander("dbt output"):
                        st.code(error.stdout, language=None)
                return

    if not spend:
        st.info("No qualifying reservations for the current spend report.")
        return

    first = spend[0]
    st.caption(f"Report period {first['start_date']:%d %b %Y} to {first['end_date']:%d %b %Y}")
    st.metric("Highest total spend", f"€{first['total_spend_eur']:,.2f}")
    st.dataframe(
        [{
            "Guest": f"{row['first_name'] or ''} {row['last_name'] or ''}".strip(),
            "Guest ID": str(row["guest_uuid"]),
            "Reservations counted": row["reservations_with_amount"],
        } for row in spend],
        hide_index=True,
    )


def show_bookings(bookings):
    st.subheader("Reservations per guest")
    average = bookings["average_reservations_per_guest"] if bookings else None
    st.metric("Dataset average", f"{average:,.2f}" if average is not None else "—")
    if bookings:
        st.caption(
            f"{bookings['reservation_count']:,} reservations across {bookings['guest_count']:,} guests, "
            f"including {bookings['guests_without_reservations']:,} with no reservations."
        )


def show_monthly(monthly):
    st.subheader("Monthly reservation metrics")
    if not monthly:
        st.info("No monthly reservation metrics are available.")
        return

    data = pd.DataFrame(monthly).rename(columns={
        "month": "Arrival month",
        "alos": "Nights",
        "average_lead_time_days": "Days",
        "room_nights": "Room nights",
        "booking_count": "Bookings",
        "lead_time_booking_count": "Bookings with lead time",
    })
    data["Arrival month"] = pd.to_datetime(data["Arrival month"])
    data[["Nights", "Days"]] = data[["Nights", "Days"]].astype(float)
    stay, lead = st.columns(2)
    stay.write("**Average length of stay**")
    stay.line_chart(data, x="Arrival month", y="Nights")
    lead.write("**Average booking lead time**")
    lead.line_chart(data, x="Arrival month", y="Days")
    with st.expander("Monthly results"):
        st.dataframe(data, hide_index=True, column_config={
            "Arrival month": st.column_config.DateColumn(format="MMM YYYY"),
            "Nights": st.column_config.NumberColumn("Average stay (nights)", format="%.2f"),
            "Days": st.column_config.NumberColumn("Average lead time (days)", format="%.2f"),
        })


st.set_page_config(page_title="Hotel guest and reservation analytics", layout="wide")
st.title("Hotel guest and reservation analytics")

try:
    spend, bookings, monthly = read_gold()
except psycopg2.Error:
    logging.exception("Could not read the Gold reports")
    st.error("Could not load the Gold reports from Postgres. Check the dashboard logs for details.")
    st.stop()

spend_column, bookings_column = st.columns(2)
with spend_column:
    show_spend(spend)
with bookings_column:
    show_bookings(bookings)
show_monthly(monthly)
