import { useEffect, useState } from "react";
import { AnalysisEditor } from "./AnalysisEditor";
import { getCapabilities, getDatasets, uploadDataset, type Capabilities, type Dataset } from "./api";

export function Workspace({ demo }: { demo: boolean }) {
  const [token, setToken] = useState("");
  const [reconnect, setReconnect] = useState(0);
  const [loaded, setLoaded] = useState(false);
  const [capabilities, setCapabilities] = useState<Capabilities>();
  const [datasets, setDatasets] = useState<Dataset[]>([]);
  const [error, setError] = useState("");

  useEffect(() => {
    if (demo && !token) return;
    const controller = new AbortController();
    Promise.all([getDatasets(token, controller.signal), getCapabilities(token, controller.signal)]).then(([data, options]) => {
      if (!controller.signal.aborted) {
        setDatasets(data);
        setCapabilities(options);
        setLoaded(true);
      }
    }).catch((failure: Error) => {
      if (!controller.signal.aborted) setError(failure.message);
    });
    return () => controller.abort();
  }, [demo, reconnect, token]);

  return (
    <main className="analysis-workspace">
      <header><h1>Web Analytics Studio</h1><a href="/">Service status</a></header>
      {demo && <form className="demo-access" onSubmit={(event) => {
        event.preventDefault();
        const form = event.currentTarget;
        const credential = String(new FormData(form).get("token") ?? "").trim();
        if (!credential) {
          setError("Enter the synthetic demo token.");
          return;
        }
        setError("");
        setDatasets([]);
        setLoaded(false);
        setReconnect((value) => value + 1);
        setToken(credential);
        form.reset();
      }}>
        <label>Synthetic demo token<input name="token" type="password" autoComplete="off" required />
        </label>
        <button data-tone="primary">Connect</button>
      </form>}
      {error && <p role="alert">{error}</p>}
      {!error && !datasets.length && (!demo || token) && <p role="status">
        {loaded ? "No datasets available." : "Loading datasets…"}
      </p>}
      {loaded && !datasets.length && capabilities?.uploads && !capabilities.documents && <label>Upload first dataset
        <input type="file" accept=".csv,.tsv,.parquet" onChange={(event) => {
          const file = event.target.files?.[0];
          if (!file) return;
          setError("");
          void uploadDataset(token, file).then((item) => setDatasets([item]))
            .catch((failure: Error) => setError(failure.message));
        }} />
      </label>}
      {loaded && capabilities && (datasets.length > 0 || capabilities.documents) && <AnalysisEditor datasets={datasets} token={token} capabilities={capabilities}
        onUpload={(dataset) => setDatasets((items) => items.some((item) => item.id === dataset.id) ? items : [...items, dataset])} />}
    </main>
  );
}
