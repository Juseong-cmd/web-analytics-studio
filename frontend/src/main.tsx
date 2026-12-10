import { useEffect, useState } from "react";
import { createRoot } from "react-dom/client";
import { Workspace } from "./analysis/Workspace";
import "./style.css";

type Connection = "Checking API connection" | "API connected" | "API unavailable";

function App() {
  const [connection, setConnection] = useState<Connection>("Checking API connection");

  useEffect(() => {
    const controller = new AbortController();
    async function checkHealth() {
      try {
        const response = await fetch("/api/health", { signal: controller.signal });
        const healthy = response.ok && (await response.json())?.status === "ok";
        setConnection(healthy ? "API connected" : "API unavailable");
      } catch {
        if (!controller.signal.aborted) setConnection("API unavailable");
      }
    }
    void checkHealth();
    return () => controller.abort();
  }, []);

  return (
    <main>
      <h1>Web Analytics Studio</h1>
      <p role="status" data-state={connection === "API connected" ? "online" : "pending"}>
        {connection}
      </p>
      <p className="workspace-link"><a href="/analysis">Open analysis</a></p>
    </main>
  );
}

const route = window.location.pathname;
const demo = route === "/demo" && import.meta.env.VITE_ENABLE_SYNTHETIC_DEMO === "1";
createRoot(document.getElementById("root")!).render(
  route === "/analysis" || demo ? <Workspace demo={demo} /> : <App />,
);
