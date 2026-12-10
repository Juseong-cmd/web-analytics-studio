import { useState, type FormEvent } from "react";
import { transformDatasets, type Dataset, type Transformation } from "./api";

export function DataCanvas({ dataset, datasets, token, onRegister }: {
  dataset: Dataset; datasets: Dataset[]; token: string; onRegister: (dataset: Dataset) => void;
}) {
  const [operation, setOperation] = useState<Transformation["operation"]>("inner");
  const [rightId, setRightId] = useState("");
  const [leftKey, setLeftKey] = useState("");
  const [rightKey, setRightKey] = useState("");
  const [status, setStatus] = useState("");
  const [busy, setBusy] = useState(false);
  const local = datasets.filter((item) => item.type_editable);
  const right = local.find((item) => item.id === rightId);

  async function submit(event: FormEvent) {
    event.preventDefault();
    if (!right) return;
    setStatus("");
    setBusy(true);
    try {
      const next = await transformDatasets(token, {
        left: dataset.id, right: right.id, operation,
        ...(operation === "union_all" ? {} : { left_key: leftKey, right_key: rightKey }),
      });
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
    {dataset.lineage && <ul aria-label="Dataset inputs">
      {dataset.lineage.inputs.map((input, index) => <li key={`${input}:${index}`}>
        {datasets.find((item) => item.id === input)?.title ?? input}
      </li>)}
    </ul>}
    {dataset.type_editable && <form onSubmit={(event) => void submit(event)}>
      <label>Transform
        <select value={operation} onChange={(event) => setOperation(event.target.value as Transformation["operation"])}>
          <option value="inner">Inner join</option><option value="left">Left join</option>
          <option value="union_all">Union all</option>
        </select>
      </label>
      <label>Right dataset<select value={rightId} onChange={(event) => { setRightId(event.target.value); setRightKey(""); }}>
        <option value="">Choose dataset</option>
        {local.map((item) => <option key={item.id} value={item.id}>{item.title}</option>)}
      </select></label>
      {operation !== "union_all" && <>
        <label>Left key<select value={leftKey} onChange={(event) => setLeftKey(event.target.value)}>
          <option value="">Choose key</option>
          {dataset.columns.map((item) => <option key={item.id}>{item.id}</option>)}
        </select></label>
        <label>Right key<select value={rightKey} onChange={(event) => setRightKey(event.target.value)}>
          <option value="">Choose key</option>
          {right?.columns.map((item) => <option key={item.id}>{item.id}</option>)}
        </select></label>
      </>}
      <button disabled={busy || !right || operation !== "union_all" && (!leftKey || !rightKey)}>Create snapshot</button>
    </form>}
    {status && <p aria-live="polite">{status}</p>}
  </details>;
}
