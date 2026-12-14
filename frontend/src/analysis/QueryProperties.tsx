import { useEffect, useState } from "react";
import { ExpressionEditor } from "./ExpressionEditor";
import { calculatedColumns, twoDimensions, defaultDisplay, displayCell, getResults, type Aggregation, type Calculation, type Cell, type ChartKind, type Column, type Filter, type FormatRule, type Visualization } from "./api";

const AGGREGATIONS: { value: Aggregation; label: string }[] = [
  { value: "count_rows", label: "Count rows" }, { value: "sum", label: "Sum" },
  { value: "avg", label: "Average" }, { value: "count", label: "Count values" },
  { value: "distinct_count", label: "Distinct count" }, { value: "min", label: "Minimum" },
  { value: "max", label: "Maximum" },
];

const CHARTS: { value: ChartKind; label: string }[] = [
  { value: "bar", label: "Bar" }, { value: "stacked", label: "Stacked bar" },
  { value: "line", label: "Line" }, { value: "scatter", label: "Scatter" },
  { value: "pie", label: "Pie" }, { value: "donut", label: "Donut" }, { value: "kpi", label: "KPI" },
  { value: "histogram", label: "Histogram" }, { value: "boxplot", label: "Box plot" },
  { value: "heatmap", label: "Heatmap" }, { value: "treemap", label: "Treemap" }, { value: "trellis", label: "Trellis" },
  { value: "combo", label: "Combination chart" },
  { value: "table", label: "Aggregate table" }, { value: "rows", label: "Data table" }, { value: "pivot", label: "Cross table" },
];

function FilterEditor({ columns, value, token, datasetId, calculations, documentId, onChange, onDelete }: {
  columns: Column[]; value?: Filter; token: string; datasetId: string; calculations?: Calculation[]; documentId?: string;
  onChange: (filter: Filter | null) => void; onDelete: () => void;
}) {
  const [field, setField] = useState(value?.column ?? "");
  const [operator, setOperator] = useState<Filter["operator"]>(value?.operator ?? "eq");
  const [argument, setArgument] = useState(value?.value === null || value?.value === undefined ? "" : String(value.value));
  const [choices, setChoices] = useState<Exclude<Cell, null>[]>([]);
  const [picked, setPicked] = useState(value?.values ?? []);
  const [filterError, setFilterError] = useState("");
  const column = columns.find((item) => item.id === field);

  const calculationKey = JSON.stringify(calculations);
  useEffect(() => {
    if (operator !== "in" || !field) return;
    const controller = new AbortController();
    getResults(token, controller.signal, {
      dataset_id: datasetId, group_by: field, aggregation: "count_rows", measure: null, filters: [], limit: 50, calculations,
    }, documentId).then((result) => {
      if (!controller.signal.aborted) {
        setChoices(result.rows.flatMap((row) => row.group === null ? [] : [row.group]));
        if (result.truncated) setFilterError("Only the first 50 categories are shown. Use a search filter for other values.");
      }
    }).catch(() => {
      if (!controller.signal.aborted) setFilterError("Category choices are unavailable. Use a typed filter.");
    });
    return () => controller.abort();
  }, [datasetId, field, operator, token, calculationKey, documentId]);

  function update(name: string, op: Filter["operator"], text: string) {
    setField(name);
    setOperator(op);
    setArgument(text);
    setFilterError("");
    const selected = columns.find((item) => item.id === name);
    if (!selected || !text.trim() && op !== "is_null" || op === "in") {
      if (op === "in") {
        setChoices([]);
        setPicked([]);
      }
      return onChange(null);
    }
    if (op === "is_null") return onChange({ column: name, operator: op, value: null });
    const parsed = selected.kind === "integer" || selected.kind === "number"
      ? Number(text) : selected.kind === "boolean" ? text === "true" : text;
    if ((selected.kind === "integer" && !Number.isSafeInteger(parsed))
        || (selected.kind === "number" && !Number.isFinite(parsed))
        || (selected.kind === "boolean" && !["true", "false"].includes(text))
        || (selected.kind === "date" && !/^\d{4}-\d{2}-\d{2}$/.test(text))) {
      setFilterError("The entered value was not applied. Check the column type.");
      return;
    }
    onChange({ column: name, operator: op, value: parsed });
  }

  const available = [...new Set([...choices, ...picked])];
  return <fieldset>
    <label>Filter column
      <select value={field} onChange={(event) => update(event.target.value, "eq", "")}>
        <option value="">All values</option>
        {columns.map((item) => <option key={item.id}>{item.id}</option>)}
      </select>
    </label>
    {column && <>
      <label>Filter operator
        <select value={operator} onChange={(event) => update(field, event.target.value as Filter["operator"], argument)}>
          <option value="eq">Equals</option>
          <option value="in">Choose values</option>
          {column.kind === "text" && <option value="contains">Contains</option>}
          {["number", "integer", "date"].includes(column.kind) && <>
            <option value="gte">At least</option>
            <option value="lte">At most</option>
          </>}
          <option value="is_null">Is null</option>
        </select>
      </label>
      {operator === "in" ? <label>Filter values
        <select multiple value={picked.map((item) => JSON.stringify(item))} onChange={(event) => {
          const next = Array.from(event.target.selectedOptions, (item) => JSON.parse(item.value) as Exclude<Cell, null>);
          setPicked(next);
          onChange(next.length ? { column: field, operator: "in", value: null, values: next } : null);
        }}>
          {available.map((item) => <option key={JSON.stringify(item)} value={JSON.stringify(item)}>{displayCell(item)}</option>)}
        </select>
      </label> : operator !== "is_null" && <label>{operator === "eq" ? "Filter equals" : "Filter value"}
        <input value={argument} maxLength={512} onChange={(event) => update(field, operator, event.target.value)} />
      </label>}
      {filterError && <p role="alert">{filterError}</p>}
      <button type="button" onClick={onDelete}>Remove filter</button>
    </>}
  </fieldset>;
}

