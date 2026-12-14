import { Fragment, useEffect, useId, useRef, useState, type ChangeEvent, type CSSProperties } from "react";
import { ApiError, calculatedColumns, exportDocument, twoDimensions, editColumnType, getDatasets, getExample, getRevision, listDocuments, listRevisions, loadDocument, saveDocument, uploadDataset, type AnalysisDocument,
  type AnalysisSpec, type AnalysisSummary, type Capabilities, type Cell, type Dataset, type Filter, type Kind, type RelatedScope, type Visualization } from "./api";
import { RelationshipEditor } from "./RelationshipEditor";
import { TextWidgets } from "./TextWidgets";
import { SharingPanel } from "./SharingPanel";
import { DatasetFreshness } from "./DatasetFreshness";
import { DataCanvas } from "./DataCanvas";
import { DataFunctions } from "./DataFunctions";
import { FilterProperties, QueryProperties } from "./QueryProperties";
import { type Marks, VisualizationPanel } from "./VisualizationPanel";

function createChart(dataset: Dataset): Visualization {
  return { id: crypto.randomUUID(), title: dataset.title, kind: "bar", span: 2,
    query: { dataset_id: dataset.id, group_by: dataset.columns[0]?.id ?? null,
      aggregation: "count_rows", measure: null, filters: [], limit: 50 } };
}

function newAnalysis(dataset?: Dataset): AnalysisSpec {
  return { schema_version: 1, title: "Untitled analysis",
    pages: [{ id: crypto.randomUUID(), title: "Page 1", visualizations: dataset ? [createChart(dataset)] : [] }] };
}

function download(analysis: AnalysisSpec) {
  const url = URL.createObjectURL(new Blob([JSON.stringify(analysis, null, 2)], { type: "application/json" }));
  const link = document.createElement("a");
  link.href = url;
  link.download = "analysis.json";
  link.click();
  window.setTimeout(() => URL.revokeObjectURL(url), 1000);
}

type History = { past: AnalysisSpec[]; draft: AnalysisSpec; future: AnalysisSpec[] };
const resetHistory = (draft: AnalysisSpec): History => ({ past: [], draft, future: [] });
const VISUALIZATION_DRAG = "application/x-was-visualization";

