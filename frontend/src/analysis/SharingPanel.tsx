import { useEffect, useState } from "react";
import { listShares, removeShare, setShare, type Share } from "./api";

const empty: Share = { kind: "user", target: "", role: "viewer", allow_export: false };

export function SharingPanel({ token, id }: { token: string; id: string }) {
  const [shares, setShares] = useState<Share[]>([]);
  const [draft, setDraft] = useState<Share>(empty);
  const [error, setError] = useState("");
  const [info, setInfo] = useState("");
  const [busy, setBusy] = useState(false);
  useEffect(() => {
    const controller = new AbortController();
    void listShares(token, id, controller.signal).then(setShares).catch((failure: Error) => {
      if (!controller.signal.aborted) setError(failure.message);
    });
    return () => controller.abort();
  }, [token, id]);

  async function change(share: Share, remove: boolean) {
    setBusy(true);
    setError("");
    try {
      if (remove) await removeShare(token, id, share);
      else await setShare(token, id, share);
      setShares(await listShares(token, id));
      setDraft(empty);
      setInfo(remove ? "Access revoked." : "Access saved.");
    } catch (failure) {
      setError((failure as Error).message);
    } finally {
      setBusy(false);
    }
  }

  const link = new URL(location.href);
  link.searchParams.set("document", id);

  return <section className="sharing-panel" aria-label="Document sharing">
    <button type="button" onClick={() => {
      void navigator.clipboard.writeText(link.href).then(() => setInfo("Link copied.")).catch(() => setError("Copy the link from the field."));
    }}>Copy analysis link</button>
    <label>Analysis link<input readOnly value={link.href} /></label>
    <form onSubmit={(event) => { event.preventDefault(); void change({ ...draft, target: draft.target.trim() }, false); }}>
      <label>Share with<select value={draft.kind} onChange={(event) => setDraft({ ...draft, kind: event.target.value as Share["kind"] })}>
        <option value="user">User</option><option value="group">Group</option>
      </select></label>
      <label>{draft.kind === "user" ? "User subject" : "Group claim"}
        <input value={draft.target} required maxLength={200} onChange={(event) => setDraft({ ...draft, target: event.target.value })} />
      </label>
      <label>Role<select value={draft.role} onChange={(event) => setDraft({ ...draft, role: event.target.value as Share["role"] })}>
        <option value="viewer">Viewer</option><option value="editor">Editor</option>
      </select></label>
      <label><input type="checkbox" checked={draft.allow_export} onChange={(event) => setDraft({ ...draft, allow_export: event.target.checked })} /> Allow export</label>
      <button type="submit" disabled={busy || !draft.target.trim()}>Save access</button>
    </form>
    {error && <p role="alert">{error}</p>}
    {info && <p role="status">{info}</p>}
    {shares.length > 0 && <ul>{shares.map((share) => <li key={JSON.stringify([share.kind, share.target])}>
      {share.kind} · <strong>{share.target}</strong> · {share.role}{share.allow_export && " · Export allowed"}{" "}
      <button type="button" disabled={busy} onClick={() => setDraft(share)}>Edit access for {share.target}</button>{" "}
      <button type="button" disabled={busy} onClick={() => void change(share, true)}>Revoke access for {share.target}</button>
    </li>)}</ul>}
  </section>;
}
