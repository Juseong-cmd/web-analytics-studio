import { lazy, Suspense, useEffect, useState, type FormEvent } from "react";
import { displayCell, getDatasets, getResults, type Aggregation, type Dataset, type QueryResult } from "./api";

const BarChart = lazy(() => import("./BarChart").then((module) => ({ default: module.BarChart })));

const AGGREGATIONS: { value: Aggregation; label: string }[] = [
  { value: "count_rows", label: "Count rows" }, { value: "sum", label: "Sum" },
  { value: "avg", label: "Average" }, { value: "count", label: "Count values" },
  { value: "distinct_count", label: "Distinct count" }, { value: "min", label: "Minimum" },
  { value: "max", label: "Maximum" },
];

function QueryPanel({ dataset, token }: { dataset: Dataset; token: string }) {
  const [group, setGroup] = useState(dataset.columns[0]?.id ?? "");
  const [aggregation, setAggregation] = useState<Aggregation>("count_rows");
  const [measure, setMeasure] = useState("");
  const [filter, setFilter] = useState("");
  const [filterValue, setFilterValue] = useState("");
  const [run, setRun] = useState(0);
  const [result, setResult] = useState<QueryResult>();
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);
  const numericOnly = aggregation === "sum" || aggregation === "avg";
  const measures = dataset.columns.filter((column) =>
    !numericOnly || column.kind === "number" || column.kind === "integer",
  );
  const selectedMeasure = measures.some((column) => column.id === measure) ? measure : measures[0]?.id;
  const selectedFilter = dataset.columns.find((column) => column.id === filter);

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setRun((revision) => revision + 1);
  }

  useEffect(() => {
    const controller = new AbortController();
    const hasValue = filterValue.trim() !== "";
    const filterKind = selectedFilter?.kind;
    const parsedFilter = filterKind === "integer" || filterKind === "number"
      ? Number(filterValue)
      : filterKind === "boolean" ? filterValue === "true" : filterValue;
    if (selectedFilter && (
      !hasValue ||
      (filterKind === "integer" && !Number.isSafeInteger(parsedFilter)) ||
      (filterKind === "number" && !Number.isFinite(parsedFilter)) ||
      (filterKind === "boolean" && !["true", "false"].includes(filterValue))
    )) {
      setError("Enter a value matching the filter column.");
      setResult(undefined);
      setLoading(false);
      return () => controller.abort();
    }
    if (aggregation !== "count_rows" && !selectedMeasure) {
      setError("This dataset has no column of the required type.");
      setResult(undefined);
      setLoading(false);
      return () => controller.abort();
    }
    setLoading(true);
    setError("");
    setResult(undefined);
    const timer = window.setTimeout(() => {
      getResults(token, controller.signal, {
        dataset_id: dataset.id,
        group_by: group || null,
        aggregation,
        measure: aggregation === "count_rows" ? null : selectedMeasure!,
        filters: selectedFilter ? [{ column: selectedFilter.id, operator: "eq", value: parsedFilter }] : [],
        limit: 50,
      }).then((data) => {
        if (!controller.signal.aborted) setResult(data);
      }).catch((failure: Error) => {
        if (!controller.signal.aborted) setError(failure.message);
      }).finally(() => {
        if (!controller.signal.aborted) setLoading(false);
      });
    }, 250);
    return () => {
      controller.abort();
      window.clearTimeout(timer);
    };
  }, [aggregation, dataset.id, filterValue, group, run, selectedFilter, selectedMeasure, token]);

  return (
    <div className="analysis-layout">
      <aside aria-label="Query properties">
        <h2>Query properties</h2>
        <form onSubmit={submit}>
          <label>Group by
            <select value={group} onChange={(event) => setGroup(event.target.value)}>
              <option value="">Entire dataset</option>
              {dataset.columns.map((column) => <option key={column.id}>{column.id}</option>)}
            </select>
          </label>
          <label>Aggregation
            <select value={aggregation} onChange={(event) => setAggregation(event.target.value as Aggregation)}>
              {AGGREGATIONS.map((item) => <option key={item.value} value={item.value}>{item.label}</option>)}
            </select>
          </label>
          {aggregation !== "count_rows" && <label>Measure
            <select value={selectedMeasure ?? ""} onChange={(event) => setMeasure(event.target.value)}>
              {!measures.length && <option value="">No compatible columns</option>}
              {measures.map((column) => <option key={column.id}>{column.id}</option>)}
            </select>
          </label>}
          <label>Filter column
            <select value={filter} onChange={(event) => { setFilter(event.target.value); setFilterValue(""); }}>
              <option value="">All values</option>
              {dataset.columns.map((column) => <option key={column.id}>{column.id}</option>)}
            </select>
          </label>
          {selectedFilter && <label>Filter equals
            <input value={filterValue} maxLength={512} onChange={(event) => setFilterValue(event.target.value)} />
          </label>}
          <button type="submit" disabled={loading}>Run query</button>
        </form>
      </aside>
      <section aria-label="Analysis results">
        <h2>{dataset.title}</h2>
        <p role={error ? "alert" : "status"}>
          {error || (loading ? "Querying data…" : result
            ? `${result.rows.length} groups${result.truncated ? " (additional groups omitted)" : ""} · Cache: ${result.cache}`
            : "Ready")}
        </p>
        {result && (result.rows.length ? <>
          <Suspense fallback={<p>Loading chart…</p>}><BarChart rows={result.rows} /></Suspense>
          <table>
            <caption>Group summary</caption>
            <thead><tr><th scope="col">Group</th><th scope="col">Value</th><th scope="col">Source rows</th></tr></thead>
            <tbody>{result.rows.map((row, index) => <tr key={index}>
              <th scope="row">{displayCell(row.group)}</th>
              <td>{displayCell(row.value)}</td><td>{row.row_count}</td>
            </tr>)}</tbody>
          </table>
        </> : <p>No groups match the current filter.</p>)}
      </section>
    </div>
  );
}

