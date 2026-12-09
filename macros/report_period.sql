{% macro report_period() %}
    {% set start_date = var('start_date', none) %}
    {% set end_date = var('end_date', none) %}
    {% set start_date = '' if start_date is none else start_date | string | trim %}
    {% set end_date = '' if end_date is none else end_date | string | trim %}

    {% if not start_date and not end_date %}
        {% set start_date = var('report_default_start_date') | string %}
        {% set end_date = var('report_default_end_date') | string %}
    {% elif not start_date or not end_date %}
        {{ exceptions.raise_compiler_error('Pass both start_date and end_date.') }}
    {% endif %}

    {% set iso_date = '[0-9]{4}-[0-9]{2}-[0-9]{2}' %}
    {% if not modules.re.fullmatch(iso_date, start_date) or not modules.re.fullmatch(iso_date, end_date) %}
        {{ exceptions.raise_compiler_error('start_date and end_date must use YYYY-MM-DD.') }}
    {% endif %}

    {% set first_day = modules.datetime.date.fromisoformat(start_date) %}
    {% set last_day = modules.datetime.date.fromisoformat(end_date) %}
    {% if first_day > last_day %}
        {{ exceptions.raise_compiler_error('start_date must be on or before end_date.') }}
    {% endif %}

    {{ return({'start_date': start_date, 'end_date': end_date}) }}
{% endmacro %}
