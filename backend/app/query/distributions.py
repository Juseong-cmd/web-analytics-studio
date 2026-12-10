"""Bounded SQL summaries of the filtered source rows."""


FINITE_DOUBLE = "1.7976931348623157e308"


def histogram_input(source, query, *, row_key=None):
    measure = source.column(query.measure)
    origin = f", {row_key} AS source_id" if row_key else ""
    provenance = ", source_id" if row_key else ""
    return f"""
        {source.with_clause()} numeric_values AS (
            SELECT CAST({measure} AS DOUBLE) AS n_value{origin} FROM {source.table}{source.where()}
        ), finite_values AS (
            SELECT n_value{provenance} FROM numeric_values WHERE ABS(n_value) <= {FINITE_DOUBLE}
        ), bounds AS (
            SELECT MIN(n_value) AS low_edge, MAX(n_value) AS high_edge FROM finite_values
        ), assigned AS (
            SELECT CASE WHEN high_edge = low_edge THEN 0
                ELSE LEAST({query.bins - 1}, CAST(FLOOR(
                    (CASE WHEN high_edge - low_edge <= {FINITE_DOUBLE}
                      THEN (n_value - low_edge) / NULLIF(high_edge - low_edge, 0)
                      ELSE (n_value / 2.0 - low_edge / 2.0) /
                           NULLIF(high_edge / 2.0 - low_edge / 2.0, 0) END) * {query.bins}) AS INT))
                END AS bin_index{provenance}
            FROM finite_values CROSS JOIN bounds
        )
    """


def histogram(source, query):
    digits = " UNION ALL ".join(f"SELECT {digit} AS digit" for digit in range(10))
    return f"""
        {histogram_input(source, query)}, counts AS (
            SELECT bin_index, COUNT(*) AS bin_count FROM assigned GROUP BY bin_index
        ), digits AS ({digits}), bins AS (
            SELECT units.digit + 10 * tens.digit AS bin_index, low_edge, high_edge
            FROM digits units CROSS JOIN digits tens CROSS JOIN bounds
            WHERE low_edge IS NOT NULL AND units.digit + 10 * tens.digit <
                CASE WHEN low_edge = high_edge THEN 1 ELSE {query.bins} END
        )
        SELECT low_edge * (1.0 - bins.bin_index / {float(query.bins)}) +
                   high_edge * (bins.bin_index / {float(query.bins)}) AS group_key,
               COALESCE(bin_count, 0) AS measure_value, COALESCE(bin_count, 0) AS row_count,
               low_edge * (1.0 - (bins.bin_index + 1) / {float(query.bins)}) +
                   high_edge * ((bins.bin_index + 1) / {float(query.bins)}) AS upper_edge, bins.bin_index
        FROM bins LEFT JOIN counts ON bins.bin_index = counts.bin_index
        ORDER BY bins.bin_index LIMIT {query.limit + 1}
    """


def boxplot(source, query):
    measure = source.column(query.measure)
    key = source.column(query.group_by) if query.group_by else "CAST(0 AS INT)"
    group = "group_key" if query.group_by else "NULL"
    quantiles = []
    for index, fraction in enumerate((0.25, 0.5, 0.75), 1):
        position = f"{fraction} * (n_total - 1)"
        partition = "OVER (PARTITION BY group_key)"
        low = f"MAX(CASE WHEN n_rank = FLOOR({position}) THEN n_value END) {partition}"
        high = f"MAX(CASE WHEN n_rank = CEIL({position}) THEN n_value END) {partition}"
        quantiles.append(f"({low} * (1 - ({position} - FLOOR({position}))) + "
                         f"{high} * ({position} - FLOOR({position}))) AS q{index}")
    return f"""
        {source.with_clause()} numeric_values AS (
            SELECT {key} AS group_key, CAST({measure} AS DOUBLE) AS n_value
            FROM {source.table}{source.where()}
        ), finite_values AS (
            SELECT group_key, n_value FROM numeric_values WHERE ABS(n_value) <= {FINITE_DOUBLE}
        ), ranked AS (
            SELECT group_key, n_value,
                ROW_NUMBER() OVER (PARTITION BY group_key ORDER BY n_value) - 1 AS n_rank,
                COUNT(*) OVER (PARTITION BY group_key) AS n_total
            FROM finite_values
        ), quartiles AS (
            SELECT group_key, n_value, n_total, {', '.join(quantiles)} FROM ranked
        ), bounded AS (
            SELECT group_key, n_value, n_total, q1, q2, q3,
                (n_value / 4.0 >= q1 / 4.0 - 1.5 * (q3 / 4.0 - q1 / 4.0) AND
                 n_value / 4.0 <= q3 / 4.0 + 1.5 * (q3 / 4.0 - q1 / 4.0)) AS in_range
            FROM quartiles
        )
        SELECT {group} AS box_group, q2 AS measure_value, n_total AS row_count,
               MIN(CASE WHEN in_range THEN n_value END), q1, q2, q3,
               MAX(CASE WHEN in_range THEN n_value END),
               SUM(CASE WHEN in_range THEN 0 ELSE 1 END)
        FROM bounded GROUP BY group_key, n_total, q1, q2, q3
        ORDER BY box_group NULLS LAST LIMIT {query.limit + 1}
    """
