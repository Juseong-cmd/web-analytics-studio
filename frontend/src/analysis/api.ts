export type Kind = "text" | "integer" | "number" | "date" | "boolean";
export type Column = { id: string; kind: Kind };
export type Dataset = { id: string; title: string; columns: Column[] };
export type Cell = string | number | boolean | null;
export type Aggregation = "count_rows" | "count" | "distinct_count" | "sum" | "avg" | "min" | "max";
export type QuerySpec = {
  dataset_id: string;
  group_by: string | null;
  aggregation: Aggregation;
  measure: string | null;
  filters: { column: string; operator: "eq"; value: Exclude<Cell, null> }[];
  limit: number;
};
export type QueryResult = {
  rows: { group: Cell; value: Cell; row_count: number }[];
  truncated: boolean;
  cache: "hit" | "miss" | "joined" | "bypass";
};

async function request<Result>(path: string, token: string, signal: AbortSignal, body?: QuerySpec) {
  const headers = new Headers();
  if (token) headers.set("Authorization", `Bearer ${token}`);
  if (body) headers.set("Content-Type", "application/json");
  const response = await fetch(path, {
    headers, signal, method: body ? "POST" : "GET", body: body ? JSON.stringify(body) : undefined,
  });
  if (!response.ok) {
    const messages: Record<number, string> = {
      401: "Authentication required.",
      404: "This dataset is unavailable.",
      422: "Check the selected fields and filter value.",
      503: "The query service is busy or unavailable. Retry the query.",
    };
    throw new Error(messages[response.status] ?? "The request could not be completed.");
  }
  return (await response.json()) as Result;
}

export const getDatasets = (token: string, signal: AbortSignal) =>
  request<Dataset[]>("/api/v1/datasets", token, signal);

export const getResults = (token: string, signal: AbortSignal, query: QuerySpec) =>
  request<QueryResult>("/api/v1/query", token, signal, query);

export function displayCell(cell: Cell): string {
  return cell === null ? "Null" : String(cell);
}
