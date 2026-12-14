import { useEffect, useRef, useState, type FormEvent } from "react";
import { listDataFunctions, runDataFunction, type DataFunction, type Dataset, type Filter } from "./api";

const versionKey = (definition: DataFunction) => `${definition.id}@${definition.version}`;

export function DataFunctions({ token, dataset, filters, onRegister, onAdd, canAdd }: {
  token: string; dataset: Dataset; filters: Filter[]; onRegister(dataset: Dataset): void;
  onAdd(dataset: Dataset): void; canAdd: boolean;
}) {
  const [open, setOpen] = useState(false);
  const [definitions, setDefinitions] = useState<DataFunction[]>([]);
  const [chosen, setChosen] = useState("");
  const [bindings, setBindings] = useState<Record<string, string>>({});
  const [parameters, setParameters] = useState<Record<string, string>>({});
  const [result, setResult] = useState<Dataset>();
  const [error, setError] = useState("");
  const execution = useRef<AbortController | null>(null);
  const [busy, setBusy] = useState(false);
  const current = definitions.find((item) => versionKey(item) === chosen);
  const physicalFilters = filters.every((filter) => dataset.columns.some((column) => column.id === filter.column));

  useEffect(() => {
    if (!open) return;
    const controller = new AbortController();
    listDataFunctions(token, controller.signal).then(setDefinitions).catch((failure: Error) => {
      if (!controller.signal.aborted) setError(failure.message);
    });
    return () => controller.abort();
  }, [open, token]);

  useEffect(() => () => execution.current?.abort(), []);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!current || busy) return;
    const controller = new AbortController();
    execution.current = controller;
    setBusy(true);
    setError("");
    setResult(undefined);
    try {
      const values = Object.fromEntries(current.parameters.map((item) => [item.id, Number(parameters[item.id] ?? item.default)]));
      const next = await runDataFunction(token, current.id, {
        version: current.version, dataset_id: dataset.id, inputs: bindings, parameters: values, filters,
      }, controller.signal);
      onRegister(next);
      setResult(next);
    } catch (failure) {
      if (!controller.signal.aborted) setError((failure as Error).message);
    } finally {
      if (!controller.signal.aborted) setBusy(false);
    }
  }

  return <details className="scheme-controls" onToggle={(event) => setOpen(event.currentTarget.open)}>
    <summary>Data functions</summary>
    <form onSubmit={(event) => void submit(event)}>
      <label>Registered function<select value={chosen} disabled={busy} onChange={(event) => {
        setChosen(event.target.value);
        setBindings({});
        setParameters({});
        setResult(undefined);
        setError("");
      }}>
        <option value="">Choose a function</option>
        {definitions.map((item) => <option key={versionKey(item)} value={versionKey(item)} disabled={!item.available}>
          {item.title} · {item.runtime === "r" ? "R" : "Python"} · v{item.version}{item.available ? "" : " (runtime unavailable)"}
        </option>)}
      </select></label>
      {current && <>
        <p>{current.description}</p>
        <p>Uses dataset filters from this visualization. Up to 1,000 input rows.</p>
        {!dataset.marking_available && <p>This dataset needs versioned row IDs.</p>}
        {!physicalFilters && <p>Choose filters on source columns to run this function.</p>}
        {current.inputs.map((input) => <label key={input.id}>
          Input {input.id}<select required disabled={busy} value={bindings[input.id] ?? ""} onChange={(event) =>
            setBindings({ ...bindings, [input.id]: event.target.value })}>
            <option value="">Choose a column</option>
            {dataset.columns.filter((column) => input.kind === column.kind || input.kind === "number" && column.kind === "integer")
              .map((column) => <option key={column.id}>{column.id}</option>)}
          </select>
        </label>)}
        {current.parameters.map((item) => <label key={item.id}>
          {item.id}<input type="number" step="any" required min={item.minimum} max={item.maximum}
            disabled={busy} value={parameters[item.id] ?? item.default} onChange={(event) =>
              setParameters({ ...parameters, [item.id]: event.target.value })} />
        </label>)}
        <button data-tone="primary" disabled={busy || !dataset.marking_available || !physicalFilters ||
          current.inputs.some((input) => !bindings[input.id])}>Run data function</button>
      </>}
    </form>
    {busy && <p role="status">Running data function…</p>}
    {error && <p role="alert">{error}</p>}
    {result && <>
      <p role="status">Registered {result.title}</p>
      <button type="button" disabled={!canAdd} onClick={() => onAdd(result)}>Visualize function result</button>
    </>}
  </details>;
}
