{{ config(materialized='table', schema='gold') }}

with reservations_per_guest as (
    select
        guests.guest_uuid,
        count(reservations.reservation_uuid) as reservation_count
    from {{ ref('guests') }} as guests
    left join {{ ref('reservations') }} as reservations
        on guests.guest_uuid = reservations.guest_uuid
    group by guests.guest_uuid
)

select
    avg(reservation_count) filter (where reservation_count > 0) as average_reservations_per_guest,
    count(*) as guest_count,
    coalesce(sum(reservation_count), 0) as reservation_count,
    count(*) filter (where reservation_count = 0) as guests_without_reservations,
    count(*) filter (where reservation_count > 0) as primary_guest_count
from reservations_per_guest
