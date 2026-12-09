{% set period = report_period() %}
{{ config(materialized='table', schema='gold') }}

with guest_spend as (
    select
        reservations.guest_uuid,
        sum(reservations.total_gross_amount) as total_spend_eur,
        count(*) as reservations_with_amount
    from {{ ref('reservations') }} as reservations
    where reservations.status = 'checked_out'
        and reservations.currency = 'EUR'
        and reservations.arrival_date between date '{{ period.start_date }}' and date '{{ period.end_date }}'
        and reservations.total_gross_amount is not null
    group by reservations.guest_uuid
)

select
    date '{{ period.start_date }}' as start_date,
    date '{{ period.end_date }}' as end_date,
    guests.guest_uuid,
    guests.first_name,
    guests.last_name,
    guest_spend.total_spend_eur,
    guest_spend.reservations_with_amount
from guest_spend
join {{ ref('guests') }} as guests on guest_spend.guest_uuid = guests.guest_uuid
where guest_spend.total_spend_eur = (select max(total_spend_eur) from guest_spend)