export function Workspace({ demo }: { demo: boolean }) {
  const [token, setToken] = useState("");
  const [draft, setDraft] = useState("");
  const [reconnect, setReconnect] = useState(0);
  const [loaded, setLoaded] = useState(false);
  const [datasets, setDatasets] = useState<Dataset[]>([]);
  const [datasetId, setDatasetId] = useState("");
  const [error, setError] = useState("");
  const dataset = datasets.find((item) => item.id === datasetId) ?? datasets[0];

  useEffect(() => {
    if (demo && !token) return;
    const controller = new AbortController();
    getDatasets(token, controller.signal).then((data) => {
      if (!controller.signal.aborted) {
        setDatasets(data);
        setLoaded(true);
      }
    }).catch((failure: Error) => {
      if (!controller.signal.aborted) setError(failure.message);
    });
    return () => controller.abort();
  }, [demo, reconnect, token]);

  return (
    <main className="analysis-workspace">
      <header><h1>Web Analytics Studio</h1><a href="/">Service status</a></header>
      {demo && <form className="demo-access" onSubmit={(event) => {
        event.preventDefault();
        setError("");
        setDatasets([]);
        setLoaded(false);
        setReconnect((value) => value + 1);
        setToken(draft.trim());
        setDraft("");
      }}>
        <label>Synthetic demo token<input type="password" value={draft}
          onChange={(event) => setDraft(event.target.value)} required />
        </label>
        <button>Connect</button>
      </form>}
      {error && <p role="alert">{error}</p>}
      {!error && !dataset && (!demo || token) && <p role="status">
        {loaded ? "No datasets available." : "Loading datasets…"}
      </p>}
      {dataset && <>
        <label className="dataset-picker">Data source
          <select value={dataset.id} onChange={(event) => setDatasetId(event.target.value)}>
            {datasets.map((item) => <option key={item.id} value={item.id}>{item.title}</option>)}
          </select>
        </label>
        <QueryPanel key={dataset.id} dataset={dataset} token={token} />
      </>}
    </main>
  );
}
