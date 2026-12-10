import type { MarkMode } from "./BarChart";
import { lazy, Suspense, useEffect, useRef, useState } from "react";
import { defaultDisplay, displayCell, getResults, getRows, type Cell, type Dataset, type ResultRow, type QueryResult,
  type RowResult, type SourceRow, type Visualization } from "./api";

const Chart = lazy(() => import("./BarChart").then((module) => ({ default: module.BarChart })));

export type Marks = { revision: string; rows: SourceRow[]; limited: boolean };

function saveRows(rows: SourceRow[], columns: string[]) {
  const quote = (value: string) => {
    // Prefix display text that spreadsheet clients may otherwise run as a formula.
    const text = /^[\s]*[=+@-]/.test(value) && !/^-?\d+(\.\d+)?$/.test(value) ? "'" + value : value;
    return '"' + text.replaceAll('"', '""') + '"';
  };
  const lines = [columns.map(quote).join(","), ...rows.map((row) =>
    columns.map((column) => quote(row.values[column] === null ? "" : String(row.values[column]))).join(","))];
  const url = URL.createObjectURL(new Blob([lines.join("\r\n")], { type: "text/csv;charset=utf-8" }));
  const link = document.createElement("a");
  link.href = url;
  link.download = "marked-rows.csv";
  link.click();
  window.setTimeout(() => URL.revokeObjectURL(url), 1000);
}

