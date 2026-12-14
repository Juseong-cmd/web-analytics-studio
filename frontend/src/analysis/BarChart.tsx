import { useEffect, useRef, useState } from "react";
import { init, use } from "echarts/core";
import { BarChart as Bars, LineChart, PieChart, ScatterChart } from "echarts/charts";
import { BrushComponent, GridComponent, LegendComponent, ToolboxComponent, TooltipComponent } from "echarts/components";
import { CanvasRenderer } from "echarts/renderers";
import { displayCell, type Cell, type ChartDisplay, type ChartKind, type ResultRow } from "./api";

use([Bars, LineChart, PieChart, ScatterChart, BrushComponent, GridComponent, LegendComponent,
  ToolboxComponent, TooltipComponent, CanvasRenderer]);

function numeric(value: Cell) {
  if (value === null || typeof value === "boolean" || value === "") return null;
  const number = Number(value);
  return Number.isFinite(number) ? number : null;
}

function pointIndexes(rows: ResultRow[], groups: Cell[], split: Cell | undefined, shape: Cell | undefined) {
  const byGroup = new Map(rows.filter((row) => (split === undefined || row.split === split)
    && (shape === undefined || row.shape === shape))
    .map((row) => [row.group, row]));
  return groups.map((key) => byGroup.get(key));
}

export type MarkMode = "replace" | "toggle" | "add";
export const chartColors = ["#3564bf", "#28827a", "#8355a6", "#a26a25", "#45764d", "#ae4663"];

export function BarChart({ rows, kind, display, markable, marked, onMark }: {
  rows: ResultRow[]; kind: ChartKind; display: ChartDisplay; markable: boolean;
  marked: (row: ResultRow) => boolean; onMark: (rows: ResultRow[], mode: MarkMode) => void;
}) {
  const container = useRef<HTMLDivElement>(null);
  const [brushEnabled, setBrushEnabled] = useState(false);
  const marking = useRef(onMark);
  marking.current = onMark;
  const markedRows = JSON.stringify(rows.map(marked));

  useEffect(() => {
    if (!container.current) return;
    const chart = init(container.current);
    const observer = new ResizeObserver(() => chart.resize());
    observer.observe(container.current);
    const marks: boolean[] = JSON.parse(markedRows);
    const selection = new Set(rows.filter((_, index) => marks[index]));
    const pie = kind === "pie" || kind === "donut";
    const groups = [...new Set(rows.map((row) => row.group))];
    const numericX = kind === "scatter" && groups.every((value) => typeof value === "number");
    const hasSplit = rows.some((row) => row.split !== undefined);
    const splits = [...new Set(rows.map((row) => row.split))];
    const shapes = [...new Set(rows.map((row) => row.shape))];
    const seriesKeys = [...new Map(rows.map((row) => [JSON.stringify([row.split, row.shape]), [row.split, row.shape] as const])).values()];
    const symbols = ["circle", "rect", "triangle", "diamond", "pin", "arrow"];
    const maxSize = Math.max(0, ...rows.map((row) => Math.abs(numeric(row.size ?? null) ?? 0)));
    const format = (value: Cell) => value === null && display.null_display === "blank" ? "" : displayCell(value);
    const lookup = pie ? [rows] : seriesKeys.map(([split, shape]) => pointIndexes(rows, groups, split, shape));
    const selectableBrush = markable && (kind === "scatter" || kind === "bar");
    chart.setOption({
      animation: false,
      color: chartColors,
      ...(pie ? {} : {
        grid: { top: hasSplit && display.legend ? 48 : 24, left: 64, right: 22, bottom: 48 },
        xAxis: numericX ? { type: "value" } : { type: "category", data: groups.map(format) },
        yAxis: { type: display.scale === "log" ? "log" : "value",
          min: display.minimum ?? undefined, max: display.maximum ?? undefined },
      }),
      ...((hasSplit || pie) && display.legend ? { legend: { top: 4 } } : {}),
      ...(selectableBrush ? { toolbox: { feature: { brush: { type: ["rect", "clear"] } } },
        brush: { toolbox: ["rect", "clear"], xAxisIndex: 0 } } : {}),
      tooltip: { trigger: pie ? "item" : "axis", renderMode: "richText" },
      series: lookup.map((entries, seriesIndex) => ({
        type: pie ? "pie" : kind === "stacked" ? "bar" : kind,
        ...(hasSplit || shapes.some((shape) => shape !== undefined) ? {
          name: (seriesKeys[seriesIndex] ?? []).flatMap((key) => key === undefined ? [] : [format(key)]).join(" / "),
        } : {}),
        ...(kind === "scatter" ? { symbol: symbols[shapes.indexOf(seriesKeys[seriesIndex]?.[1]) % symbols.length] } : {}),
        ...(kind === "stacked" ? { stack: "values" } : {}),
        label: { show: display.labels },
        ...(kind === "donut" ? { radius: ["38%", "68%"] } : {}),
        ...(!pie ? { itemStyle: { color: chartColors[splits.indexOf(seriesKeys[seriesIndex]?.[0]) % chartColors.length] } } : {}),
        barMaxWidth: 52,
        data: entries.map((row, index) => {
          if (!row) return null;
          const number = numeric(row.value);
          const value = number !== null && display.scale === "log" && number <= 0 ? null : number;
          return {
            ...(pie ? { name: format(row.group) } : {}),
            value: kind === "scatter" ? [numericX ? row.group : index, value] : value,
            ...(kind === "scatter" && row.size != null && maxSize > 0 ? {
              symbolSize: 6 + 20 * Math.sqrt(Math.abs(numeric(row.size) ?? 0) / maxSize),
            } : {}),
            ...(selection.has(row) ? { itemStyle: { color: "#963f24" } } : {}),
          };
        }),
      })),
    });
    if (markable) {
      chart.on("click", (event) => {
        const row = lookup[event.seriesIndex ?? 0]?.[event.dataIndex];
        if (row) {
          const input = event.event?.event;
          const modified = input && ("ctrlKey" in input && input.ctrlKey || "metaKey" in input && input.metaKey);
          marking.current([row], modified ? "toggle" : "replace");
        }
      });
    }
    if (selectableBrush) {
      if (brushEnabled) chart.dispatchAction({ type: "takeGlobalCursor", key: "brush", brushOption: { brushType: "rect" } });
      let brushRows: ResultRow[] = [];
      let additive = false;
      chart.getZr().on("mousedown", (event) => {
        const input = event.event;
        additive = Boolean("ctrlKey" in input && input.ctrlKey || "metaKey" in input && input.metaKey);
        brushRows = [];
      });
      chart.on("brushSelected", (raw) => {
        const event = raw as { batch: { selected: { seriesIndex: number; dataIndex: number[] }[] }[] };
        brushRows = event.batch.flatMap((batch) => batch.selected.flatMap((series) =>
          series.dataIndex.flatMap((index) => lookup[series.seriesIndex]?.[index] ?? [])));
      });
      chart.on("brushEnd", () => {
        if (brushRows.length) marking.current(brushRows, additive ? "add" : "replace");
      });
    }
    return () => { observer.disconnect(); chart.dispose(); };
  }, [rows, kind, markable, markedRows, display, brushEnabled]);

  return <>
    {markable && (kind === "bar" || kind === "scatter") && <button type="button"
      aria-pressed={brushEnabled} onClick={() => setBrushEnabled(!brushEnabled)}>Brush selection</button>}
    <div className="query-chart" aria-label="Group summary chart" role="img" ref={container} />
  </>;
}
