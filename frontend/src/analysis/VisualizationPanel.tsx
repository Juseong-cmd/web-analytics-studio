import { DateTime } from "./DatasetFreshness";
import type { MarkMode } from "./BarChart";
import { lazy, Suspense, useEffect, useRef, useState } from "react";
import { binLabel, numberValue, exportDocument, defaultDisplay, displayCell, getResults, getRows, type Cell, type Dataset, type ResultRow, type QueryResult,
  type RelatedScope, type RowResult, type SourceRow, type Visualization } from "./api";

const Chart = lazy(() => import("./BarChart").then((module) => ({ default: module.BarChart })));

const Advanced = lazy(() => import("./AdvancedChart").then((module) => ({ default: module.AdvancedChart })));
const ADVANCED = new Set(["histogram", "boxplot", "heatmap", "treemap", "trellis", "combo"]);

export type Marks = { revision: string; rows: SourceRow[]; limited: boolean };

function saveCsv(filename: string, columns: string[], rows: Cell[][]) {
  const quote = (value: Cell) => {
    const raw = value === null ? "" : String(value);
    // Prefix display text that spreadsheet clients may otherwise run as a formula.
    const text = /^[\s]*[=+@-]/.test(raw) && !/^-?\d+(\.\d+)?$/.test(raw) ? "'" + raw : raw;
    return '"' + text.replaceAll('"', '""') + '"';
  };
  const lines = [columns, ...rows].map((row) => row.map(quote).join(","));
  const url = URL.createObjectURL(new Blob([lines.join("\r\n")], { type: "text/csv;charset=utf-8" }));
  const link = document.createElement("a");
  link.href = url;
  link.download = filename;
  link.click();
  window.setTimeout(() => URL.revokeObjectURL(url), 1000);
}

