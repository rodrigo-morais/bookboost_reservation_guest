{{ config(materialized='table') }}

with latest_reservations as (
    select distinct on (reservation_uuid)
        reservation_uuid,
        status,
        booked_on,
        arrival_date,
        departure_date,
        currency,
        total_gross_amount,
        total_net_amount,
        room_type
    from {{ source('bronze', 'reservations') }}
    order by reservation_uuid, updated_at desc nulls last
),

primary_guests as (
    select reservation_uuid, guest_uuid
    from {{ source('bronze', 'reservation_guests') }}
    where is_primary is true
)

select
    reservations.reservation_uuid,
    reservations.status,
    reservations.booked_on,
    reservations.arrival_date,
    reservations.departure_date,
    reservations.currency,
    reservations.total_gross_amount,
    reservations.total_net_amount,
    reservations.room_type,
    primary_guests.guest_uuid
from latest_reservations as reservations
left join primary_guests on reservations.reservation_uuid = primary_guests.reservation_uuid
