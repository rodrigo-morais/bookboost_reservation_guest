{{ config(materialized='table', schema='gold') }}

with monthly_stays as (
    select
        cast(date_trunc('month', arrival_date) as date) as month,
        sum(departure_date - arrival_date) as room_nights,
        count(*) as booking_count,
        count(*) filter (where booked_on <= arrival_date) as lead_time_booking_count,
        avg(arrival_date - booked_on) filter (where booked_on <= arrival_date) as average_lead_time_days
    from {{ ref('reservations') }}
    where status = 'checked_out'
    group by month
)

select
    month,
    room_nights,
    booking_count,
    cast(room_nights as numeric) / booking_count as alos,
    lead_time_booking_count,
    average_lead_time_days
from monthly_stays
