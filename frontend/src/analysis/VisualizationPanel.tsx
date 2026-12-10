import type { MarkMode } from "./BarChart";
import { lazy, Suspense, useEffect, useRef, useState } from "react";
import { binLabel, numberValue, exportDocument, defaultDisplay, displayCell, getResults, getRows, type Cell, type Dataset, type ResultRow, type QueryResult,
  type RowResult, type SourceRow, type Visualization } from "./api";

const Chart = lazy(() => import("./BarChart").then((module) => ({ default: module.BarChart })));

const Advanced = lazy(() => import("./AdvancedChart").then((module) => ({ default: module.AdvancedChart })));
const ADVANCED = new Set(["histogram", "boxplot", "heatmap", "treemap", "trellis", "combo"]);

export type Marks = { revision: string; rows: SourceRow[]; limited: boolean };

function saveRows(rows: SourceRow[], columns: string[]) {
  const quote = (value: string) => {
    // Prefix display text that spreadsheet clients may otherwise run as a formula.
    const text = /^[\s]*[=+@-]/.test(value) && !/^-?\d+(\.\d+)?$/.test(value) ? "'" + value : value;
    return '"' + text.replaceAll('"', '""') + '"';
  };
  const lines = [columns.map(quote).join(","), ...rows.map((row) =>
    columns.map((column) => quote(row.values[column] == null ? "" : String(row.values[column]))).join(","))];
  const url = URL.createObjectURL(new Blob([lines.join("\r\n")], { type: "text/csv;charset=utf-8" }));
  const link = document.createElement("a");
  link.href = url;
  link.download = "marked-rows.csv";
  link.click();
  window.setTimeout(() => URL.revokeObjectURL(url), 1000);
}

