select reservation_uuid, arrival_date, departure_date
from {{ ref('reservations') }}
where arrival_date is null
    or departure_date is null
    or departure_date <= arrival_date
