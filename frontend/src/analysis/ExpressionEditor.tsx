import { useEffect, useId, useState } from "react";
import { checkExpression, type Column, type ExpressionAdvice, type Visualization } from "./api";

export function ExpressionEditor({ token, columns, chart, reusable, change }: {
  token: string; columns: Column[]; chart: Visualization; reusable: Visualization[]; change: (chart: Visualization) => void;
}) {
  const formulaId = useId();
  const query = chart.query;
  const calculations = query.calculations ?? [];
  const [mode, setMode] = useState<"aggregate" | "column">(query.distribution || chart.kind === "rows" ? "column" : "aggregate");
  const [formula, setFormula] = useState(query.distribution || chart.kind === "rows" ? "" : query.expression ?? "");
  const [name, setName] = useState("");
  const [editing, setEditing] = useState(false);
  const [checked, setChecked] = useState<{ formula: string; mode: typeof mode; advice: ExpressionAdvice }>();
  const [error, setError] = useState("");
  const grouped = mode === "aggregate";
  const prefix = !grouped && editing ? calculations.slice(0, calculations.findIndex((item) => item.name === name)) : calculations;
  const calculationKey = JSON.stringify(prefix);
  useEffect(() => {
    setChecked(undefined);
    setError("");
    const controller = new AbortController();
    const timer = window.setTimeout(() =>
      void checkExpression(token, controller.signal, { ...query, calculations: prefix }, formula.trim() || "1", grouped).then((advice) => {
        if (!controller.signal.aborted) setChecked({ formula, mode, advice });
      }).catch((failure: Error) => {
        if (!controller.signal.aborted) setError(failure.message);
      }), 250);
    return () => {
      window.clearTimeout(timer);
      controller.abort();
    };
  }, [token, query.dataset_id, query.group_by, query.split_by, query.shape_by, query.size_by, query.comparison_measure, calculationKey, formula, grouped, mode]);

  const advice = checked?.formula === formula && checked.mode === mode ? checked.advice : undefined;
  const original = editing ? calculations.find((column) => column.name === name) : undefined;
  const typeChanged = Boolean(original?.kind && advice?.kind && original.kind !== advice.kind);
  const nameValid = /^[A-Za-z_][A-Za-z0-9_]{0,63}$/.test(name) &&
    !columns.some((column) => column.id.toLowerCase() === name.toLowerCase()) &&
    !calculations.some((column) => column.name.toLowerCase() === name.toLowerCase() && column !== original);
  const canAggregate = !query.distribution && chart.kind !== "rows";
  const canApply = formula.trim() && advice?.kind && (grouped ? canAggregate : nameValid && !typeChanged && (editing || calculations.length < 8));

  function remove(column: string) {
    if ([query.group_by, query.split_by, query.shape_by, query.size_by, query.measure, query.comparison_measure,
         chart.drill?.next_column, ...query.filters.map((item) => item.column)].includes(column) ||
        (query.expression?.match(/[A-Za-z_][A-Za-z0-9_]*/g)?.includes(column) ||
         calculations.some((item) => item.name !== column && item.formula.match(/[A-Za-z_][A-Za-z0-9_]*/g)?.includes(column)))) {
      setError("Remove references to this column before removing it.");
      return;
    }
    change({ ...chart, query: { ...query, calculations: calculations.filter((item) => item.name !== column) } });
  }

  return <details>
    <summary>Calculations</summary>
    {reusable.length > 0 && !calculations.length && <label>Reuse calculated columns
      <select value="" onChange={(event) => {
        const source = reusable.find((item) => item.id === event.target.value);
        if (source?.query.calculations) change({ ...chart, query: { ...query, calculations: source.query.calculations } });
      }}>
        <option value="">Copy from a visualization</option>
        {reusable.map((item) => <option key={item.id} value={item.id}>{item.title}</option>)}
      </select>
    </label>}
    <label>Calculation type<select value={mode} onChange={(event) => {
      const next = event.target.value as typeof mode;
      setMode(next);
      setEditing(false);
      setName("");
      setFormula(next === "aggregate" ? query.expression ?? "" : "");
    }}>
      {canAggregate && <option value="aggregate">Aggregate expression</option>}
      <option value="column">Calculated column</option>
    </select></label>
    {!grouped && <label>Calculated column name<input value={name} maxLength={64} readOnly={editing} onChange={(event) => setName(event.target.value)} /></label>}
    <label htmlFor={formulaId}>Formula</label>
    <textarea id={formulaId} value={formula} maxLength={1024} rows={4} onChange={(event) => setFormula(event.target.value)} />
    <label>Insert column<select value="" onChange={(event) => setFormula((raw) => raw + event.target.value)}>
      <option value="">Choose a column</option>
      {(advice?.columns ?? [...columns.map((column) => column.id), ...prefix.map((item) => item.name)])
        .map((column) => <option key={column}>{column}</option>)}
    </select></label>
    {advice?.functions.length ? <label>Insert function<select value="" onChange={(event) => setFormula((raw) => raw + event.target.value + "(")}>
      <option value="">Choose a function</option>
      {advice.functions.map((fn) => <option key={fn}>{fn}</option>)}
    </select></label> : null}
    {error && <p role="alert">{error}</p>}
    {typeChanged && <p role="alert">An existing column must keep its result type.</p>}
    {advice?.error && <p role="alert">Line {advice.line}, column {advice.column} · {advice.error}</p>}
    {formula.trim() && advice?.kind && <p role="status">Result type: {advice.kind}</p>}
    <button type="button" disabled={!canApply} onClick={() => {
      if (!advice?.kind) return;
      const item = { name, formula: formula.trim(), kind: advice.kind };
      const updated = editing ? calculations.map((column) => column === original ? item : column) : [...calculations, item];
      change({ ...chart, query: grouped ? { ...query, expression: formula.trim() } : { ...query, calculations: updated } });
      if (!grouped) { setName(""); setFormula(""); setEditing(false); }
    }}>{grouped ? "Apply expression" : editing ? "Update calculated column" : "Add calculated column"}</button>
    {canAggregate && query.expression && <button type="button" onClick={() => {
      change({ ...chart, query: { ...query, expression: null } });
      if (grouped) setFormula("");
    }}>Clear expression</button>}
    {calculations.length > 0 && <ul>{calculations.map((item) => <li key={item.name}>
      <code title={item.formula}>{item.name}</code>{" "}
      <button type="button" onClick={() => {
        setMode("column"); setName(item.name); setFormula(item.formula); setEditing(true);
      }}>Edit {item.name}</button>{" "}
      <button type="button" disabled={editing && name === item.name} onClick={() => remove(item.name)}>Remove {item.name}</button>
    </li>)}</ul>}
  </details>;
}