export function VisualizationPanel({ chart, dataset, token, marks, changeMarks, run, onDrill, beginMark, cancelMark, documentId, canExport }: {
  chart: Visualization; dataset: Dataset; token: string; marks?: Marks;
  changeMarks: (change: (current: Marks | undefined) => Marks | undefined) => void; run: number;
  documentId?: string; canExport: boolean;
  onDrill?: (group: Cell) => void;
  beginMark: () => AbortController; cancelMark: () => void;
}) {
  const [result, setResult] = useState<QueryResult>();
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);
  const [rowError, setRowError] = useState("");
  const [calculatedMarks, setCalculatedMarks] = useState<{ key: string; rows: SourceRow[] }>();
  const [preview, setPreview] = useState<RowResult>();
  const [offset, setOffset] = useState(0);
  const [previewOpen, setPreviewOpen] = useState(false);
  const [previewMarked, setPreviewMarked] = useState(false);
  const marking = useRef<AbortController | undefined>(undefined);
  const markGroupsAvailable = dataset.marking_available && !chart.query.distribution;
  const display = chart.display ?? defaultDisplay;
  const format = (value: Cell) => value === null && display.null_display === "blank" ? "" : displayCell(value);
  const showSource = previewOpen || chart.kind === "rows";
  const requestKey = JSON.stringify(chart.query);
  const selectedIDs = marks?.rows.length ? JSON.stringify({ revision: marks.revision, rows: marks.rows.map((row) => row.id).sort((a, b) => a - b) }) : "";
  const selection = marks?.limited && marks.rows.length ? selectedIDs : marks?.limited ? JSON.stringify({ revision: marks.revision, rows: [] }) : "";
  const markedKey = selectedIDs ? JSON.stringify([requestKey, selectedIDs, documentId]) : "";
  const hasCalculations = Boolean(chart.query.calculations?.length);
  const calculated = calculatedMarks?.key === markedKey ? calculatedMarks.rows : undefined;
  const markedRows = hasCalculations ? calculated ?? [] : marks?.rows ?? [];
  const shownRows = previewMarked ? markedRows.slice(offset, offset + 25) : preview?.rows ?? [];

  useEffect(() => {
    if (!hasCalculations || !markedKey) return;
    const controller = new AbortController();
    const query = { ...chart.query, selection: JSON.parse(selectedIDs) };
    void getRows(token, controller.signal, query, { limit: 1000 }, documentId).then((result) => {
      if (!controller.signal.aborted) setCalculatedMarks({ key: markedKey, rows: result.rows });
    }).catch((failure: Error) => {
      if (!controller.signal.aborted) setRowError(failure.message);
    });
    return () => controller.abort();
  }, [hasCalculations, markedKey, token]);

  useEffect(() => {
    if (chart.kind === "rows") { setLoading(false); setResult(undefined); setError(""); return; }
    const controller = new AbortController();
    setError("");
    setResult(undefined);
    setLoading(true);
    const timer = window.setTimeout(() => {
      const query = { ...chart.query, ...(selection ? { selection: JSON.parse(selection) } : {}) };
      getResults(token, controller.signal, query, documentId).then((data) => {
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
  }, [requestKey, token, run, selection, chart.kind, documentId]);

  useEffect(() => () => marking.current?.abort(), [requestKey, token, selection, documentId]);
  useEffect(() => {
    if (!showSource || previewMarked) return;
    const controller = new AbortController();
    setPreview(undefined);
    setRowError("");
    getRows(token, controller.signal, { ...chart.query, ...(selection ? { selection: JSON.parse(selection) } : {}) },
      { offset, limit: 25 }, documentId).then((rows) => {
        if (!controller.signal.aborted) setPreview(rows);
      }).catch((failure: Error) => {
      if (!controller.signal.aborted) setRowError(failure.message);
    });
    return () => controller.abort();
  }, [requestKey, showSource, previewMarked, offset, selection, token, run, documentId]);

  function selected(row: ResultRow) {
    return markGroupsAvailable && markedRows.some((source) =>
      (!chart.query.group_by || source.values[chart.query.group_by] === row.group)
      && (!chart.query.split_by || source.values[chart.query.split_by] === row.split)
      && (!chart.query.shape_by || source.values[chart.query.shape_by] === row.shape));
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
    if (!markGroupsAvailable || !groups.length || !result?.source_revision) return;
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
        }, documentId);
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

  const headers = [...dataset.columns.map((column) => column.id), ...(chart.query.calculations ?? []).map((item) => item.name)];
  const emphasized = (value: Cell) => chart.emphasis_threshold != null && (numberValue(value) ?? -Infinity) >= chart.emphasis_threshold;
  async function exportMarked() {
    try {
      if (documentId) await exportDocument(token, documentId);
      saveRows(markedRows, headers);
    } catch (failure) {
      setRowError((failure as Error).message);
    }
  }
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
      <button type="button" onClick={() => void exportMarked()} disabled={!canExport || !markedRows.length}>Export marked rows</button>
      {chart.kind !== "rows" && <button type="button" onClick={() => { setOffset(0); setPreviewOpen(!previewOpen); }}>
        {previewOpen ? "Hide source rows" : "Preview source rows"}
      </button>}
    </div>}
    {rowError && <p role="alert">{rowError}</p>}
    {result && (result.rows.length ? <>
      {chart.kind === "kpi" && <p className="kpi-value" data-emphasized={emphasized(result.rows[0].value)}>{result.rows.length === 1 ? format(result.rows[0].value) : "Choose Entire dataset for a KPI"}</p>}
      {!["rows", "table", "pivot", "kpi"].includes(chart.kind) && <Suspense fallback={<p>Loading chart…</p>}>
        {ADVANCED.has(chart.kind) ? <Advanced chart={chart} rows={result.rows} markable={markGroupsAvailable} marked={selected} onMark={markGroups} />
          : <Chart rows={result.rows} kind={chart.kind} display={display} markable={markGroupsAvailable} marked={selected} onMark={markGroups} />}
      </Suspense>}
      {chart.kind === "treemap" && <p>Area represents positive values.</p>}
      {chart.query.distribution && <p>Use the source table to mark individual rows.</p>}
      {result.totals?.truncated && <p>Some row or column totals are outside the result limit.</p>}
      {chart.kind === "pivot" ? <div className="table-overflow"><table>
        <caption>Cross table</caption>
        <thead><tr><th scope="col">Group</th>{pivots.map((split) => <th key={JSON.stringify(split)} scope="col">{displayCell(split)}</th>)}{result.totals && <th scope="col">Total</th>}</tr></thead>
        <tbody>{groups.map((group) => <tr key={JSON.stringify(group)}>
          <th scope="row">{displayCell(group)}</th>
          {pivots.map((split) => {
            const cell = pivotValues.get(JSON.stringify([group, split]));
            return <td key={JSON.stringify(split)} data-emphasized={cell ? emphasized(cell.value) : false}>{cell && (markGroupsAvailable
              ? <button type="button" aria-label={`Mark ${displayCell(group)} / ${displayCell(split)}`}
                  aria-pressed={selected(cell)} onClick={() => void markGroups([cell])}>{format(cell.value)}</button>
              : format(cell.value))}</td>;
          })}
          {result.totals && <td>{format(result.totals.rows.find((row) => row.group === group)?.value ?? null)}</td>}
        </tr>)}</tbody>
        {result.totals && <tfoot><tr><th scope="row">Total</th>
          {pivots.map((split) => <td key={JSON.stringify(split)}>{format(result.totals!.columns.find((row) => row.split === split)?.value ?? null)}</td>)}
          <td>{format(result.totals.grand?.value ?? null)}</td></tr></tfoot>}
      </table></div> : <div className="table-overflow"><table>
        <caption>Group summary</caption>
        <thead><tr><th scope="col">Group</th>{chart.query.split_by && <th scope="col">Split</th>}
          <th scope="col">{chart.kind === "boxplot" ? "Median" : "Value"}</th>
          {chart.kind === "boxplot" && <><th scope="col">Whiskers and quartiles</th><th scope="col">Outliers</th></>}
          {chart.kind === "combo" && <th scope="col">Comparison</th>}<th scope="col">Source rows</th></tr></thead>
        <tbody>{result.rows.map((row, index) => <tr data-marked={selected(row)} key={index}>
          <th scope="row">{chart.kind === "histogram" ? binLabel(row) : chart.query.group_by ? format(row.group) : "All rows"}</th>
          {chart.query.split_by && <td>{displayCell(row.split ?? null)}</td>}
          <td data-emphasized={emphasized(row.value)}>{format(row.value)}</td>
          {chart.kind === "boxplot" && <><td>{row.box?.join(" / ")}</td><td>{row.outliers}</td></>}
          {chart.kind === "combo" && <td>{format(row.comparison ?? null)}</td>}<td>{row.row_count}</td>
          {markGroupsAvailable && <td><button type="button" aria-label={`Mark group ${displayCell(row.group)}`}
            aria-pressed={selected(row)} onClick={() => void markGroups([row])}>Mark</button></td>}
          {onDrill && <td><button type="button" aria-label={`Drill into ${displayCell(row.group)}`}
            onClick={() => onDrill(row.group)}>Drill</button></td>}
        </tr>)}</tbody>
      </table></div>}
    </> : <p>No groups match the current filter.</p>)}
    {showSource && <label><input type="checkbox" checked={previewMarked} onChange={(event) => {
      setOffset(0); setPreviewMarked(event.target.checked);
    }} /> Show marked source rows only</label>}
    {showSource && previewMarked && hasCalculations && !!selectedIDs && calculated === undefined && <p>Resolving calculated fields for marked rows…</p>}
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
        <button type="button" disabled={previewMarked ? offset + 25 >= markedRows.length : !preview?.truncated || offset >= 100_000} onClick={() => setOffset(offset + 25)}>Next rows</button>
      </div>
    </>}
  </section>;
}
