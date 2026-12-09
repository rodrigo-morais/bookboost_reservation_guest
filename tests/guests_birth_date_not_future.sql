select guest_uuid, date_of_birth
from {{ ref('guests') }}
where date_of_birth > current_date
