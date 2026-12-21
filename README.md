# Hotel guest and reservation analytics

This project brings hotel guest and booking data together to help revenue teams understand which guests spend the most and how often they book. Monthly trends in stay length and how far in advance guests book will help hotel teams forecast demand and plan staffing.

The source data comes from six CSV files covering hotel properties, guest profiles, email addresses, phone numbers, reservations, and the links between guests and reservations.

The project is designed to build two models. The `guests` model brings contact details together in one record per guest. The `reservations` model keeps one record per booking and links it to a guest, so booking amounts and dates can be analyzed at either level.

## Start the project

Put the six source CSVs in `data/original/`. With Docker running, open a terminal in the project directory containing `compose.yaml` and run the startup command.

```sh
docker compose up
```

Compose builds the dbt image, starts Postgres, and waits for it to be ready. The dbt container checks the project configuration with `dbt parse`, then loads the six CSVs from the read-only mount at `/input` into the Postgres `bronze` schema. The load replaces the six Bronze tables' contents in one transaction. After the load succeeds, `dbt build` creates the Silver models, runs their data tests, and builds Gold for the default period.

The dbt container prints the Bronze row counts and the dbt build results before exiting. Postgres stays running so you can query the tables.

## Open the dashboard

After `docker compose up` finishes building the models, open the [local dashboard](http://127.0.0.1:8501). It shows the highest-spending guests, the average reservations per guest, and monthly charts for average stay length and booking lead time.

To change the spend period, select a start date and an end date and click **Rebuild report**. The dashboard rebuilds `gold.top_guest_spend` for that period and displays the result. The spend table stores the most recently built period. The other dashboard metrics use the full dataset.

## Check the dbt configuration

With Docker running, open a terminal in the project directory that contains `compose.yaml` and `Dockerfile`.

Build the local dbt image. The build installs dbt Core and the Postgres adapter and copies the dbt project files into the image.

```sh
docker compose build dbt
```

Check that dbt can read the project configuration and source definitions. This runs `dbt parse` in a temporary container without starting or connecting to Postgres. Compose removes the container when the check finishes.

```sh
docker compose run --rm --no-deps dbt dbt parse
```

## Load the Bronze tables

Put the six source CSVs in `data/original/`. Docker Compose mounts that directory at `/input` inside the dbt container with read-only access.

To load the data separately from the full startup, run the load from a terminal in the project directory containing `compose.yaml`. This puts the raw data into the Postgres `bronze` schema so dbt can read its sources. Each run replaces the contents of all six Bronze tables in one transaction.

The loader assigns PostgreSQL column types and upgrades older Bronze tables on reload. Audit timestamps use `timestamp without time zone` because the CSVs omit offsets. Blank values in typed columns load as SQL `NULL`. Phone numbers, codes, and external reservation IDs stay as text.

```sh
docker compose run --rm dbt python scripts/reload_bronze.py /input
```

## Build the dbt models

Once Bronze is loaded, run this from the project directory containing `compose.yaml` to build the Silver and Gold models and run their data tests. Use it after editing a model to rebuild with the existing Bronze data.

```sh
docker compose run --rm dbt dbt build
```

`silver.guests` rebuilds from the current Bronze tables on each dbt build. When several contacts are marked primary, it takes the one with the latest `created_at` and uses the contact UUID to break ties. The rebuild reflects guest and contact deletions from the current snapshot.

The 10,000 source reservation rows contain 9,990 distinct reservation IDs. Ten IDs appear twice, each with a different `updated_at`, so `silver.reservations` keeps the latest row for each ID. Every distinct reservation has exactly one primary guest in `reservation_guests`, and all those guests exist in `guests`. This lets us attribute each booking and its spend to one guest.

Postgres enforces the primary keys on `silver.guests.guest_uuid` and `silver.reservations.reservation_uuid`. The required `silver.reservations.guest_uuid` references the guest primary key. Rebuild the two tables together so dbt recreates the foreign key against the new guest table. From the project directory, with Bronze already loaded, use this command to rebuild Silver and run its tests.

```sh
docker compose run --rm dbt dbt build --full-refresh --select guests reservations
```

## Find the highest-spending guest

The default period is 1 January through 31 July 2026. After building Silver, you can rerun the report from the project directory and pass both dates as dbt variables in `YYYY-MM-DD` format.

```sh
docker compose run --rm dbt dbt build --select top_guest_spend --vars '{"start_date":"2026-01-01","end_date":"2026-07-31"}'
```

`gold.top_guest_spend` uses gross EUR amounts as a proxy for guest spend. It counts the full amount of each checked-out reservation whose arrival date falls within the period, including both endpoints. Reservations with a missing amount are excluded, and all tied leaders are returned.

The table contains the result for the most recent period built. In Postico or another PostgreSQL client, query it with `select * from gold.top_guest_spend;`.

## Find the average number of reservations per guest

`gold.average_reservations_per_guest` counts each Silver reservation once for its primary guest, including all reservation statuses. The denominator includes guests with at least one primary booking. In the supplied data, 9,990 reservations across 7,041 primary guests give an average of 1.42.

After building the models, query the result in Postico or another PostgreSQL client with `select * from gold.average_reservations_per_guest;`.

## Find average length of stay and lead time per month

`gold.monthly_reservation_metrics` reports both metrics by arrival month for checked-out reservations.

**ALOS** divides total room nights by booking count. The CSVs have no room count, so each reservation represents one room. Room nights are departure date minus arrival date, and the full stay belongs to the arrival month even when departure is in a later month.

**Lead time** averages `arrival_date - booked_on` in days. Same-day bookings count as zero days. Reservations with a missing booking date or a booking date after arrival are excluded from the lead-time average. The table shows how many bookings contributed to each metric.

After building the models, query the result in PostgreSQL with `select * from gold.monthly_reservation_metrics order by month;`.

## What I would do next

- If rebuilding `silver.guests` becomes slow, check how the source delivers changes to guests, emails, and phones. With reliable `updated_at` and `deleted_at` values, we could rebuild just the affected guests, including someone whose primary contact changed or was removed. If we keep receiving complete CSV extracts, we could retain the previous successful load and compare the two by ID. A missing row indicates a deletion only after we confirm the new extract is complete.
- As booking history grows, make `silver.reservations` incremental. Use a dbt snapshot of the latest Bronze row for each reservation, including its primary guest link, to identify new and changed bookings. Rebuild the affected rows from Bronze and explicitly delete reservations that disappear from a confirmed complete extract.
- If we need history, start with dbt snapshots for guests and reservations. Taking a snapshot after each successful load would let us see when a guest’s contact details or a reservation’s status or amount changed between loads.
