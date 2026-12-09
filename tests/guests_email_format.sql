select guest_uuid, email
from {{ ref('guests') }}
where email is not null
    and email !~ '^[^@[:space:]]+@[^@[:space:]]+[.][^@[:space:]]+$'
