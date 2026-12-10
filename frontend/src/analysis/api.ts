export type Kind = "text" | "integer" | "number" | "date" | "boolean";
export type Column = { id: string; kind: Kind };
export type Dataset = { id: string; title: string; columns: Column[]; marking_available: boolean; type_editable?: boolean; published_at?: string | null; source_as_of?: string | null; lineage?: { operation: string; inputs: string[]; function_id?: string; function_version?: string } | null };
export type Cell = string | number | boolean | null;
export type Aggregation = "count_rows" | "count" | "distinct_count" | "sum" | "avg" | "min" | "max";
export type Filter = { column: string; operator: "eq" | "gte" | "lte" | "is_null" | "in" | "contains"; value: Cell; values?: Exclude<Cell, null>[] };
export type Selection = { revision: string; rows: number[] };
export type RelatedScope = { source_dataset: string; source_column: string; target_column: string; filters: Filter[];
  calculations?: Calculation[]; selection?: Selection };
export type DataRelationship = { source_visualization: string; source_column: string; target_column: string };
export type TextWidget = { id: string; title: string; body: string };
export type Calculation = { name: string; formula: string; kind?: Kind | null };
export type QuerySpec = {
  dataset_id: string;
  group_by: string | null;
  split_by?: string | null;
  shape_by?: string | null;
  size_by?: string | null;
  aggregation: Aggregation;
  measure: string | null;
  calculations?: Calculation[];
  expression?: string | null;
  distribution?: "histogram" | "boxplot" | null;
  bins?: number;
  pivot_totals?: boolean;
  comparison_measure?: string | null;
  related_scope?: RelatedScope;
  filters: Filter[];
  limit: number;
  selection?: Selection;
  sort?: "group_asc" | "group_desc" | "value_asc" | "value_desc";
};
export type ResultRow = { group: Cell; value: Cell; split?: Cell; shape?: Cell; size?: string | number | null; row_count: number; comparison?: Cell; upper?: number; bin_index?: number; box?: number[]; outliers?: number };
export type QueryResult = {
  rows: ResultRow[];
  truncated: boolean;
  cache: "hit" | "miss" | "joined" | "bypass";
  source_revision?: string;
  totals?: { rows: ResultRow[]; columns: ResultRow[]; grand: ResultRow | null; truncated: boolean };
};
export type SourceRow = { id: number; values: Record<string, Cell> };
export type RowResult = { revision: string; rows: SourceRow[]; truncated: boolean };

export type ChartKind = "bar" | "stacked" | "line" | "scatter" | "pie" | "donut" | "kpi" | "table" | "rows" | "pivot" | "histogram" | "boxplot" | "heatmap" | "treemap" | "trellis" | "combo";
export type ChartDisplay = { legend: boolean; labels: boolean; null_display: "label" | "blank";
  scale: "linear" | "log"; minimum: number | null; maximum: number | null };
export const defaultDisplay: ChartDisplay = {
  legend: true, labels: false, null_display: "label", scale: "linear", minimum: null, maximum: null,
};
export type DrillSpec = { next_column: string; active: boolean; group: Cell; additional_levels?: string[]; subsequent_groups?: Cell[] };
export type FormatRule = { operator: "gte" | "lte" | "eq"; value: number; tone: "amber" | "green" | "blue" };
export type Visualization = { id: string; title: string; kind: ChartKind; query: QuerySpec; span: 1 | 2; height?: number; display?: ChartDisplay; filter_scheme_id?: string | null; property_id?: string | null; drill?: DrillSpec | null; emphasis_threshold?: number | null; format_rules?: FormatRule[]; relationship?: DataRelationship | null };
export type AnalysisPage = { id: string; title: string; visualizations: Visualization[]; text_widgets?: TextWidget[] };
export type FilterScheme = { id: string; title: string; dataset_id: string; filters: Filter[] };
export type DocumentProperty = { id: string; title: string; dataset_id: string; column: string; value: Cell };
export type AnalysisSpec = { schema_version: 1; title: string; pages: AnalysisPage[]; filter_schemes?: FilterScheme[]; properties?: DocumentProperty[] };
export type DocumentAccess = { role: "owner" | "editor" | "viewer"; can_edit: boolean; can_export: boolean };
export type LockedVisualization = { page_id: string; position: number };
export type AnalysisDocument = { id: string; revision: number; analysis: AnalysisSpec; access: DocumentAccess; locked: LockedVisualization[] };
export type Share = { kind: "user" | "group"; target: string; role: "viewer" | "editor"; allow_export: boolean };
export type ExpressionAdvice = { kind: Kind | null; error: string | null; line: number | null; column: number | null; columns: string[]; functions: string[] };
export class ApiError extends Error {
  constructor(readonly status: number, message: string) { super(message); }
}
export type AnalysisSummary = { id: string; title: string; revision: number };

