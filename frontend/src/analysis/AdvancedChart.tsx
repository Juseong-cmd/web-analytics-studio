import { useEffect, useRef, useState } from "react";
import { init, use, type EChartsCoreOption } from "echarts/core";
import { BarChart as Bars, BoxplotChart, HeatmapChart, LineChart, TreemapChart } from "echarts/charts";
import { BrushComponent, GridComponent, ToolboxComponent, LegendComponent, TooltipComponent, VisualMapComponent } from "echarts/components";
import { CanvasRenderer } from "echarts/renderers";
import { BarChart, chartColors } from "./BarChart";
import { binLabel, numberValue, defaultDisplay, displayCell, type ChartDisplay, type ResultRow, type Visualization } from "./api";

use([Bars, BrushComponent, ToolboxComponent, BoxplotChart, HeatmapChart, LineChart, TreemapChart, GridComponent, LegendComponent,
  TooltipComponent, VisualMapComponent, CanvasRenderer]);

type ChartProps = { chart: Visualization; rows: ResultRow[]; marked: (row: ResultRow) => boolean;
  onMark: (rows: ResultRow[], mode: "toggle" | "replace" | "add") => void; markable: boolean };

export function AdvancedChart(props: ChartProps) {
  const { chart, rows } = props;
  const display = chart.display ?? defaultDisplay;
  if (chart.kind === "trellis") {
    const splits = [...new Set(rows.map((row) => row.split ?? null))];
    const values = rows.flatMap((row) => {
      const value = numberValue(row.value);
      return value === null || display.scale === "log" && value <= 0 ? [] : [value];
    });
    const minimum = Math.min(...(display.scale === "log" ? values : [0, ...values]));
    const maximum = Math.max(...values);
    const sharedScale: ChartDisplay = { ...display,
      minimum: display.minimum ?? (Number.isFinite(minimum) && minimum < maximum ? minimum : null),
      maximum: display.maximum ?? (Number.isFinite(maximum) && maximum > minimum ? maximum : null),
    };
    return <div className="trellis-grid">{splits.map((split) =>
      <section key={JSON.stringify(split)} aria-label={displayCell(split)}>
        <h3>{displayCell(split)}</h3>
        <BarChart kind="bar" display={sharedScale} rows={rows.filter((row) => (row.split ?? null) === split)}
          markable={props.markable} marked={props.marked} onMark={props.onMark} />
      </section>)}</div>;
  }
  return <AdvancedCanvas {...props} />;
}

