export type Kind = "text" | "integer" | "number" | "date" | "boolean";
export type Column = { id: string; kind: Kind };
export type Dataset = { id: string; title: string; columns: Column[]; marking_available: boolean; type_editable?: boolean; lineage?: { operation: string; inputs: string[] } | null };
export type Cell = string | number | boolean | null;
export type Aggregation = "count_rows" | "count" | "distinct_count" | "sum" | "avg" | "min" | "max";
export type Filter = { column: string; operator: "eq" | "gte" | "lte" | "is_null" | "in" | "contains"; value: Cell; values?: Exclude<Cell, null>[] };
export type Selection = { revision: string; rows: number[] };
export type QuerySpec = {
  dataset_id: string;
  group_by: string | null;
  split_by?: string | null;
  shape_by?: string | null;
  size_by?: string | null;
  aggregation: Aggregation;
  measure: string | null;
  filters: Filter[];
  limit: number;
  selection?: Selection;
  sort?: "group_asc" | "group_desc" | "value_asc" | "value_desc";
};
export type ResultRow = { group: Cell; value: Cell; split?: Cell; shape?: Cell; size?: string | number | null; row_count: number };
export type QueryResult = {
  rows: ResultRow[];
  truncated: boolean;
  cache: "hit" | "miss" | "joined" | "bypass";
  source_revision?: string;
};
export type SourceRow = { id: number; values: Record<string, Cell> };
export type RowResult = { revision: string; rows: SourceRow[]; truncated: boolean };

export type ChartKind = "bar" | "stacked" | "line" | "scatter" | "pie" | "donut" | "kpi" | "table" | "rows" | "pivot";
export type ChartDisplay = { legend: boolean; labels: boolean; null_display: "label" | "blank";
  scale: "linear" | "log"; minimum: number | null; maximum: number | null };
export const defaultDisplay: ChartDisplay = {
  legend: true, labels: false, null_display: "label", scale: "linear", minimum: null, maximum: null,
};
export type DrillSpec = { next_column: string; active: boolean; group: Cell };
export type Visualization = { id: string; title: string; kind: ChartKind; query: QuerySpec; span: 1 | 2; height?: number; display?: ChartDisplay; filter_scheme_id?: string | null; property_id?: string | null; drill?: DrillSpec | null };
export type AnalysisPage = { id: string; title: string; visualizations: Visualization[] };
export type FilterScheme = { id: string; title: string; dataset_id: string; filters: Filter[] };
export type DocumentProperty = { id: string; title: string; dataset_id: string; column: string; value: Cell };
export type AnalysisSpec = { schema_version: 1; title: string; pages: AnalysisPage[]; filter_schemes?: FilterScheme[]; properties?: DocumentProperty[] };
export type AnalysisDocument = { id: string; revision: number; analysis: AnalysisSpec };
export type AnalysisSummary = { id: string; title: string; revision: number };

export async function request<Result>(path: string, token: string, options: RequestInit = {}) {
  const headers = new Headers(options.headers);
  if (token) headers.set("Authorization", `Bearer ${token}`);
  if (typeof options.body === "string") headers.set("Content-Type", "application/json");
  const response = await fetch(path, { ...options, headers });
  if (!response.ok) {
    const messages: Record<number, string> = {
      401: "Authentication required.",
      404: "This document or dataset is unavailable.",
      412: "This document changed on the server. Open the latest revision before saving.",
      413: "The uploaded file is too large.",
      422: "Check the selected fields and filter value.",
      503: "The requested service is unavailable. Retry the request.",
    };
    const body = await response.json().catch(() => null);
    const detail = typeof body?.detail === "string" ? body.detail : null;
    throw new Error(response.status === 422 && detail ? detail : messages[response.status] ?? "The request could not be completed.");
  }
  return (await response.json()) as Result;
}

export type Capabilities = { uploads: boolean; example: boolean; documents: boolean };
export const getCapabilities = (token: string, signal: AbortSignal) =>
  request<Capabilities>("/api/v1/capabilities", token, { signal });
export const getExample = (token: string) => request<AnalysisSpec>("/api/v1/example", token);

export const getDatasets = (token: string, signal: AbortSignal) =>
  request<Dataset[]>("/api/v1/datasets", token, { signal });

const queryWaiters: (() => void)[] = [];
let runningQueries = 0;

async function queryRequest<Result>(path: string, token: string, signal: AbortSignal, body: unknown) {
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
    return await request<Result>(path, token, { signal, method: "POST", body: JSON.stringify(body) });
  } finally {
    const next = queryWaiters.shift();
    if (next) next();
    else runningQueries--;
  }
}

export const getResults = (token: string, signal: AbortSignal, query: QuerySpec) =>
  queryRequest<QueryResult>("/api/v1/query", token, signal, query);

export const getRows = (token: string, signal: AbortSignal, query: QuerySpec, params: {
  group_selected?: boolean; expected_revision?: string; group?: Cell; split?: Cell; shape?: Cell; offset?: number; limit?: number;
}) => queryRequest<RowResult>("/api/v1/rows", token, signal, { query, ...params });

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

export const uploadDataset = (token: string, file: File) =>
  request<Dataset>("/api/v1/datasets/upload", token, {
    method: "POST", body: file,
    headers: { "X-Dataset-Name": encodeURIComponent(file.name), "X-Dataset-Format": file.name.split(".").at(-1)?.toLowerCase() ?? "" },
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