export async function request<Result>(path: string, token: string, options: RequestInit = {}) {
  const headers = new Headers(options.headers);
  if (token) headers.set("Authorization", `Bearer ${token}`);
  if (typeof options.body === "string") headers.set("Content-Type", "application/json");
  const response = await fetch(path, { ...options, headers });
  if (!response.ok) {
    const messages: Record<number, string> = {
      401: "Authentication required.",
      403: "This document action is not permitted.",
      404: "This document or dataset is unavailable.",
      412: "This document changed on the server. Open the latest revision before saving.",
      413: "The uploaded file is too large.",
      422: "Check the selected fields and filter value.",
      503: "The requested service is unavailable. Retry the request.",
    };
    const body = await response.json().catch(() => null);
    const detail = typeof body?.detail === "string" ? body.detail : null;
    throw new ApiError(response.status, response.status === 422 && detail ? detail : messages[response.status] ?? "The request could not be completed.");
  }
  return (response.status === 204 ? undefined : await response.json()) as Result;
}

export type Capabilities = { uploads: boolean; example: boolean; documents: boolean; data_functions?: boolean };
export const getCapabilities = (token: string, signal: AbortSignal) =>
  request<Capabilities>("/api/v1/capabilities", token, { signal });
export const getExample = (token: string) => request<AnalysisSpec>("/api/v1/example", token);

export const getDatasets = (token: string, signal: AbortSignal) =>
  request<Dataset[]>("/api/v1/datasets", token, { signal });

const queryWaiters: (() => void)[] = [];
let runningQueries = 0;

async function queryRequest<Result>(path: string, token: string, signal: AbortSignal, body: unknown, documentId?: string) {
  if (runningQueries >= 2) {
    await new Promise<void>((resolve, reject) => {
      function start() {
        signal.removeEventListener("abort", abort);
        resolve();
      }
      function abort() {
        const index = queryWaiters.indexOf(start);
        if (index >= 0) queryWaiters.splice(index, 1);
        reject(signal.reason);
      }
      if (signal.aborted) return reject(signal.reason);
      signal.addEventListener("abort", abort, { once: true });
      queryWaiters.push(start);
    });
  } else {
    runningQueries++;
  }
  try {
    return await request<Result>(path, token, { signal, method: "POST", body: JSON.stringify(body), headers: documentId ? { "X-Analysis-Document": documentId } : {} });
  } finally {
    const next = queryWaiters.shift();
    if (next) next();
    else runningQueries--;
  }
}

export const getResults = (token: string, signal: AbortSignal, query: QuerySpec, documentId?: string) =>
  queryRequest<QueryResult>("/api/v1/query", token, signal, query, documentId);

export const getRows = (token: string, signal: AbortSignal, query: QuerySpec, params: {
  group_selected?: boolean; histogram_bin?: number; expected_revision?: string; group?: Cell; split?: Cell; shape?: Cell; offset?: number; limit?: number;
}, documentId?: string) => queryRequest<RowResult>("/api/v1/rows", token, signal, { query, ...params }, documentId);

export const listDocuments = (token: string, signal?: AbortSignal) =>
  request<AnalysisSummary[]>("/api/v1/documents", token, { signal });

export const loadDocument = (token: string, id: string, signal: AbortSignal) =>
  request<AnalysisDocument>(`/api/v1/documents/${encodeURIComponent(id)}`, token, { signal });

export const listRevisions = (token: string, id: string, signal: AbortSignal) =>
  request<number[]>(`/api/v1/documents/${encodeURIComponent(id)}/revisions`, token, { signal });

export const getRevision = (token: string, id: string, revision: number, signal: AbortSignal) =>
  request<AnalysisDocument>(`/api/v1/documents/${encodeURIComponent(id)}/revisions/${revision}`, token, { signal });

export const saveDocument = (token: string, analysis: AnalysisSpec, current?: AnalysisDocument) =>
  request<AnalysisDocument>(current ? `/api/v1/documents/${current.id}` : "/api/v1/documents", token, {
    method: current ? "PUT" : "POST",
    headers: current ? { "If-Match": `"${current.revision}"` } : {},
    body: JSON.stringify(analysis),
  });