export function VisualizationPanel({ chart, dataset, token, marks, changeMarks, run, onDrill, beginMark, cancelMark, documentId, canExport, relatedHighlight }: {
  chart: Visualization; dataset: Dataset; token: string; marks?: Marks;
  changeMarks: (change: (current: Marks | undefined) => Marks | undefined) => void; run: number;
  documentId?: string; canExport: boolean; relatedHighlight?: RelatedScope;
  onDrill?: (group: Cell) => void;
  beginMark: () => AbortController; cancelMark: () => void;
}) {
  const [result, setResult] = useState<QueryResult>();
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);
  const [rowError, setRowError] = useState("");
  const [linked, setLinked] = useState<{ key: string; rows: ResultRow[]; warning: string }>();
  const [calculatedMarks, setCalculatedMarks] = useState<{ key: string; rows: SourceRow[] }>();
  const [preview, setPreview] = useState<RowResult>();
  const [offset, setOffset] = useState(0);
  const [previewOpen, setPreviewOpen] = useState(false);
  const [previewMarked, setPreviewMarked] = useState(false);
  const marking = useRef<AbortController | undefined>(undefined);
  const markGroupsAvailable = dataset.marking_available;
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

  const groupKey = (row: ResultRow) => JSON.stringify([row.group, row.split, row.shape]);
  const highlightKey = relatedHighlight ? JSON.stringify([requestKey, relatedHighlight, documentId, selection]) : "";
  useEffect(() => {
    if (!relatedHighlight || !highlightKey || chart.query.distribution || chart.kind === "rows") return;
    const controller = new AbortController();
    const query = { ...chart.query, related_scope: relatedHighlight, aggregation: "count_rows" as const,
      measure: null, expression: null, comparison_measure: null, pivot_totals: false, size_by: null, limit: 200,
      ...(selection ? { selection: JSON.parse(selection) } : {}),
    };
    getResults(token, controller.signal, query, documentId).then((result) => {
      if (!controller.signal.aborted) setLinked({ key: highlightKey, rows: result.rows.filter((row) => row.row_count > 0),
        warning: result.truncated ? "Some linked groups exceed the highlight limit." : "" });
    }).catch((failure: Error) => {
      if (!controller.signal.aborted) setLinked({ key: highlightKey, rows: [], warning: failure.message });
    });
    return () => controller.abort();
  }, [highlightKey, token, chart.kind]);
  const linkedGroups = new Set(linked?.key === highlightKey ? linked.rows.map(groupKey) : []);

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
    if (chart.kind === "histogram" && chart.query.measure) {
      const measure = chart.query.measure;
      const last = row.bin_index === (chart.query.bins ?? 10) - 1 || row.group === row.upper;
      return markedRows.some((source) => {
        const value = numberValue(source.values[measure]);
        return value !== null && value >= Number(row.group) && (last ? value <= Number(row.upper) : value < Number(row.upper));
      });
    }
    return linkedGroups.has(groupKey(row)) || (markGroupsAvailable && markedRows.some((source) =>
      (!chart.query.group_by || source.values[chart.query.group_by] === row.group)
      && (!chart.query.split_by || source.values[chart.query.split_by] === row.split)
      && (!chart.query.shape_by || source.values[chart.query.shape_by] === row.shape)));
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
          ...(cell.bin_index !== undefined ? { histogram_bin: cell.bin_index } :
            { group: cell.group, split: cell.split, shape: cell.shape, group_selected: true }),
          expected_revision: revision, limit: 1000,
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
  function tone(value: Cell) {
    const number = numberValue(value);
    if (number === null) return undefined;
    const rule = chart.format_rules?.find((item) => item.operator === "gte" ? number >= item.value :
      item.operator === "lte" ? number <= item.value : number === item.value);
    return rule?.tone ?? (chart.emphasis_threshold != null && number >= chart.emphasis_threshold ? "amber" : undefined);
  }
  const emphasized = (value: Cell) => Boolean(tone(value));
  async function exportCsv(scope: "marked" | "source" | "summary") {
    try {
      if (documentId) await exportDocument(token, documentId);
      if (scope === "summary" && result) {
        const chartQuery = chart.query;
        const fields: [string, (row: ResultRow) => Cell][] = [["Group", (row) => row.group]];
        if (chartQuery.split_by) fields.push(["Split", (row) => row.split ?? null]);
        if (chartQuery.shape_by) fields.push(["Shape", (row) => row.shape ?? null]);
        if (chartQuery.distribution === "histogram") fields.push(["Upper edge", (row) => row.upper ?? null]);
        fields.push(["Value", (row) => row.value]);
        if (chartQuery.comparison_measure) fields.push(["Comparison", (row) => row.comparison ?? null]);
        if (chartQuery.distribution === "boxplot") {
          fields.push(["Box statistics", (row) => row.box?.join(" / ") ?? null], ["Outliers", (row) => row.outliers ?? null]);
        }
        fields.push(["Source rows", (row) => row.row_count]);
        saveCsv("analysis-results.csv", fields.map(([key]) => key), result.rows.map((row) => fields.map(([, value]) => value(row))));
      } else {
        const rows = scope === "marked" ? markedRows : shownRows;
        saveCsv(scope === "marked" ? "marked-rows.csv" : "source-page.csv", headers,
          rows.map((row) => headers.map((column) => row.values[column] ?? null)));
      }
    } catch (failure) {
      setRowError((failure as Error).message);
    }
  }

  const pivots = [...new Set(result?.rows.map((row) => row.split ?? null))];
  const groups = [...new Set(result?.rows.map((row) => row.group))];
  const pivotValues = new Map(result?.rows.map((row) => [JSON.stringify([row.group, row.split]), row]));

  return <section aria-label="Analysis results">
    {dataset.source_as_of ? <p>Source data as of <DateTime value={dataset.source_as_of} /></p>
      : dataset.published_at && <p>Snapshot published <DateTime value={dataset.published_at} /></p>}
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
      <button type="button" onClick={() => void exportCsv("marked")} disabled={!canExport || !markedRows.length}>Export marked rows</button>
      {chart.kind !== "rows" && <button type="button" onClick={() => { setOffset(0); setPreviewOpen(!previewOpen); }}>
        {previewOpen ? "Hide source rows" : "Preview source rows"}
      </button>}
    </div>}
    {canExport && result?.rows.length ? <button type="button" onClick={() => void exportCsv("summary")}>
      {result.truncated ? "Export visible results" : "Export results"}
    </button> : null}
    {linked?.key === highlightKey && linked.warning && <p role="status">{linked.warning}</p>}
    {rowError && <p role="alert">{rowError}</p>}
    {result && (result.rows.length ? <>
      {chart.kind === "kpi" && <p className="kpi-value" data-emphasized={emphasized(result.rows[0].value)} data-tone={tone(result.rows[0].value)}>{result.rows.length === 1 ? format(result.rows[0].value) : "Choose Entire dataset for a KPI"}</p>}
      {!["rows", "table", "pivot", "kpi"].includes(chart.kind) && <Suspense fallback={<p>Loading chart…</p>}>
        {ADVANCED.has(chart.kind) ? <Advanced chart={chart} rows={result.rows} markable={markGroupsAvailable} marked={selected} onMark={markGroups} />
          : <Chart rows={result.rows} kind={chart.kind} display={display} markable={markGroupsAvailable} marked={selected} onMark={markGroups} />}
      </Suspense>}
      {chart.kind === "treemap" && <p>Area represents positive values.</p>}
      {result.totals?.truncated && <p>Some row or column totals are outside the result limit.</p>}
      {chart.kind === "pivot" ? <div className="table-overflow"><table>
        <caption>Cross table</caption>
        <thead><tr><th scope="col">Group</th>{pivots.map((split) => <th key={JSON.stringify(split)} scope="col">{displayCell(split)}</th>)}{result.totals && <th scope="col">Total</th>}</tr></thead>
        <tbody>{groups.map((group) => <tr key={JSON.stringify(group)}>
          <th scope="row">{displayCell(group)}</th>
          {pivots.map((split) => {
            const cell = pivotValues.get(JSON.stringify([group, split]));
            return <td key={JSON.stringify(split)} data-emphasized={cell ? emphasized(cell.value) : false} data-tone={cell && tone(cell.value)}>{cell && (markGroupsAvailable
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
          <td data-emphasized={emphasized(row.value)} data-tone={tone(row.value)}>{format(row.value)}</td>
          {chart.kind === "boxplot" && <><td>{row.box?.join(" / ")}</td><td>{row.outliers}</td></>}
          {chart.kind === "combo" && <td>{format(row.comparison ?? null)}</td>}<td>{row.row_count}</td>
          {markGroupsAvailable && <td><button type="button" aria-label={chart.kind === "histogram" ? `Mark bin ${binLabel(row)}` : `Mark group ${displayCell(row.group)}`}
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
        {canExport && <button type="button" disabled={!shownRows.length} onClick={() => void exportCsv("source")}>Export source page</button>}
        <button type="button" disabled={!offset} onClick={() => setOffset(offset - 25)}>Previous rows</button>
        <button type="button" disabled={previewMarked ? offset + 25 >= markedRows.length : !preview?.truncated || offset >= 100_000} onClick={() => setOffset(offset + 25)}>Next rows</button>
      </div>
    </>}
  </section>;
}
