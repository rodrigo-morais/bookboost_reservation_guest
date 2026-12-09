# Hotel guest and reservation analytics

This project brings hotel guest and booking data together to help revenue teams understand which guests spend the most and how often they book. Monthly trends in stay length and how far in advance guests book will help hotel teams forecast demand and plan staffing.

The source data comes from six CSV files covering hotel properties, guest profiles, email addresses, phone numbers, reservations, and the links between guests and reservations.

The project is designed to build two models. The `guests` model brings contact details together in one record per guest. The `reservations` model keeps one record per booking and links it to a guest, so booking amounts and dates can be analyzed at either level.

## Start the project

Put the six source CSVs in `data/original/`. With Docker running, open a terminal in the project directory containing `compose.yaml` and run the startup command.

```sh
docker compose up
```

Compose builds the dbt image, starts Postgres, and waits for it to be ready. The dbt container checks the project configuration with `dbt parse`, then loads the six CSVs from the read-only mount at `/input` into the Postgres `bronze` schema. The load replaces the six Bronze tables' contents in one transaction.

The dbt container prints the row count for each loaded table and exits. Postgres stays running so you can query the Bronze tables.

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

```sh
docker compose run --rm dbt python scripts/reload_bronze.py /input
```
