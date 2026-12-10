import { useEffect, useState } from "react";
import { getRefreshHistory, type Dataset, type RefreshHistory } from "./api";

export function DateTime({ value }: { value: string }) {
  const display = new Intl.DateTimeFormat(undefined, { dateStyle: "medium", timeStyle: "short" });
  return <time dateTime={value}>{display.format(new Date(value))}</time>;
}

const labels = {
  started: "Started",
  succeeded: "Succeeded",
  rejected: "Input rejected",
  failed: "Failed",
};

export function DatasetFreshness({ dataset, token, refreshSequence, adoptLatest, busy }: {
  dataset: Dataset; token: string; refreshSequence: number; adoptLatest: (id: string) => void; busy: boolean;
}) {
  const [open, setOpen] = useState(false);
  const [history, setHistory] = useState<RefreshHistory>();
  const [error, setError] = useState("");
  const [reload, setReload] = useState(0);

  useEffect(() => {
    if (!dataset.type_editable || !open) return;
    const controller = new AbortController();
    async function load() {
      try {
        const updated = await getRefreshHistory(token, dataset.id, controller.signal);
        if (!controller.signal.aborted) { setHistory(updated); setError(""); }
      } catch (failure) {
        if (!controller.signal.aborted) setError((failure as Error).message);
      }
    }
    void load();
    const timer = window.setInterval(load, 30_000);
    return () => {
      controller.abort();
      window.clearInterval(timer);
    };
  }, [dataset.id, dataset.type_editable, token, refreshSequence, open, reload]);

  const latest = history?.latest_success;
  const nextId = latest?.snapshot_id;
  return <details onToggle={(event) => setOpen(event.currentTarget.open)}>
    <summary>Data freshness</summary>
    {dataset.source_as_of ? <p>Source data as of <DateTime value={dataset.source_as_of} /></p>
      : dataset.published_at ? <p>Current snapshot published <DateTime value={dataset.published_at} /></p>
      : <p>Source time unavailable.</p>}
    {dataset.type_editable && <>
      <button type="button" onClick={() => setReload((value) => value + 1)}>Check refresh history</button>
      {error && <p role="alert">{error}</p>}
      {latest?.finished_at && <p>Latest successful refresh <DateTime value={latest.finished_at} /></p>}
      {nextId && nextId !== dataset.id &&
        <button type="button" disabled={busy} onClick={() => adoptLatest(nextId)}>
          Use latest snapshot
        </button>}
      {history && (history.runs.length ? <ul aria-label="Refresh runs">
        {history.runs.map((run) => <li key={run.id}>
          {labels[run.status]} · <DateTime value={run.finished_at ?? run.started_at} />
        </li>)}
      </ul> : <p>No refresh runs recorded.</p>)}
    </>}
  </details>;
}
