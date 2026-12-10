import { useEffect, useState } from "react";
import { createRoot } from "react-dom/client";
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
    </main>
  );
}

createRoot(document.getElementById("root")!).render(<App />);