const slot = (value: Filter | null) => ({ id: crypto.randomUUID(), value });

export function FilterProperties({ columns, chart, token, documentId, change }: {
  columns: Column[]; chart: Visualization; token: string; documentId?: string; change: (chart: Visualization) => void;
}) {
  const query = chart.query;
  const [filterSlots, setFilterSlots] = useState(() => (query.filters.length ? query.filters : [null]).map(slot));

  function filtered(slots: typeof filterSlots) {
    setFilterSlots(slots.length ? slots : [slot(null)]);
    const filters = slots.flatMap(({ value }) => value ? [value] : []);
    if (JSON.stringify(filters) !== JSON.stringify(query.filters)) change({ ...chart, query: { ...query, filters } });
  }

  return <div className="filter-panel">
    <h2>Filters</h2>
    {filterSlots.map(({ value, id }) => <FilterEditor key={id} columns={columns} value={value ?? undefined}
        token={token} datasetId={query.dataset_id} calculations={query.calculations} documentId={documentId}
        onChange={(next) => filtered(filterSlots.map((item) => item.id === id ? { ...item, value: next } : item))}
        onDelete={() => filtered(filterSlots.filter((item) => item.id !== id))} />)}
    <button type="button" disabled={filterSlots.length >= 16} onClick={() => setFilterSlots([...filterSlots, slot(null)])}>Add filter</button>
    <button type="button" disabled={!query.filters.length} onClick={() => filtered([])}>Reset filters</button>
  </div>;
}

