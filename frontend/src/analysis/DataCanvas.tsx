import { useState, type FormEvent } from "react";
import { deriveDataset, transformDatasets, type Cell, type Dataset, type Transformation } from "./api";

function Lineage({ dataset, datasets, depth = 0 }: { dataset: Dataset; datasets: Dataset[]; depth?: number }) {
  if (!dataset.lineage || depth === 8) return null;
  return <ul aria-label="Dataset inputs">{dataset.lineage.inputs.map((id, index) => {
    const parent = datasets.find((item) => item.id === id);
    return <li key={`${id}:${index}`}>{parent?.title ?? "Dataset unavailable"}
      {parent && <Lineage dataset={parent} datasets={datasets} depth={depth + 1} />}
    </li>;
  })}</ul>;
}

export function DataCanvas({ dataset, datasets, token, onRegister }: {
  dataset: Dataset; datasets: Dataset[]; token: string; onRegister: (dataset: Dataset) => void;
}) {
  const [operation, setOperation] = useState<Transformation["operation"] | "filter" | "project">("inner");
  const [rightId, setRightId] = useState("");
  const [leftKey, setLeftKey] = useState("");
  const [rightKey, setRightKey] = useState("");
  const [status, setStatus] = useState("");
  const [projected, setProjected] = useState<string[]>([]);
  const [filterKey, setFilterKey] = useState("");
  const [filterValue, setFilterValue] = useState("");
  const [busy, setBusy] = useState(false);
  const local = datasets.filter((item) => item.type_editable);
  const right = local.find((item) => item.id === rightId);

  async function submit(event: FormEvent) {
    event.preventDefault();
    if (operation !== "project" && operation !== "filter" && !right) return;
    setStatus("");
    setBusy(true);
    try {
      let next: Dataset;
      if (operation === "project") {
        next = await deriveDataset(token, dataset.id, { columns: projected });
      } else if (operation === "filter") {
        const kind = dataset.columns.find((item) => item.id === filterKey)?.kind;
        let value: Cell = filterValue;
        if (filterValue !== "" && (kind === "number" || kind === "integer")) {
          value = Number(filterValue);
          if (!Number.isFinite(value) || kind === "integer" && !Number.isSafeInteger(value)) throw new Error("Enter a valid numeric filter.");
        } else if (filterValue !== "" && kind === "boolean") {
          if (!["true", "false"].includes(filterValue)) throw new Error("Enter true or false.");
          value = filterValue === "true";
        }
        next = await deriveDataset(token, dataset.id, {
          filters: [{ column: filterKey, operator: filterValue === "" ? "is_null" : "eq", value: filterValue === "" ? null : value }],
        });
      } else {
        if (!right) return;
        next = await transformDatasets(token, {
          left: dataset.id, right: right.id, operation,
          ...(operation === "union_all" ? {} : { left_key: leftKey, right_key: rightKey }),
        });
      }
      onRegister(next);
      setStatus(`Registered ${next.title}`);
    } catch (failure) {
      setStatus((failure as Error).message);
    } finally {
      setBusy(false);
    }
  }

  return <details className="scheme-controls">
    <summary>Data canvas</summary>
    <p>{dataset.title}</p>
    {dataset.lineage?.function_id && <p>{dataset.lineage.function_id} · v{dataset.lineage.function_version}</p>}
    <Lineage dataset={dataset} datasets={datasets} />
    {dataset.type_editable && <form onSubmit={(event) => void submit(event)}>
      <label>Transform
        <select value={operation} onChange={(event) => setOperation(event.target.value as typeof operation)}>
          <option value="inner">Inner join</option><option value="left">Left join</option>
          <option value="union_all">Union all</option><option value="project">Select columns</option><option value="filter">Filter rows</option>
        </select>
      </label>
      {operation === "project" && <label>Columns to retain<select multiple value={projected} onChange={(event) =>
        setProjected(Array.from(event.target.selectedOptions, (option) => option.value))}>
        {dataset.columns.map((item) => <option key={item.id}>{item.id}</option>)}
      </select></label>}
      {operation === "filter" && <>
        <label>Snapshot filter column<select value={filterKey} onChange={(event) => setFilterKey(event.target.value)}>
          <option value="">Choose a column</option>
          {dataset.columns.map((item) => <option key={item.id}>{item.id}</option>)}
        </select></label>
        <label>Equals (empty matches Null)<input value={filterValue} onChange={(event) => setFilterValue(event.target.value)} /></label>
      </>}
      {!["project", "filter"].includes(operation) && <label>Right dataset<select value={rightId} onChange={(event) => { setRightId(event.target.value); setRightKey(""); }}>
        <option value="">Choose dataset</option>
        {local.map((item) => <option key={item.id} value={item.id}>{item.title}</option>)}
      </select></label>}
      {["inner", "left"].includes(operation) && <>
        <label>Left key<select value={leftKey} onChange={(event) => setLeftKey(event.target.value)}>
          <option value="">Choose key</option>
          {dataset.columns.map((item) => <option key={item.id}>{item.id}</option>)}
        </select></label>
        <label>Right key<select value={rightKey} onChange={(event) => setRightKey(event.target.value)}>
          <option value="">Choose key</option>
          {right?.columns.map((item) => <option key={item.id}>{item.id}</option>)}
        </select></label>
      </>}
      <button data-tone="primary" disabled={busy || (operation === "project" ? !projected.length : operation === "filter" ? !filterKey : !right || operation !== "union_all" && (!leftKey || !rightKey))}>Create snapshot</button>
    </form>}
    {status && <p aria-live="polite">{status}</p>}
  </details>;
}
