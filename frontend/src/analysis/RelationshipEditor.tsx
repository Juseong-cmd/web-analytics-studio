import { useState } from "react";
import type { Dataset, Visualization } from "./api";

export function RelationshipEditor({ chart, charts, datasets, change }: {
  chart: Visualization; charts: Visualization[]; datasets: Dataset[]; change: (chart: Visualization) => void;
}) {
  const [sourceId, setSourceId] = useState(chart.relationship?.source_visualization ?? "");
  const [sourceKey, setSourceKey] = useState(chart.relationship?.source_column ?? "");
  const [targetKey, setTargetKey] = useState(chart.relationship?.target_column ?? "");
  const sources = charts.filter((item) => !item.relationship && item.query.dataset_id !== chart.query.dataset_id);
  const source = sources.find((item) => item.id === sourceId);
  const sourceColumns = datasets.find((item) => item.id === source?.query.dataset_id)?.columns ?? [];
  const sourceType = sourceColumns.find((column) => column.id === sourceKey)?.kind;
  const targetKeys = datasets.find((item) => item.id === chart.query.dataset_id)?.columns.filter((column) => column.kind === sourceType) ?? [];
  const usedAsSource = charts.some((item) => item.relationship?.source_visualization === chart.id);

  return <details>
    <summary>Data relationship</summary>
    {usedAsSource ? <p>This visualization supplies another relationship.</p> : <>
      <label>Relationship source<select value={sourceId} onChange={(event) => {
        setSourceId(event.target.value); setSourceKey(""); setTargetKey("");
      }}>
        <option value="">Choose a visualization</option>
        {sources.map((item) => <option value={item.id} key={item.id}>{item.title} · {datasets.find((data) => data.id === item.query.dataset_id)?.title}</option>)}
      </select></label>
      <label>Source key<select value={sourceKey} onChange={(event) => { setSourceKey(event.target.value); setTargetKey(""); }}>
        <option value="">Choose a key</option>
        {sourceColumns.map((column) => <option key={column.id}>{column.id}</option>)}
      </select></label>
      <label>Target key<select value={targetKey} onChange={(event) => setTargetKey(event.target.value)}>
        <option value="">Choose a key</option>
        {targetKeys.map((column) => <option key={column.id}>{column.id}</option>)}
      </select></label>
      <button type="button" disabled={!source || !targetKeys.some((item) => item.id === targetKey)} onClick={() =>
        change({ ...chart, relationship: { source_visualization: sourceId, source_column: sourceKey, target_column: targetKey } })}>
        Link data
      </button>
      {chart.relationship && <button type="button" onClick={() => change({ ...chart, relationship: null })}>Remove data link</button>}
    </>}
  </details>;
}