export function QueryProperties({ columns: source, chart, charts, token, change, run }: {
  columns: Column[]; token: string; chart: Visualization; charts: Visualization[]; change: (chart: Visualization) => void; run: () => void;
}) {
  const query = chart.query;
  const columns = calculatedColumns(source, query);
  const [columnSearch, setColumnSearch] = useState("");
  const matching = (column: Column) => column.id.toLowerCase().includes(columnSearch.trim().toLowerCase()) ||
    [query.group_by, query.split_by, query.shape_by, query.size_by, query.measure, query.comparison_measure].includes(column.id);
  const numericColumns = columns.filter((column) => ["number", "integer"].includes(column.kind));

  function changeAggregation(aggregation: Aggregation) {
    const numeric = aggregation === "sum" || aggregation === "avg";
    const candidates = columns.filter((column) => !numeric || ["integer", "number"].includes(column.kind));
    const measure = candidates.find((column) => column.id === query.measure) ?? candidates[0];
    if (aggregation === "count_rows" || measure) {
      change({ ...chart, query: { ...query, aggregation, measure: aggregation === "count_rows" ? null : measure.id } });
    }
  }

  function changeKind(kind: ChartKind) {
    const distribution = kind === "histogram" || kind === "boxplot" ? kind : null;
    const group = kind === "histogram" ? null : query.group_by ??
      (twoDimensions(kind) || ["combo", "treemap"].includes(kind) ? columns[0]?.id ?? null : null);
    const split = twoDimensions(kind) ? columns.find((column) => column.id !== group)?.id ?? null : null;
    const fallback = numericColumns[0]?.id;
    const measure = distribution ? numericColumns.find((column) => column.id === query.measure)?.id ?? fallback : query.measure;
    change({ ...chart, kind, drill: null, query: { ...query, group_by: group, split_by: split, shape_by: null, size_by: null,
      pivot_totals: kind === "pivot" ? query.pivot_totals ?? false : false,
      distribution, measure: measure ?? null, aggregation: distribution ? "sum" : query.aggregation,
      expression: distribution || kind === "rows" ? null : query.expression,
      comparison_measure: kind === "combo" ? numericColumns.find((column) => column.id !== measure)?.id ?? fallback ?? null : null } });
  }

  const multipleGroups = twoDimensions(chart.kind);
  const groupRequired = multipleGroups || chart.kind === "combo";
  const colorAvailable = ["bar", "line", "scatter"].includes(chart.kind);
  const display = chart.display ?? defaultDisplay;

  const rules = chart.format_rules ?? [];
  function changeRule(index: number, rule: FormatRule) {
    change({ ...chart, format_rules: rules.map((value, position) => position === index ? rule : value) });
  }

  function axisBound(bound: "minimum" | "maximum", raw: string) {
    const value = raw === "" ? null : Number(raw);
    if (value !== null && (!Number.isFinite(value) || display.scale === "log" && value <= 0 ||
        bound === "minimum" && display.maximum !== null && value >= display.maximum ||
        bound === "maximum" && display.minimum !== null && value <= display.minimum)) return;
    change({ ...chart, display: { ...display, [bound]: value } });
  }
  return <aside aria-label="Query properties">
    <h2>Query properties</h2>
    <form onSubmit={(event) => { event.preventDefault(); run(); }}>
      <label>Visualization type
        <select value={chart.kind} onChange={(event) => changeKind(event.target.value as ChartKind)}>
          {CHARTS.map(({ value, label }) => <option key={value} value={value}
            disabled={columns.length < 2 && twoDimensions(value) || !numericColumns.length && ["histogram", "boxplot", "combo"].includes(value)}>{label}</option>)}
        </select>
      </label>
      <label>Find columns<input value={columnSearch} onChange={(event) => setColumnSearch(event.target.value)} /></label>
      {chart.kind !== "histogram" && <label>Group by
        <select value={query.group_by ?? ""} onChange={(event) => {
          const group = event.target.value || null;
          const split = !group ? null : group === query.split_by
            ? multipleGroups ? columns.find((column) => column.id !== group)?.id : null
            : query.split_by;
          change({ ...chart, drill: null, query: { ...query, group_by: group, split_by: split,
            shape_by: !group || group === query.shape_by ? null : query.shape_by } });
        }}>
          {!groupRequired && <option value="">Entire dataset</option>}
          {columns.filter(matching).map((column) => <option value={column.id} key={column.id}>{column.id} · {column.kind}</option>)}
        </select>
      </label>}
      {multipleGroups && <label>Split by
        <select value={query.split_by ?? ""} onChange={(event) =>
          change({ ...chart, drill: [chart.drill?.next_column, ...(chart.drill?.additional_levels ?? [])].includes(event.target.value) ? null : chart.drill,
            query: { ...query, split_by: event.target.value } })}>
          {columns.filter(matching).filter((column) => column.id !== query.group_by && column.id !== query.shape_by).map((column) =>
            <option key={column.id}>{column.id}</option>)}
        </select>
      </label>}
      {colorAvailable && query.group_by && <label>Color by
        <select value={query.split_by ?? ""} onChange={(event) =>
          change({ ...chart, drill: [chart.drill?.next_column, ...(chart.drill?.additional_levels ?? [])].includes(event.target.value) ? null : chart.drill,
            query: { ...query, split_by: event.target.value || null } })}>
          <option value="">Single series</option>
          {columns.filter(matching).filter((column) => column.id !== query.group_by && column.id !== query.shape_by).map((column) =>
            <option key={column.id}>{column.id}</option>)}
        </select>
      </label>}
      {query.group_by && chart.kind !== "rows" && !query.distribution && <label>Drill-down column
        <select value={chart.drill?.next_column ?? ""} onChange={(event) => {
          const next = event.target.value;
          change({ ...chart, drill: next ? { next_column: next, active: false, group: null } : null });
        }}>
          <option value="">No hierarchy</option>
          {columns.filter((column) => ![query.group_by, query.split_by, query.shape_by].includes(column.id)).map((column) =>
            <option key={column.id}>{column.id}</option>)}
        </select>
      </label>}
      {chart.drill && <label>Next hierarchy level<select value="" disabled={(chart.drill.additional_levels?.length ?? 0) >= 3}
        onChange={(event) => {
          const drill = chart.drill!;
          if (event.target.value) change({ ...chart, drill: { ...drill, additional_levels: [...(drill.additional_levels ?? []), event.target.value] } });
        }}>
        <option value="">Add a deeper level</option>
        {columns.filter((item) => ![query.group_by, query.split_by, query.shape_by, chart.drill?.next_column,
          ...(chart.drill?.additional_levels ?? [])].includes(item.id)).map((item) => <option key={item.id}>{item.id}</option>)}
      </select></label>}
      {!!chart.drill?.additional_levels?.length && <p>Hierarchy: {[query.group_by, chart.drill.next_column,
        ...chart.drill.additional_levels].join(" / ")}</p>}
      {chart.drill?.active && <button type="button" onClick={() => {
        const drill = chart.drill!;
        change({ ...chart, drill: drill.subsequent_groups?.length ? { ...drill, subsequent_groups: drill.subsequent_groups.slice(0, -1) }
          : { ...drill, active: false, group: null } });
      }}>Drill up</button>}
      {chart.kind === "scatter" && <>
        <label>Size by<select value={query.size_by ?? ""} onChange={(event) =>
          change({ ...chart, query: { ...query, size_by: event.target.value || null } })}>
          <option value="">Uniform size</option>
          {columns.filter((column) => ["integer", "number"].includes(column.kind))
            .map((column) => <option key={column.id}>{column.id}</option>)}
        </select></label>
        {query.group_by && <label>Shape by<select value={query.shape_by ?? ""} onChange={(event) =>
          change({ ...chart, drill: [chart.drill?.next_column, ...(chart.drill?.additional_levels ?? [])].includes(event.target.value) ? null : chart.drill,
            query: { ...query, shape_by: event.target.value || null } })}>
          <option value="">Uniform shape</option>
          {columns.filter((column) => ![query.group_by, query.split_by].includes(column.id))
            .map((column) => <option key={column.id}>{column.id}</option>)}
        </select></label>}
      </>}
      {!query.distribution && <label>Sorting
        <select value={query.sort ?? "group_asc"} onChange={(event) =>
          change({ ...chart, query: { ...query, sort: event.target.value as NonNullable<typeof query.sort> } })}>
          <option value="group_asc">Group ascending</option><option value="group_desc">Group descending</option>
          <option value="value_asc">Value ascending</option><option value="value_desc">Value descending</option>
        </select>
      </label>}
      {!query.distribution && !query.expression && <label>Aggregation
        <select value={query.aggregation} onChange={(event) => changeAggregation(event.target.value as Aggregation)}>
          {AGGREGATIONS.map((item) => <option key={item.value} value={item.value}
            disabled={["sum", "avg"].includes(item.value) && !columns.some((column) => ["integer", "number"].includes(column.kind))}>
            {item.label}
          </option>)}
        </select>
      </label>}
      {!query.expression && query.aggregation !== "count_rows" && <label>Measure
        <select value={query.measure ?? ""} onChange={(event) =>
          change({ ...chart, query: { ...query, measure: event.target.value } })}>
          {columns.filter(matching).filter((column) => !["sum", "avg"].includes(query.aggregation)
            || ["integer", "number"].includes(column.kind)).map((column) => <option key={column.id}>{column.id}</option>)}
        </select>
      </label>}
      {chart.kind === "pivot" && <label><input type="checkbox" checked={query.pivot_totals ?? false} onChange={(event) =>
        change({ ...chart, query: { ...query, pivot_totals: event.target.checked } })} /> Show pivot totals</label>}
      {chart.kind === "combo" && <label>Comparison measure (sum)
        <select value={query.comparison_measure ?? ""} onChange={(event) =>
          change({ ...chart, query: { ...query, comparison_measure: event.target.value } })}>
          {numericColumns.map((column) => <option key={column.id}>{column.id}</option>)}
        </select>
      </label>}
      {chart.kind === "histogram" && <label>Histogram bins
        <select value={query.bins ?? 10} onChange={(event) =>
          change({ ...chart, query: { ...query, bins: Number(event.target.value) } })}>
          {Array.from({ length: 39 }, (_, index) => <option key={index + 2}>{index + 2}</option>)}
        </select>
      </label>}
      <ExpressionEditor key={chart.kind} columns={source} chart={chart} token={token} change={change}
        reusable={charts.filter((item) => item.id !== chart.id && item.query.dataset_id === query.dataset_id && item.query.calculations?.length)} />
      <details>
        <summary>Chart display</summary>
        <label><input type="checkbox" checked={display.legend} onChange={(event) =>
          change({ ...chart, display: { ...display, legend: event.target.checked } })} /> Show legend</label>
        <label><input type="checkbox" checked={display.labels} onChange={(event) =>
          change({ ...chart, display: { ...display, labels: event.target.checked } })} /> Show data labels</label>
        <label>Null display<select value={display.null_display} onChange={(event) =>
          change({ ...chart, display: { ...display, null_display: event.target.value as "label" | "blank" } })}>
          <option value="label">Show Null</option><option value="blank">Blank</option>
        </select></label>
        <label>Highlight values at or above<input type="number" step="any" value={chart.emphasis_threshold ?? ""}
          onChange={(event) => change({ ...chart, emphasis_threshold: event.target.value === "" ? null : Number(event.target.value) })} /></label>
        <fieldset>
          <legend>Conditional formatting</legend>
          {rules.map((rule, index) => <div key={index}>
            <label>Comparison<select value={rule.operator} onChange={(event) =>
              changeRule(index, { ...rule, operator: event.target.value as FormatRule["operator"] })}>
              <option value="gte">At least</option><option value="lte">At most</option><option value="eq">Equal to</option>
            </select></label>
            <label>Rule value<input type="number" step="any" value={rule.value} onChange={(event) =>
              changeRule(index, { ...rule, value: Number(event.target.value) })} /></label>
            <label>Rule tone<select value={rule.tone} onChange={(event) =>
              changeRule(index, { ...rule, tone: event.target.value as FormatRule["tone"] })}>
              <option value="amber">Amber</option><option value="green">Green</option><option value="blue">Blue</option>
            </select></label>
            <button type="button" onClick={() => change({ ...chart, format_rules: rules.filter((_, position) => position !== index) })}>Remove rule</button>
          </div>)}
          <button type="button" disabled={rules.length >= 6} onClick={() =>
            change({ ...chart, format_rules: [...rules, { operator: "gte", tone: "amber", value: 0 }] })}>Add formatting rule</button>
        </fieldset>
        <label>Value axis scale<select value={display.scale} onChange={(event) => {
          const scale = event.target.value as "linear" | "log";
          change({ ...chart, display: { ...display, scale, minimum: null, maximum: null } });
        }}><option value="linear">Linear</option><option value="log">Log</option></select></label>
        <label>Axis minimum<input type="number" step="any" value={display.minimum ?? ""}
          onChange={(event) => axisBound("minimum", event.target.value)} /></label>
        <label>Axis maximum<input type="number" step="any" value={display.maximum ?? ""}
          onChange={(event) => axisBound("maximum", event.target.value)} /></label>
      </details>
      <button data-tone="primary" type="submit">Run query</button>
    </form>
  </aside>;
}
