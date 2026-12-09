select reservation_uuid, currency
from {{ ref('reservations') }}
where currency is distinct from 'EUR'