export const uploadDataset = (token: string, file: File, refreshId?: string) =>
  request<Dataset>("/api/v1/datasets/upload", token, {
    method: "POST", body: file,
    headers: { "X-Dataset-Name": encodeURIComponent(file.name), "X-Dataset-Format": file.name.split(".").at(-1)?.toLowerCase() ?? "",
      ...(refreshId ? { "X-Refresh-Dataset": refreshId } : {}) },
  });

export type Transformation = {
  left: string; right: string; operation: "inner" | "left" | "union_all"; left_key?: string; right_key?: string;
};

export const transformDatasets = (token: string, spec: Transformation) =>
  request<Dataset>("/api/v1/datasets/transform", token, { method: "POST", body: JSON.stringify(spec) });

export const editColumnType = (token: string, dataset: string, column: string, kind: Kind) =>
  request<Dataset>(`/api/v1/datasets/${encodeURIComponent(dataset)}/type`, token, {
    method: "POST", body: JSON.stringify({ column, kind }),
  });

export function displayCell(cell: Cell): string {
  return cell === null ? "Null" : String(cell);
}

export const checkExpression = (token: string, signal: AbortSignal, query: QuerySpec, formula: string, grouped: boolean) =>
  request<ExpressionAdvice>("/api/v1/expressions/check", token, {
    signal, method: "POST", body: JSON.stringify({ dataset_id: query.dataset_id, formula, grouped, calculations: query.calculations ?? [],
      group_by: query.group_by, split_by: query.split_by, shape_by: query.shape_by, size_by: query.size_by,
      comparison_measure: query.comparison_measure }),
  });

export const exportDocument = (token: string, id: string) =>
  request<AnalysisSpec>(`/api/v1/documents/${id}/export`, token);

export const listShares = (token: string, id: string, signal?: AbortSignal) =>
  request<Share[]>(`/api/v1/documents/${id}/shares`, token, { signal });

export const setShare = (token: string, id: string, share: Share) =>
  request<void>(`/api/v1/documents/${id}/shares`, token, { method: "PUT", body: JSON.stringify(share) });

export const removeShare = (token: string, id: string, share: Share) =>
  request<void>(`/api/v1/documents/${id}/shares?${new URLSearchParams({ kind: share.kind, target: share.target })}`, token,
    { method: "DELETE" });

export const twoDimensions = (kind: ChartKind) => ["stacked", "pivot", "heatmap", "trellis"].includes(kind);

export function calculatedColumns(columns: Column[], query: QuerySpec): Column[] {
  return [...columns, ...(query.calculations ?? []).flatMap((item) => item.kind ? [{ id: item.name, kind: item.kind }] : [])];
}

export function numberValue(value: ResultRow["value"] | undefined) {
  if (value === null || value === undefined || value === "" || typeof value === "boolean") return null;
  const number = Number(value);
  return Number.isFinite(number) ? number : null;
}

export function binLabel(row: ResultRow) {
  const format = (value: number) => new Intl.NumberFormat(undefined, { maximumSignificantDigits: 12 }).format(value);
  return `${format(Number(row.group))} – ${format(row.upper ?? Number(row.group))}`;
}


export const deriveDataset = (token: string, identifier: string, transform: { columns: string[] } | { filters: Filter[] }) =>
  request<Dataset>(`/api/v1/datasets/${encodeURIComponent(identifier)}/snapshots`, token,
    { method: "POST", body: JSON.stringify(transform) });


type RefreshRun = { id: string; started_at: string; finished_at: string | null;
  status: "started" | "succeeded" | "rejected" | "failed"; snapshot_id: string | null };
export type RefreshHistory = {
  current_snapshot_id: string; published_at: string | null; latest_success: RefreshRun | null; runs: RefreshRun[];
};

export const getRefreshHistory = (token: string, id: string, signal: AbortSignal) =>
  request<RefreshHistory>(`/api/v1/datasets/${encodeURIComponent(id)}/refresh-history`, token, { signal });


export type DataFunction = {
  id: string; version: string; runtime: "python" | "r"; title: string; description: string; available: boolean;
  inputs: Column[]; outputs: Column[];
  parameters: { id: string; default: number; minimum: number; maximum: number }[];
};

export const listDataFunctions = (token: string, signal: AbortSignal) =>
  request<DataFunction[]>("/api/v1/data-functions", token, { signal });

export const runDataFunction = (token: string, id: string, spec: {
  version: string; dataset_id: string; inputs: Record<string, string>; parameters: Record<string, number>; filters: Filter[];
}, signal: AbortSignal) =>
  request<Dataset>(`/api/v1/data-functions/${encodeURIComponent(id)}/runs`, token,
    { method: "POST", body: JSON.stringify(spec), signal });