function AdvancedCanvas({ chart, rows, marked, onMark, markable }: ChartProps) {
  const node = useRef<HTMLDivElement>(null);
  const [brushEnabled, setBrushEnabled] = useState(false);
  const canBrush = markable && chart.kind === "histogram";
  const mark = useRef(onMark);
  mark.current = onMark;
  const display = chart.display ?? defaultDisplay;
  const marks = JSON.stringify(rows.map(marked));

  useEffect(() => {
    if (!node.current) return;
    const instance = init(node.current);
    const observer = new ResizeObserver(() => instance.resize());
    observer.observe(node.current);
    const format = (value: ResultRow["group"]) => value === null && display.null_display === "blank" ? "" : displayCell(value);
    const selected: boolean[] = JSON.parse(marks);
    const style = (index: number) => selected[index] ? { color: "#963f24", borderColor: "#963f24", borderWidth: 2 } : undefined;
    const tooltip = { renderMode: "richText" };
    const label = { show: display.labels };
    const grid = { top: 40, left: 75, right: 30, bottom: 58 };
    const groups = [...new Set(rows.map((row) => row.group))];
    const xAxis = { type: "category", data: groups.map(format) };
    const scaled = (value: ResultRow["value"] | undefined) => {
      const number = numberValue(value);
      return number !== null && display.scale === "log" && number <= 0 ? null : number;
    };
    const yAxis = { type: display.scale === "log" ? "log" : "value",
      min: display.minimum ?? undefined, max: display.maximum ?? undefined };
    let displayed = rows;
    let option: EChartsCoreOption;
    if (chart.kind === "heatmap") {
      const splits = [...new Set(rows.map((row) => row.split ?? null))];
      displayed = rows.filter((row) => numberValue(row.value) !== null);
      const values = displayed.map((row) => numberValue(row.value)!);
      const min = values.length ? Math.min(...values) : 0;
      const max = values.length ? Math.max(...values) : 1;
      option = { grid, xAxis, yAxis: { type: "category", data: splits.map(format) },
        visualMap: { min, max: min === max ? max + 1 : max, show: display.legend, orient: "horizontal", bottom: 0, left: "center",
          inRange: { color: ["#e8effc", chartColors[0]] } },
        series: [{ type: "heatmap", label: { ...label, formatter: ({ value }: { value: number[] }) => String(value[2]) },
          data: displayed.map((row) => ({ value: [groups.indexOf(row.group), splits.indexOf(row.split ?? null), numberValue(row.value)],
            itemStyle: style(rows.indexOf(row)) })) }] };
    } else if (chart.kind === "treemap") {
      displayed = rows.filter((row) => (numberValue(row.value) ?? 0) > 0);
      option = { series: [{ type: "treemap", roam: false, nodeClick: false, breadcrumb: { show: false }, label,
        data: displayed.map((row, index) => ({ id: String(index), name: format(row.group), value: numberValue(row.value), itemStyle: style(rows.indexOf(row)) })) }] };
    } else if (chart.kind === "boxplot") {
      option = { grid, xAxis: { ...xAxis, data: rows.map((row) => chart.query.group_by ? format(row.group) : "All rows") },
        yAxis: { type: "value" }, series: [{ type: "boxplot", data: rows.map((row, index) => ({ value: row.box, itemStyle: style(index) })) }] };
    } else if (chart.kind === "histogram") {
      option = { grid, xAxis: { ...xAxis, data: rows.map(binLabel) }, yAxis: { type: "value" },
        series: [{ type: "bar", label, barCategoryGap: "0%",
          data: rows.map((row, index) => ({ value: numberValue(row.value), itemStyle: style(index) })) }] };
    } else {
      const data = (field: "value" | "comparison") => rows.map((row, index) => ({ value: scaled(row[field]), itemStyle: style(index) }));
      option = { grid, xAxis, yAxis, legend: { show: display.legend }, series: [
        { type: "bar", name: chart.query.expression ? "Expression" : chart.query.measure ?? "Count rows", label, data: data("value") },
        { type: "line", name: `Sum of ${chart.query.comparison_measure}`, label, data: data("comparison") },
      ] };
    }
    instance.setOption({ animation: false, color: chartColors, tooltip, ...option,
      ...(canBrush ? { brush: { toolbox: ["lineX", "clear"], xAxisIndex: 0 }, toolbox: { feature: { brush: { type: ["lineX", "clear"] } } } } : {}),
    });
    if (canBrush) {
      if (brushEnabled) instance.dispatchAction({ type: "takeGlobalCursor", key: "brush", brushOption: { brushType: "lineX" } });
      let selectedBins: ResultRow[] = [];
      instance.on("brushSelected", (raw) => {
        const event = raw as { batch: { selected: { dataIndex: number[] }[] }[] };
        selectedBins = event.batch.flatMap((batch) => batch.selected.flatMap((series) =>
          series.dataIndex.flatMap((index) => displayed[index] ?? [])));
      });
      instance.on("brushEnd", () => {
        if (selectedBins.length) mark.current(selectedBins, "replace");
      });
    }
    if (markable) instance.on("click", (event) => {
      const index = chart.kind === "treemap" && event.data && typeof event.data === "object" && "id" in event.data
        ? Number(event.data.id) : event.dataIndex;
      const row = displayed[index];
      if (row) mark.current([row], "toggle");
    });
    return () => { observer.disconnect(); instance.dispose(); };
  }, [chart.kind, chart.query.group_by, chart.query.measure, chart.query.comparison_measure,
    chart.query.expression, rows, display, markable, marks, canBrush, brushEnabled]);

  return <>
    {canBrush && <button type="button" aria-pressed={brushEnabled} onClick={() => setBrushEnabled(!brushEnabled)}>
      Brush histogram
    </button>}
    <div ref={node} className="query-chart" role="img" aria-label={chart.kind + " chart"} />
  </>;
}