export function VisualizationPanel({ chart, dataset, token, marks, changeMarks, run, onDrill, beginMark, cancelMark }: {
  chart: Visualization; dataset: Dataset; token: string; marks?: Marks;
  changeMarks: (change: (current: Marks | undefined) => Marks | undefined) => void; run: number;
  onDrill?: (group: Cell) => void;
  beginMark: () => AbortController; cancelMark: () => void;
}) {
  const [result, setResult] = useState<QueryResult>();
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);
  const [rowError, setRowError] = useState("");
  const [preview, setPreview] = useState<RowResult>();
  const [offset, setOffset] = useState(0);
  const [previewOpen, setPreviewOpen] = useState(false);
  const [previewMarked, setPreviewMarked] = useState(false);
  const marking = useRef<AbortController | undefined>(undefined);
  const display = chart.display ?? defaultDisplay;
  const format = (value: Cell) => value === null && display.null_display === "blank" ? "" : displayCell(value);
  const showSource = previewOpen || chart.kind === "rows";
  const shownRows = previewMarked ? (marks?.rows.slice(offset, offset + 25) ?? []) : (preview?.rows ?? []);
  const requestKey = JSON.stringify(chart.query);
  const selection = marks?.limited ? JSON.stringify({ revision: marks.revision, rows: marks.rows.map((row) => row.id).sort((a, b) => a - b) }) : "";

  useEffect(() => {
    if (chart.kind === "rows") { setLoading(false); setResult(undefined); setError(""); return; }
    const controller = new AbortController();
    setError("");
    setResult(undefined);
    setLoading(true);
    const timer = window.setTimeout(() => {
      const query = { ...chart.query, ...(selection ? { selection: JSON.parse(selection) } : {}) };
      getResults(token, controller.signal, query).then((data) => {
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
  }, [requestKey, token, run, selection, chart.kind]);

  useEffect(() => () => marking.current?.abort(), [requestKey, token, selection]);
  useEffect(() => {
    if (!showSource || previewMarked) return;
    const controller = new AbortController();
    setPreview(undefined);
    setRowError("");
    getRows(token, controller.signal, { ...chart.query, ...(selection ? { selection: JSON.parse(selection) } : {}) },
      { offset, limit: 25 }).then((rows) => {
        if (!controller.signal.aborted) setPreview(rows);
      }).catch((failure: Error) => {
      if (!controller.signal.aborted) setRowError(failure.message);
    });
    return () => controller.abort();
  }, [requestKey, showSource, previewMarked, offset, selection, token, run]);

  function selected(row: ResultRow) {
    return marks?.rows.some((source) =>
      (!chart.query.group_by || source.values[chart.query.group_by] === row.group)
      && (!chart.query.split_by || source.values[chart.query.split_by] === row.split)
      && (!chart.query.shape_by || source.values[chart.query.shape_by] === row.shape)) ?? false;
  }

  function toggleRows(rows: SourceRow[], revision: string, mode: MarkMode) {
    changeMarks((previous) => {
      const sameRevision = previous?.revision === revision;
      const current = new Map(sameRevision && mode !== "replace" ? previous.rows.map((row) => [row.id, row]) : []);
      if (mode === "toggle" && rows.every((row) => current.has(row.id))) {
        rows.forEach((row) => current.delete(row.id));
      } else {
        rows.forEach((row) => current.set(row.id, row));
      }
      if (current.size > 1000) return previous;
      return { revision, rows: [...current.values()], limited: sameRevision ? previous.limited : false };
    });
  }

  async function markGroups(groups: ResultRow[], mode: MarkMode = "toggle") {
    if (!dataset.marking_available || !groups.length || !result?.source_revision) return;
    const controller = beginMark();
    marking.current = controller;
    setRowError("");
    try {
      const rows = new Map<number, SourceRow>();
      const revision = result.source_revision;
      const visibleQuery = { ...chart.query, ...(selection ? { selection: JSON.parse(selection) } : {}) };
      for (const cell of groups) {
        const page = await getRows(token, controller.signal, visibleQuery, {
          group: cell.group, split: cell.split, shape: cell.shape, group_selected: true, expected_revision: revision, limit: 1000,
        });
        page.rows.forEach((row) => rows.set(row.id, row));
        if (page.truncated || rows.size > 1000) throw new Error("Select a smaller range. Marking supports up to 1,000 source rows.");
      }
      if (controller.signal.aborted) return;
      const combined = new Set([...(marks?.rows ?? []).map((row) => row.id), ...rows.keys()]);
      if (mode !== "replace" && marks?.revision === revision && combined.size > 1000) throw new Error("Clear some marked rows before adding more.");
      toggleRows([...rows.values()], revision, mode);
    } catch (error) {
      if (!controller.signal.aborted) setRowError((error as Error).message);
    }
  }

  const headers = dataset.columns.map((column) => column.id);
  const pivots = [...new Set(result?.rows.map((row) => row.split ?? null))];
  const groups = [...new Set(result?.rows.map((row) => row.group))];
  const pivotValues = new Map(result?.rows.map((row) => [JSON.stringify([row.group, row.split]), row]));

  return <section aria-label="Analysis results">
    <p role={error ? "alert" : "status"}>
      {error || (chart.kind === "rows" ? (preview ? `${preview.rows.length} source rows on this page` : "Reading source rows…") : loading ? "Querying data…" : result
        ? `${result.rows.length} groups${result.truncated ? " (additional groups omitted)" : ""} · Cache: ${result.cache}`
        : "Ready")}
    </p>
    {dataset.marking_available && <div className="mark-controls">
      <span>{marks?.rows.length ?? 0} marked rows</span>
      <label><input type="checkbox" checked={marks?.limited ?? false} disabled={!marks}
        onChange={(event) => changeMarks((current) => current && { ...current, limited: event.target.checked })} /> Limit to marking</label>
      <button type="button" onClick={() => { cancelMark(); changeMarks(() => undefined); }} disabled={!marks}>Clear marking</button>
      <button type="button" onClick={() => saveRows(marks?.rows ?? [], headers)} disabled={!marks?.rows.length}>Export marked rows</button>
      {chart.kind !== "rows" && <button type="button" onClick={() => { setOffset(0); setPreviewOpen(!previewOpen); }}>
        {previewOpen ? "Hide source rows" : "Preview source rows"}
      </button>}
    </div>}
    {rowError && <p role="alert">{rowError}</p>}
    {result && (result.rows.length ? <>
      {chart.kind === "kpi" && <p className="kpi-value">{result.rows.length === 1 ? format(result.rows[0].value) : "Choose Entire dataset for a KPI"}</p>}
      {!["rows", "table", "pivot", "kpi"].includes(chart.kind) && <Suspense fallback={<p>Loading chart…</p>}>
        <Chart rows={result.rows} kind={chart.kind} display={display} markable={dataset.marking_available} marked={selected} onMark={markGroups} />
      </Suspense>}
      {chart.kind === "pivot" ? <div className="table-overflow"><table>
        <caption>Cross table</caption>
        <thead><tr><th scope="col">Group</th>{pivots.map((split) => <th key={JSON.stringify(split)} scope="col">{displayCell(split)}</th>)}</tr></thead>
        <tbody>{groups.map((group) => <tr key={JSON.stringify(group)}>
          <th scope="row">{displayCell(group)}</th>
          {pivots.map((split) => {
            const cell = pivotValues.get(JSON.stringify([group, split]));
            return <td key={JSON.stringify(split)}>{cell && (dataset.marking_available
              ? <button type="button" aria-label={`Mark ${displayCell(group)} / ${displayCell(split)}`}
                  aria-pressed={selected(cell)} onClick={() => void markGroups([cell])}>{format(cell.value)}</button>
              : format(cell.value))}</td>;
          })}
        </tr>)}</tbody>
      </table></div> : <div className="table-overflow"><table>
        <caption>Group summary</caption>
        <thead><tr><th scope="col">Group</th>{chart.query.split_by && <th scope="col">Split</th>}
          <th scope="col">Value</th><th scope="col">Source rows</th></tr></thead>
        <tbody>{result.rows.map((row, index) => <tr data-marked={selected(row)} key={index}>
          <th scope="row">{chart.query.group_by ? format(row.group) : "All rows"}</th>
          {chart.query.split_by && <td>{displayCell(row.split ?? null)}</td>}
          <td>{format(row.value)}</td><td>{row.row_count}</td>
          {dataset.marking_available && <td><button type="button" aria-label={`Mark group ${displayCell(row.group)}`}
            aria-pressed={selected(row)} onClick={() => void markGroups([row])}>Mark</button></td>}
          {onDrill && <td><button type="button" aria-label={`Drill into ${displayCell(row.group)}`}
            onClick={() => onDrill(row.group)}>Drill</button></td>}
        </tr>)}</tbody>
      </table></div>}
    </> : <p>No groups match the current filter.</p>)}
    {showSource && <label><input type="checkbox" checked={previewMarked} onChange={(event) => {
      setOffset(0); setPreviewMarked(event.target.checked);
    }} /> Show marked source rows only</label>}
    {showSource && (previewMarked || preview) && <>
      <div className="table-overflow"><table>
        <caption>Source rows</caption>
        <thead><tr><th scope="col">Row</th>{headers.map((header) => <th key={header} scope="col">{header}</th>)}</tr></thead>
        <tbody>{shownRows.map((row) => <tr key={row.id} data-marked={marks?.rows.some((entry) => entry.id === row.id)}>
          <th scope="row"><button type="button" aria-label={`Mark source row ${row.id}`}
            aria-pressed={marks?.rows.some((entry) => entry.id === row.id) ?? false}
            onClick={() => { cancelMark(); toggleRows([row], previewMarked ? marks!.revision : preview!.revision, "toggle"); }}>{row.id}</button></th>
          {headers.map((header) => <td key={header}>{format(row.values[header] ?? null)}</td>)}
        </tr>)}</tbody>
      </table></div>
      <div className="mark-controls">
        <button type="button" disabled={!offset} onClick={() => setOffset(offset - 25)}>Previous rows</button>
        <button type="button" disabled={previewMarked ? offset + 25 >= (marks?.rows.length ?? 0) : !preview?.truncated || offset >= 100_000} onClick={() => setOffset(offset + 25)}>Next rows</button>
      </div>
    </>}
  </section>;
}
