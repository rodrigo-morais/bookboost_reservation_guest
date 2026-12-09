FROM python:3.12-slim

ENV DBT_PROFILES_DIR=/workspace \
    DBT_SEND_ANONYMOUS_USAGE_STATS=false \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PYTHONUNBUFFERED=1

COPY requirements.txt /tmp/bookboost-requirements.txt
RUN python -m pip install --no-cache-dir -r /tmp/bookboost-requirements.txt

WORKDIR /workspace
COPY dbt_project.yml profiles.yml ./
COPY macros/ macros/
COPY models/ models/
COPY tests/ tests/
COPY scripts/reload_bronze.py scripts/reload_bronze.py

CMD ["dbt", "--help"]
