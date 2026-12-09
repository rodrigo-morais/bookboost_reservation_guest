{{ config(materialized='table', schema='gold') }}

with monthly_stays as (
    select
        cast(date_trunc('month', arrival_date) as date) as month,
        sum(departure_date - arrival_date) as room_nights,
        count(*) as booking_count
    from {{ ref('reservations') }}
    where status = 'checked_out'
    group by month
)

select
    month,
    room_nights,
    booking_count,
    cast(room_nights as numeric) / booking_count as alos
from monthly_stays
