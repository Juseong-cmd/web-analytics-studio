import { Fragment } from "react";
import type { TextWidget } from "./api";

function inline(text: string) {
  return text.split(/(\*\*[^*]+\*\*|`[^`]+`)/g).map((part, index) =>
    part.startsWith("**") ? <strong key={index}>{part.slice(2, -2)}</strong> :
      part.startsWith("`") && part.endsWith("`") ? <code key={index}>{part.slice(1, -1)}</code> :
      <Fragment key={index}>{part}</Fragment>);
}

function WidgetBody({ body }: { body: string }) {
  return body.split(/\n\s*\n/).map((block, index) => {
    const lines = block.split("\n");
    if (lines.every((line) => line.startsWith("- "))) {
      return <ul key={index}>{lines.map((line, lineIndex) => <li key={lineIndex}>{inline(line.slice(2))}</li>)}</ul>;
    }
    const title = block.match(/^#{1,3} ([^\n]+)$/);
    if (title) return <h4 key={index}>{inline(title[1])}</h4>;
    return block.trim() ? <p key={index}>{inline(block)}</p> : null;
  });
}

export function TextWidgets({ widgets, readOnly, change }: {
  widgets: TextWidget[]; readOnly: boolean; change: (widgets: TextWidget[]) => void;
}) {
  function update(widget: TextWidget) {
    change(widgets.map((item) => item.id === widget.id ? widget : item));
  }
  return <>
    {widgets.map((widget) => <article key={widget.id} data-span="2" className="text-widget">
      <h3>{widget.title}</h3>
      <WidgetBody body={widget.body} />
      {!readOnly && <details>
        <summary>Edit text widget</summary>
        <label>Widget title<input maxLength={120} value={widget.title} onChange={(event) => update({ ...widget, title: event.target.value })} /></label>
        <label>Widget text<textarea maxLength={8000} rows={5} value={widget.body} onChange={(event) => update({ ...widget, body: event.target.value })} /></label>
        <button type="button" onClick={() => change(widgets.filter((item) => item.id !== widget.id))}>Delete text widget</button>
      </details>}
    </article>)}
    {!readOnly && <button type="button" disabled={widgets.length >= 10} onClick={() => change([
      ...widgets, { id: crypto.randomUUID(), title: "Analysis notes", body: "" },
    ])}>Add text widget</button>}
  </>;
}