export function AnalysisEditor({ datasets, token, capabilities, onUpload }: {
  datasets: Dataset[]; token: string; capabilities: Capabilities; onUpload: (dataset: Dataset) => void;
}) {
  const [history, setHistory] = useState(() => resetHistory(newAnalysis(datasets[0])));
  const { draft, past, future } = history;
  const [current, setCurrent] = useState<AnalysisDocument>();
  const [sharing, setSharing] = useState(false);
  const [documents, setDocuments] = useState<AnalysisSummary[]>([]);
  const [pageId, setPageId] = useState("");
  const [pageToDelete, setPageToDelete] = useState<string>();
  const deletePageDialog = useRef<HTMLDialogElement>(null);
  const deletePageTitle = useId();
  const [chartId, setChartId] = useState("");
  const [error, setError] = useState("");
  const [info, setInfo] = useState("");
  const [busy, setBusy] = useState(false);
  const [refreshSequence, setRefreshSequence] = useState(0);
  const [epoch, setEpoch] = useState(0);
  const [showProperties, setShowProperties] = useState(true);
  const [showData, setShowData] = useState(true);
  const [propertiesWidth, setPropertiesWidth] = useState(() => {
    try {
      const stored = Number(localStorage.getItem("was.properties.width"));
      return stored >= 170 && stored <= 300 ? stored : 210;
    } catch {
      return 210;
    }
  });
  const [typeColumn, setTypeColumn] = useState("");
  const [columnKind, setColumnKind] = useState<Kind>("text");
  const [revisions, setRevisions] = useState<number[]>([]);
  const [previewRevision, setPreviewRevision] = useState("");
  const [propertyName, setPropertyName] = useState("");
  const [propertyColumn, setPropertyColumn] = useState("");
  const [propertyValue, setPropertyValue] = useState("");
  const [schemeName, setSchemeName] = useState("");
  const [markSchemes, setMarkSchemes] = useState(["Default"]);
  const [markScheme, setMarkScheme] = useState("Default");
  const [markName, setMarkName] = useState("");
  const [marks, setMarks] = useState<Record<string, Record<string, Marks | undefined>>>({});
  const requests = useRef(new Map<string, AbortController>());
  const [runs, setRuns] = useState<Record<string, number>>({});
  const editor = useRef<HTMLDivElement>(null);
  const analysisBody = useRef<HTMLDivElement>(null);
  const pending = useRef<AbortController | undefined>(undefined);

  const page = draft.pages.find((item) => item.id === pageId) ?? draft.pages[0];
  const allCharts = draft.pages.flatMap((item) => item.visualizations);
  const active = page.visualizations.find((item) => item.id === chartId) ?? page.visualizations[0];
  const dataset = datasets.find((item) => item.id === active?.query.dataset_id);
  const schemes = draft.filter_schemes ?? [];
  const localCalculatedFilters = active?.query.filters.some((filter) => active.query.calculations?.some((item) => item.name === filter.column));
  const availableSchemes = schemes.filter((scheme) => scheme.dataset_id === dataset?.id);
  const properties = draft.properties ?? [];
  const availableProperties = properties.filter((item) => item.dataset_id === dataset?.id);
  const boundProperty = properties.find((item) => item.id === active?.property_id);
  const canEdit = current?.access.can_edit ?? true;
  const canExport = current?.access.can_export ?? true;
  const lockedPositions = new Set(current?.locked.filter((item) => item.page_id === page.id).map((item) => item.position));
  const visiblePositions = Array.from({ length: page.visualizations.length + lockedPositions.size }, (_, position) => position)
    .filter((position) => !lockedPositions.has(position));
  const lockedWidget = (position: number) => <article key={position} className="locked-visualization">
    Visualization locked · Dataset access required
  </article>;
  const titleDirty = current ? JSON.stringify(draft) !== JSON.stringify(current.analysis) : !!past.length;

  useEffect(() => {
    if (analysisBody.current) analysisBody.current.scrollTop = 0;
  }, [page.id]);

  useEffect(() => {
    const controller = new AbortController();
    if (capabilities.documents) listDocuments(token, controller.signal).then(setDocuments).catch((failure: Error) => {
      if (!controller.signal.aborted) setError(failure.message);
    });
    return () => {
      controller.abort();
      pending.current?.abort();
    };
  }, [token, capabilities.documents]);

  useEffect(() => {
    if (!current?.access.can_edit) { setRevisions([]); return; }
    const controller = new AbortController();
    listRevisions(token, current.id, controller.signal).then((items) => {
      if (!controller.signal.aborted) setRevisions(items);
    }).catch((failure: Error) => {
      if (!controller.signal.aborted) setError(failure.message);
    });
    return () => controller.abort();
  }, [current, token]);

  useEffect(() => {
    const id = new URLSearchParams(location.search).get("document");
    if (id && capabilities.documents) void open(id);
  }, [token, capabilities.documents]);

  useEffect(() => {
    if (!current) return;
    const controller = new AbortController();
    let checking = false;
    async function refresh() {
      if (!current || checking || document.hidden) return;
      checking = true;
      try {
        const record = await loadDocument(token, current.id, controller.signal);
        if (controller.signal.aborted) return;
        if (JSON.stringify([record.access, record.locked]) !== JSON.stringify([current.access, current.locked]) ||
            (!canEdit && record.revision !== current.revision)) {
          reset(record.analysis, record);
          setInfo("Document access or revision updated.");
        }
      } catch (failure) {
        if (controller.signal.aborted) return;
        if (failure instanceof ApiError && [401, 403, 404].includes(failure.status)) {
          reset(newAnalysis(datasets[0]));
          setDocuments((items) => items.filter((item) => item.id !== current.id));
          setInfo("");
          setError("Analysis access has ended.");
        }
      } finally {
        checking = false;
      }
    }
    const timer = window.setInterval(() => void refresh(), 15_000);
    const onVisible = () => void refresh();
    document.addEventListener("visibilitychange", onVisible);
    window.addEventListener("focus", onVisible);
    return () => {
      controller.abort();
      window.clearInterval(timer);
      document.removeEventListener("visibilitychange", onVisible);
      window.removeEventListener("focus", onVisible);
    };
  }, [current, token, canEdit, datasets]);

  function resetMarkRequests() {
    requests.current.forEach((controller) => controller.abort());
    requests.current.clear();
  }

  function edit(change: (analysis: AnalysisSpec) => AnalysisSpec) {
    if (!canEdit) return;
    setHistory((before) => {
      const next = change(before.draft);
      const retained = new Map(next.pages.flatMap((page) => page.visualizations.map((item) => [item.id, item] as const)));
      const pages = next.pages.map((page) => ({ ...page, visualizations: page.visualizations.map((item) => {
        const relation = item.relationship;
        if (!relation) return item;
        const source = retained.get(relation.source_visualization);
        if (!source || source.relationship || source.query.dataset_id === item.query.dataset_id) return { ...item, relationship: null };
        return item;
      }) }));
      return { past: [...before.past.slice(-49), before.draft], draft: { ...next, pages }, future: [] };
    });
  }

  function undo() {
    if (!canEdit) return;
    setHistory((before) => {
      if (!before.past.length) return before;
      return { past: before.past.slice(0, -1), draft: before.past[before.past.length - 1], future: [before.draft, ...before.future] };
    });
    setEpoch((value) => value + 1);
  }

  function redo() {
    if (!canEdit) return;
    setHistory((before) => {
      if (!before.future.length) return before;
      return { past: [...before.past, before.draft], draft: before.future[0], future: before.future.slice(1) };
    });
    setEpoch((value) => value + 1);
  }

  function editCharts(change: (items: Visualization[]) => Visualization[]) {
    edit((analysis) => ({ ...analysis, pages: analysis.pages.map((item) =>
      item.id === page.id ? { ...item, visualizations: change(item.visualizations) } : item) }));
  }

  function editChart(chart: Visualization) {
    editCharts((items) => items.map((item) => item.id === chart.id ? chart : item));
  }

  function reset(newDraft: AnalysisSpec, record?: AnalysisDocument) {
    deletePageDialog.current?.close();
    setHistory(resetHistory(newDraft));
    setCurrent(record);
    setSharing(false);
    setPageId("");
    setChartId("");
    setPreviewRevision("");
    resetMarkRequests();
    setMarks({});
    setMarkScheme("Default");
    setMarkSchemes(["Default"]);
    setEpoch((value) => value + 1);
  }

  function updateList(record: AnalysisDocument) {
    setDocuments((items) => [
      ...items.filter((item) => item.id !== record.id),
      { id: record.id, revision: record.revision, title: record.analysis.title },
    ]);
  }

  async function persist(duplicate = false) {
    if (duplicate ? !canExport || !canEdit : !canEdit) return;
    setBusy(true);
    setError("");
    try {
      if (duplicate && current) await exportDocument(token, current.id);
      const spec = duplicate ? { ...draft, title: "Copy of " + draft.title.slice(0, 110) } : draft;
      const record = await saveDocument(token, spec, duplicate ? undefined : current);
      updateList(record);
      if (duplicate) reset(record.analysis, record);
      else setCurrent(record);
      setInfo(`Saved revision ${record.revision}`);
    } catch (failure) {
      setError((failure as Error).message);
    } finally {
      setBusy(false);
    }
  }

  async function open(id: string) {
    if (!id) return;
    pending.current?.abort();
    const controller = new AbortController();
    pending.current = controller;
    setBusy(true);
    setError("");
    try {
      const document = await loadDocument(token, id, controller.signal);
      if (controller.signal.aborted) return;
      reset(document.analysis, document);
      updateList(document);
      setInfo(`Opened revision ${document.revision}`);
    } catch (failure) {
      if (!controller.signal.aborted) setError((failure as Error).message);
    } finally {
      if (!controller.signal.aborted) setBusy(false);
    }
  }

  async function restoreRevision() {
    if (!current || !previewRevision) return;
    pending.current?.abort();
    const controller = new AbortController();
    pending.current = controller;
    setBusy(true);
    setError("");
    try {
      const version = await getRevision(token, current.id, Number(previewRevision), controller.signal);
      if (controller.signal.aborted) return;
      if (!version.access.can_edit) {
        setError("This revision contains locked data.");
        return;
      }
      edit(() => version.analysis);
      setEpoch((value) => value + 1);
      setInfo(`Loaded revision ${version.revision} as a draft`);
    } catch (failure) {
      if (!controller.signal.aborted) setError((failure as Error).message);
    } finally {
      if (!controller.signal.aborted) setBusy(false);
    }
  }

  function parseProperty(kind: Kind, raw: string): Cell {
    if (!raw.trim()) return null;
    if (kind === "number" || kind === "integer") {
      const number = Number(raw);
      if (!Number.isFinite(number) || (kind === "integer" && !Number.isSafeInteger(number))) {
        throw new Error("Enter a value matching the property column type.");
      }
      return number;
    }
    if (kind === "boolean") {
      if (raw !== "true" && raw !== "false") throw new Error("Enter true or false.");
      return raw === "true";
    }
    if (kind === "date" && !/^\d{4}-\d{2}-\d{2}$/.test(raw)) throw new Error("Enter a date as YYYY-MM-DD.");
    return raw;
  }

  function setProperty(update: boolean, raw = propertyValue) {
    if (!dataset || !active) return;
    const existing = update ? boundProperty : undefined;
    const column = dataset.columns.find((item) => item.id === (existing?.column ?? propertyColumn));
    if (!column || (!existing && !propertyName.trim())) return;
    try {
      const value = parseProperty(column.kind, raw);
      const property = existing ? { ...existing, value } : {
        id: crypto.randomUUID(), title: propertyName.trim(), dataset_id: dataset.id, column: column.id, value,
      };
      edit((analysis) => ({ ...analysis, properties: [
        ...(analysis.properties ?? []).filter((item) => item.id !== property.id), property,
      ] }));
      setError("");
      setPropertyName("");
      setPropertyValue("");
    } catch (failure) {
      setError((failure as Error).message);
    }
  }

  async function importDocument(event: ChangeEvent<HTMLInputElement>) {
    const file = event.target.files?.[0];
    event.target.value = "";
    if (!file) return;
    setBusy(true);
    setError("");
    try {
      if (file.size > 2 * 1024 * 1024) throw new Error("Analysis JSON exceeds 2 MiB.");
      const spec = JSON.parse(await file.text()) as AnalysisSpec;
      const document = await saveDocument(token, spec);
      reset(document.analysis, document);
      updateList(document);
      setInfo("Imported analysis");
    } catch (failure) {
      setError((failure as Error).message);
    } finally {
      setBusy(false);
    }
  }

  function replaceSource(next: Dataset) {
    if (!active) return;
    const replacement = createChart(next);
    editChart({ ...replacement, id: active.id, title: active.title, span: active.span, height: active.height });
    setEpoch((value) => value + 1);
  }

  async function convertColumn() {
    if (!dataset || !typeColumn) return;
    setBusy(true);
    setError("");
    try {
      const next = await editColumnType(token, dataset.id, typeColumn, columnKind);
      onUpload(next);
      replaceSource(next);
      setTypeColumn("");
      setInfo(`Registered ${next.title}`);
    } catch (failure) {
      setError((failure as Error).message);
    } finally {
      setBusy(false);
    }
  }

  function refreshSource(next: Dataset, chart: Visualization) {
    const scheme = schemes.find((item) => item.id === chart.filter_scheme_id);
    const property = properties.find((item) => item.id === chart.property_id);
    const updatedScheme = scheme && { ...scheme, id: crypto.randomUUID(), dataset_id: next.id };
    const updatedProperty = property && { ...property, id: crypto.randomUUID(), dataset_id: next.id };
    if ((updatedScheme && schemes.length >= 20) || (updatedProperty && properties.length >= 20)) {
      setError("Free a filter scheme or property slot before refreshing.");
      return;
    }
    edit((analysis) => ({ ...analysis,
      filter_schemes: updatedScheme ? [...schemes, updatedScheme] : schemes,
      properties: updatedProperty ? [...properties, updatedProperty] : properties,
      pages: analysis.pages.map((item) => ({ ...item, visualizations: item.visualizations.map((entry) =>
        entry.id === chart.id ? { ...entry, filter_scheme_id: updatedScheme?.id ?? null, property_id: updatedProperty?.id ?? null,
          query: { ...entry.query, dataset_id: next.id } } : entry) })),
    }));
    setEpoch((value) => value + 1);
  }

  async function adoptRefresh(id: string) {
    if (!active) return;
    setBusy(true);
    setError("");
    try {
      const available = await getDatasets(token, new AbortController().signal);
      const next = available.find((entry) => entry.id === id);
      if (!next) throw new Error("Latest snapshot is unavailable.");
      onUpload(next);
      refreshSource(next, active);
      setInfo(`Opened ${next.title}`);
    } catch (failure) {
      setError((failure as Error).message);
    } finally {
      setBusy(false);
    }
  }

  async function importData(event: ChangeEvent<HTMLInputElement>, replace = false, refresh = false) {
    const file = event.target.files?.[0];
    event.target.value = "";
    if (!file) return;
    setBusy(true);
    setError("");
    try {
      if (refresh && !active) return;
      const uploaded = await uploadDataset(token, file, refresh ? active?.query.dataset_id : undefined);
      onUpload(uploaded);
      const chart = createChart(uploaded);
      if (refresh && active) {
        refreshSource(uploaded, active);
      } else if (replace && active) {
        replaceSource(uploaded);
      } else if (page.visualizations.length < 20) {
        editCharts((items) => [...items, chart]);
        setChartId(chart.id);
      }
      setInfo(`Registered ${uploaded.title}`);
    } catch (failure) {
      setError((failure as Error).message);
    } finally {
      setBusy(false);
      if (refresh) setRefreshSequence((value) => value + 1);
    }
  }

  function move(id: string, target: number) {
    const index = page.visualizations.findIndex((item) => item.id === id);
    if (target < 0 || target >= page.visualizations.length || index < 0 || index === target) return;
    editCharts((items) => {
      const next = [...items];
      next.splice(target, 0, next.splice(index, 1)[0]);
      return next;
    });
  }

  function effectiveQuery(chart: Visualization) {
    const data = datasets.find((item) => item.id === chart.query.dataset_id);
    const columns = data ? calculatedColumns(data.columns, chart.query) : [];
    const scheme = schemes.find((item) => item.id === chart.filter_scheme_id);
    const prop = properties.find((item) => item.id === chart.property_id);
    const filters: Filter[] = [...chart.query.filters, ...(scheme?.filters ?? [])];
    if (prop) filters.push({ column: prop.column, operator: prop.value === null ? "is_null" : "eq", value: prop.value });
    let groupBy = chart.query.group_by;
    if (groupBy && chart.drill?.active) {
      const levels = [groupBy, chart.drill.next_column, ...(chart.drill.additional_levels ?? [])];
      const path = [chart.drill.group, ...(chart.drill.subsequent_groups ?? [])];
      path.forEach((raw, index) => {
        const level = levels[index];
        const kind = columns.find((column) => column.id === level)?.kind;
        const value = typeof raw === "string" && (kind === "integer" || kind === "number") ? Number(raw) : raw;
        filters.push({ column: level, operator: value === null ? "is_null" : "eq", value });
      });
      groupBy = levels[path.length];
    }
    return { ...chart.query, group_by: groupBy, filters };
  }

  function relationScopes(chart: Visualization) {
    const relationship = chart.relationship;
    const source = allCharts.find((item) => item.id === relationship?.source_visualization);
    if (!source || !relationship) return {};
    const upstream = effectiveQuery(source);
    const marked = marks[markScheme]?.[source.query.dataset_id];
    const scope: RelatedScope = { source_dataset: upstream.dataset_id, source_column: relationship.source_column,
      target_column: relationship.target_column, filters: upstream.filters, calculations: upstream.calculations };
    const selection = marked?.rows.length ? { revision: marked.revision, rows: marked.rows.map((row) => row.id) } : undefined;
    return {
      filterScope: upstream.filters.length || marked?.limited ? { ...scope, selection: marked?.limited ? selection : undefined } : undefined,
      highlightScope: selection ? { ...scope, selection } : undefined,
    };
  }

  async function exportAnalysis() {
    try {
      if (current) {
        const saved = await exportDocument(token, current.id);
        download(current.access.role === "owner" ? draft : saved);
      } else download(draft);
    } catch (failure) {
      setError((failure as Error).message);
    }
  }

  return <div ref={editor} className="workspace-editor" onKeyDown={(event) => {
    if (!(event.ctrlKey || event.metaKey) || event.key.toLowerCase() !== "z" ||
        (event.target as HTMLElement).matches("input,textarea,[contenteditable]")) return;
    event.preventDefault();
    if (event.shiftKey) redo(); else undo();
  }}>
    <div className="workspace-toolbar">
      <div className="workspace-tool-group" role="group" aria-label="Analysis tools">
        <label>Analysis title<input value={draft.title} maxLength={120} readOnly={!canEdit}
          onChange={(event) => edit((analysis) => ({ ...analysis, title: event.target.value }))} /></label>
        <label>Open analysis<select value={current?.id ?? ""} disabled={busy || !capabilities.documents} onChange={(event) => void open(event.target.value)}>
          <option value="">Choose a saved analysis</option>
          {documents.map((document) => <option key={document.id} value={document.id}>{document.title}</option>)}
        </select></label>
        <button type="button" disabled={busy} onClick={() => { reset(newAnalysis(datasets[0])); setInfo(""); }}>New analysis</button>
        {capabilities.example && <button type="button" disabled={busy} onClick={() => {
          setBusy(true);
          setError("");
          void getExample(token).then((example) => { reset(example); setInfo("Loaded example analysis"); })
            .catch((failure: Error) => setError(failure.message)).finally(() => setBusy(false));
        }}>Load example workspace</button>}
        <button type="button" data-tone="primary" disabled={busy || !capabilities.documents || !canEdit || !draft.title.trim()} onClick={() => void persist()}>Save analysis</button>
        <button type="button" disabled={busy || !capabilities.documents || !canEdit || !canExport || !draft.title.trim()} onClick={() => void persist(true)}>Duplicate analysis</button>
        <button type="button" disabled={!canExport} onClick={() => void exportAnalysis()}>Export JSON</button>
        {current?.access.role === "owner" && <button type="button" aria-expanded={sharing}
          onClick={() => setSharing(!sharing)}>Share analysis</button>}
        {canEdit && current && revisions.length > 1 && <>
          <label>Version history<select value={previewRevision} onChange={(event) => setPreviewRevision(event.target.value)}>
            <option value="">Choose a previous revision</option>
            {revisions.filter((revision) => revision !== current.revision).map((revision) =>
              <option key={revision} value={revision}>Revision {revision}</option>)}
          </select></label>
          <button type="button" disabled={busy || !previewRevision} onClick={() => void restoreRevision()}>Restore as draft</button>
        </>}
        <label>Import analysis JSON<input type="file" accept=".json" disabled={busy || !capabilities.documents} onChange={importDocument} /></label>
      </div>
      {capabilities.uploads && <div className="workspace-tool-group workspace-upload-tools" role="group" aria-label="Data tools">
        <label>Upload dataset<input type="file" accept=".csv,.tsv,.parquet" disabled={busy || !canEdit}
          onChange={(event) => void importData(event)} /></label>
        <label>Replace active data source<input type="file" accept=".csv,.tsv,.parquet" disabled={busy || !active || !canEdit}
          onChange={(event) => void importData(event, true)} /></label>
        {dataset?.type_editable && <label>Refresh active file source<input type="file" accept=".csv,.tsv,.parquet"
          disabled={busy || !canEdit} onChange={(event) => void importData(event, false, true)} /></label>}
      </div>}
      <div className="workspace-tool-group" role="group" aria-label="Selection and view tools">
        <label>Marking scheme
          <select aria-label="Marking scheme" value={markScheme} onChange={(event) => { resetMarkRequests(); setMarkScheme(event.target.value); }}>
            {markSchemes.map((scheme) => <option key={scheme}>{scheme}</option>)}
          </select>
        </label>
        <label>New marking name<input value={markName} maxLength={60} onChange={(event) => setMarkName(event.target.value)} /></label>
        <button type="button" disabled={!markName.trim() || markSchemes.includes(markName.trim()) || markSchemes.length >= 10}
          onClick={() => {
            resetMarkRequests();
            setMarkSchemes([...markSchemes, markName.trim()]);
            setMarkScheme(markName.trim());
            setMarkName("");
          }}>Add marking scheme</button>
        <button type="button" data-tone="primary" disabled={!canEdit || !datasets.length || page.visualizations.length >= 20} onClick={() => {
          const next = createChart(dataset ?? datasets[0]);
          editCharts((items) => [...items, next]);
          setChartId(next.id);
        }}>Add visualization</button>
        <button type="button" disabled={!past.length} onClick={undo}>Undo</button>
        <button type="button" disabled={!future.length} onClick={redo}>Redo</button>
        <button type="button" onClick={() => setShowData(!showData)}>{showData ? "Hide data panel" : "Show data panel"}</button>
        <button type="button" onClick={() => setShowProperties(!showProperties)}>{showProperties ? "Hide properties" : "Show properties"}</button>
        <button type="button" onClick={() => {
          const toggle = document.fullscreenElement ? document.exitFullscreen() : editor.current?.requestFullscreen();
          void toggle?.catch(() => setError("Fullscreen is unavailable."));
        }}>Toggle fullscreen</button>
      </div>
    </div>
    {sharing && current?.access.role === "owner" && <SharingPanel key={current.id} token={token} id={current.id} />}
    {(info || titleDirty) && <p>{info}{titleDirty && " · Unsaved changes"}</p>}
    {error && <p role="alert">{error}</p>}
    <div ref={analysisBody} className="analysis-layout" data-sidebars={`${Boolean(showData && canEdit && dataset)}-${Boolean(showProperties && canEdit && dataset)}`}
      style={{ "--properties-width": `${propertiesWidth}px` } as CSSProperties}>
      {showData && canEdit && active && dataset && <aside aria-label="Data and filters" className="data-pane">
        <label className="dataset-picker">Data source
          <select aria-label="Data source" value={dataset.id} onChange={(event) => {
            const next = datasets.find((item) => item.id === event.target.value);
            if (!next) return;
            replaceSource(next);
            setTypeColumn("");
          }}>{datasets.map((item) => <option key={item.id} value={item.id}>{item.title}</option>)}</select>
        </label>
        <DatasetFreshness key={`freshness:${dataset.id}`} dataset={dataset} token={token} refreshSequence={refreshSequence} busy={busy}
          adoptLatest={(id) => void adoptRefresh(id)} />
        {capabilities.data_functions && (dataset.type_editable || capabilities.example) && <DataFunctions key={`functions:${active.id}:${dataset.id}`}
          token={token} dataset={dataset} filters={effectiveQuery(active).filters} onRegister={onUpload}
          canAdd={page.visualizations.length < 20} onAdd={(next) => {
            const chart = createChart(next);
            editCharts((items) => [...items, chart]);
            setChartId(chart.id);
          }} />}
        <DataCanvas key={dataset.id} dataset={dataset} datasets={datasets} token={token} onRegister={onUpload} />
        {dataset.type_editable && <details className="scheme-controls">
          <summary>Column data type</summary>
          <label>Column to convert<select value={typeColumn} onChange={(event) => setTypeColumn(event.target.value)}>
            <option value="">Choose a column</option>
            {dataset.columns.map((column) => <option key={column.id} value={column.id}>{column.id} ({column.kind})</option>)}
          </select></label>
          <label>Convert to<select value={columnKind} onChange={(event) => setColumnKind(event.target.value as Kind)}>
            {["text", "integer", "number", "date", "boolean"].map((kind) => <option key={kind}>{kind}</option>)}
          </select></label>
          <button type="button" disabled={!typeColumn || busy} onClick={() => void convertColumn()}>Convert column</button>
        </details>}
        <div className="scheme-controls">
          <label>Filtering scheme
            <select value={active.filter_scheme_id ?? ""} onChange={(event) =>
              editChart({ ...active, filter_scheme_id: event.target.value || null })}>
              <option value="">No shared filtering</option>
              {availableSchemes.map((scheme) => <option key={scheme.id} value={scheme.id}>{scheme.title}</option>)}
            </select>
          </label>
          <label>New scheme name<input value={schemeName} maxLength={120} onChange={(event) => setSchemeName(event.target.value)} /></label>
          <button type="button" disabled={localCalculatedFilters || !schemeName.trim() || !active.query.filters.length || schemes.length >= 20}
            onClick={() => {
              edit((analysis) => ({ ...analysis, filter_schemes: [...schemes, {
                id: crypto.randomUUID(), title: schemeName.trim(), dataset_id: dataset.id, filters: active.query.filters,
              }] }));
              setSchemeName("");
            }}>Save filters as scheme</button>
          {localCalculatedFilters && <p>Calculated filters apply to this visualization.</p>}
        </div>
        <details className="scheme-controls">
          <summary>Document properties</summary>
          <label>Bind property<select value={active.property_id ?? ""} onChange={(event) =>
            editChart({ ...active, property_id: event.target.value || null })}>
            <option value="">No bound property</option>
            {availableProperties.map((item) => <option key={item.id} value={item.id}>{item.title}</option>)}
          </select></label>
          {boundProperty && <form key={boundProperty.id + JSON.stringify(boundProperty.value)} onSubmit={(event) => {
            event.preventDefault();
            const value = new FormData(event.currentTarget).get("value");
            if (typeof value === "string") setProperty(true, value);
          }}>
            <label>Bound property value<input name="value" maxLength={512} defaultValue={boundProperty.value === null ? "" : String(boundProperty.value)} /></label>
            <button type="submit">Apply property value</button>
          </form>}
          <label>Property name<input value={propertyName} maxLength={120} onChange={(event) => setPropertyName(event.target.value)} /></label>
          <label>Property column<select value={propertyColumn} onChange={(event) => setPropertyColumn(event.target.value)}>
            <option value="">Choose a column</option>
            {dataset.columns.map((column) => <option key={column.id}>{column.id}</option>)}
          </select></label>
          <label>Property value<input value={propertyValue} maxLength={512} onChange={(event) => setPropertyValue(event.target.value)} /></label>
          <button type="button" disabled={!propertyName.trim() || !propertyColumn || properties.length >= 20}
            onClick={() => setProperty(false)}>Add document property</button>
        </details>
        <FilterProperties key={`${active.id}:${epoch}`} columns={calculatedColumns(dataset.columns, active.query)} chart={active} token={token} documentId={current?.id} change={editChart} />
      </aside>}
      <div className="visualization-grid">
        {!page.visualizations.length && !lockedPositions.size && <p>{canEdit ? "Add a visualization to this page." : "This page has no visualizations."}</p>}
        {page.visualizations.map((chart, index) => {
          const data = datasets.find((item) => item.id === chart.query.dataset_id);
          const columns = data ? calculatedColumns(data.columns, chart.query) : [];
          const { filterScope, highlightScope } = relationScopes(chart);
          const displayChart = { ...chart, query: { ...effectiveQuery(chart), related_scope: filterScope } };
          const position = visiblePositions[index];
          const previous = index > 0 ? visiblePositions[index - 1] : -1;
          return <Fragment key={chart.id}>
            {Array.from(lockedPositions).filter((slot) => slot > previous && slot < position).map(lockedWidget)}
            <article data-span={chart.span} data-active={chart.id === active?.id}
            style={{ "--visualization-height": `${chart.height ?? 270}px` } as CSSProperties}
            onDragOver={(event) => {
              if (event.dataTransfer.types.includes(VISUALIZATION_DRAG)) {
                event.preventDefault();
                event.dataTransfer.dropEffect = "move";
              }
            }} onDrop={(event) => {
              const id = event.dataTransfer.getData(VISUALIZATION_DRAG);
              if (!id) return;
              event.preventDefault();
              move(id, index);
            }}>
            <div className="chart-toolbar" onContextMenu={(event) => {
              const menu = event.currentTarget.querySelector("details");
              if (menu) { event.preventDefault(); menu.open = true; menu.querySelector("summary")?.focus(); }
            }}>
              <button type="button" draggable={canEdit} onDragStart={(event) => {
                event.dataTransfer.effectAllowed = "move";
                event.dataTransfer.setData(VISUALIZATION_DRAG, chart.id);
              }} onClick={() => setChartId(chart.id)}
                aria-pressed={chart.id === active?.id}>{canEdit ? "Edit" : "View"} {chart.title || "visualization"}</button>
              {canEdit && chart.id === active?.id && <label>Visualization title<input value={chart.title} maxLength={120}
                onChange={(event) => editChart({ ...chart, title: event.target.value })} /></label>}
              {canEdit && <details>
                <summary>Visualization actions</summary>
                <div>
                  <button type="button" disabled={index === 0} onClick={() => move(chart.id, index - 1)}>Move earlier</button>
                  <button type="button" disabled={index === page.visualizations.length - 1} onClick={() => move(chart.id, index + 1)}>Move later</button>
                  <button type="button" onClick={() => editChart({ ...chart, span: chart.span === 2 ? 1 : 2 })}>Toggle width</button>
                  <label>Chart height<input type="range" min="180" max="500" step="10" value={chart.height ?? 270}
                    onChange={(event) => editChart({ ...chart, height: Number(event.target.value) })} /></label>
                  <button type="button" disabled={page.visualizations.length >= 20} onClick={() => {
                    const copy = { ...chart, id: crypto.randomUUID(), title: "Copy of " + chart.title.slice(0, 110) };
                    editCharts((items) => [...items, copy]); setChartId(copy.id);
                  }}>Duplicate visualization</button>
                  <button type="button" onClick={() => editCharts((items) => items.filter((item) => item.id !== chart.id))}>Delete visualization</button>
                </div>
              </details>}
            </div>
            {data && canEdit && chart.id === active?.id && chart.kind !== "rows" && !chart.query.distribution && <div className="chart-axes">
              <label>Chart X axis<select value={chart.query.group_by ?? ""} onChange={(event) => {
                const group = event.target.value || null;
                const twoGroups = twoDimensions(chart.kind);
                const split = twoGroups && chart.query.split_by === group
                  ? columns.find((column) => column.id !== group)?.id
                  : !group || chart.query.split_by === group ? null : chart.query.split_by;
                editChart({ ...chart, drill: null, query: { ...chart.query, group_by: group, split_by: split,
                  shape_by: !group || chart.query.shape_by === group || chart.query.shape_by === split ? null : chart.query.shape_by } });
              }}>
                {!twoDimensions(chart.kind) && chart.kind !== "combo" && <option value="">Entire dataset</option>}
                {columns.map((column) => <option key={column.id}>{column.id}</option>)}
              </select></label>
              {!chart.query.expression && chart.query.aggregation !== "count_rows" && <label>Chart Y axis
                <select value={chart.query.measure ?? ""} onChange={(event) =>
                  editChart({ ...chart, query: { ...chart.query, measure: event.target.value } })}>
                  {columns.filter((column) => !["sum", "avg"].includes(chart.query.aggregation)
                    || ["integer", "number"].includes(column.kind)).map((column) =>
                    <option key={column.id}>{column.id}</option>)}
                </select>
              </label>}
            </div>}
            {data ? <VisualizationPanel key={`${data.id}:${epoch}:${chart.kind}`} dataset={data} chart={displayChart} token={token} documentId={current?.id} canExport={canExport} relatedHighlight={highlightScope}
              marks={marks[markScheme]?.[data.id]} run={runs[chart.id] ?? 0}
              beginMark={() => {
                const key = JSON.stringify([markScheme, data.id]);
                requests.current.get(key)?.abort();
                const controller = new AbortController();
                requests.current.set(key, controller);
                return controller;
              }}
              cancelMark={() => requests.current.get(JSON.stringify([markScheme, data.id]))?.abort()}
              onDrill={canEdit && chart.drill && (!chart.drill.active ||
                (chart.drill.subsequent_groups?.length ?? 0) < (chart.drill.additional_levels?.length ?? 0)) ? (group) => {
                const drill = chart.drill!;
                editChart({ ...chart, drill: drill.active ?
                  { ...drill, subsequent_groups: [...(drill.subsequent_groups ?? []), group] } : { ...drill, active: true, group } });
              } : undefined}
              changeMarks={(change) => setMarks((values) => ({ ...values, [markScheme]: {
                ...values[markScheme], [data.id]: change(values[markScheme]?.[data.id]),
              } }))} />
              : <p role="alert">This visualization's dataset is unavailable.</p>}
          </article></Fragment>;
        })}
        {Array.from(lockedPositions).filter((slot) => slot > (visiblePositions.at(-1) ?? -1)).map(lockedWidget)}
        <TextWidgets widgets={page.text_widgets ?? []} readOnly={!canEdit}
          change={(widgets) => edit((analysis) => ({ ...analysis, pages: analysis.pages.map((item) =>
            item.id === page.id ? { ...item, text_widgets: widgets } : item) }))} />
      </div>
      {showProperties && canEdit && active && dataset && <div className="properties-pane">
        <label>Properties width<input type="range" min="170" max="300" step="10" value={propertiesWidth}
          onChange={(event) => {
            const width = Number(event.target.value);
            setPropertiesWidth(width);
            try { localStorage.setItem("was.properties.width", String(width)); } catch { /* Browser storage may be disabled. */ }
          }} /></label>
        <QueryProperties key={`${active.id}:${epoch}`} columns={dataset.columns} chart={active} charts={allCharts} token={token}
          change={editChart} run={() => setRuns((values) => ({ ...values, [active.id]: (values[active.id] ?? 0) + 1 }))} />
        <RelationshipEditor key={`relation:${active.id}:${epoch}`} chart={active} charts={allCharts} datasets={datasets} change={editChart} />
      </div>}
    </div>
    <div className="workspace-bottom">
      <nav aria-label="Analysis pages" className="workspace-tabs">
        <div className="workspace-page-tabs" role="group" aria-label="Page tabs">
          {draft.pages.map((item) => <button type="button" key={item.id} aria-current={item.id === page.id ? "page" : undefined}
            onClick={() => { setPageId(item.id); setChartId(""); }}>{item.title || "Untitled page"}</button>)}
        </div>
        {canEdit && <div className="workspace-page-actions" role="group" aria-label="Manage pages">
          <button type="button" disabled={draft.pages.length >= 20} onClick={() => {
            const next = { id: crypto.randomUUID(), title: `Page ${draft.pages.length + 1}`, visualizations: [] };
            edit((analysis) => ({ ...analysis, pages: [...analysis.pages, next] }));
            setPageId(next.id);
          }}>Add page</button>
          <label>Page name<input value={page.title} maxLength={120} onChange={(event) =>
            edit((analysis) => ({ ...analysis, pages: analysis.pages.map((item) =>
              item.id === page.id ? { ...item, title: event.target.value } : item) }))} /></label>
          <button type="button" data-tone="danger" disabled={busy || draft.pages.length < 2} onClick={() => {
            setPageToDelete(page.id);
            deletePageDialog.current?.showModal();
          }}>Delete page</button>
        </div>}
      </nav>
      <footer className="workspace-status">
        <span>{draft.pages.length} pages · {page.visualizations.length} visualizations · {markScheme}</span>
        <span>{current ? `Revision ${current.revision} · ${current.access.role}` : "New document"}</span>
      </footer>
    </div>
    <dialog ref={deletePageDialog} className="workspace-dialog" aria-labelledby={deletePageTitle}
      onClose={() => setPageToDelete(undefined)}>
      <h2 id={deletePageTitle}>Delete page?</h2>
      <p>Remove <strong>{draft.pages.find((item) => item.id === pageToDelete)?.title || "Untitled page"}</strong> from this draft?
        You can undo this change before saving.</p>
      <div className="workspace-dialog-actions">
        <button type="button" onClick={() => deletePageDialog.current?.close()}>Cancel</button>
        <button type="button" data-tone="danger" disabled={busy || !canEdit || draft.pages.length < 2 ||
          !draft.pages.some((item) => item.id === pageToDelete)} onClick={() => {
          deletePageDialog.current?.close();
          edit((analysis) => ({ ...analysis, pages: analysis.pages.filter((item) => item.id !== pageToDelete) }));
          setPageId("");
          setChartId("");
        }}>Delete page</button>
      </div>
    </dialog>
  </div>;
}
