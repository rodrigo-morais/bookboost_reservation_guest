{{ config(materialized='table') }}

with primary_emails as (
    select distinct on (emails.guest_uuid) emails.guest_uuid, emails.email
    from {{ source('bronze', 'guest_emails') }} as emails
    where emails.is_primary is true
    order by emails.guest_uuid, emails.created_at desc nulls last, emails.guest_email_uuid desc
),

primary_phones as (
    select distinct on (phones.guest_uuid) phones.guest_uuid, phones.phone_number
    from {{ source('bronze', 'guest_phones') }} as phones
    where phones.is_primary is true
    order by phones.guest_uuid, phones.created_at desc nulls last, phones.guest_phone_uuid desc
)

select
    guests.guest_uuid,
    guests.first_name,
    guests.last_name,
    guests.date_of_birth,
    guests.language_code,
    guests.country_code,
    primary_emails.email,
    primary_phones.phone_number
from {{ source('bronze', 'guests') }} as guests
left join primary_emails on guests.guest_uuid = primary_emails.guest_uuid
left join primary_phones on guests.guest_uuid = primary_phones.guest_uuid
