import { useEffect, useRef } from "react";
import { init, use } from "echarts/core";
import { BarChart as Series } from "echarts/charts";
import { GridComponent, TooltipComponent } from "echarts/components";
import { CanvasRenderer } from "echarts/renderers";
import { displayCell, type QueryResult } from "./api";

use([Series, GridComponent, TooltipComponent, CanvasRenderer]);

export function BarChart({ rows }: { rows: QueryResult["rows"] }) {
  const container = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!container.current) return;
    const chart = init(container.current);
    const observer = new ResizeObserver(() => chart.resize());
    observer.observe(container.current);
    chart.setOption({
      animation: false,
      grid: { top: 24, left: 64, right: 22, bottom: 48 },
      tooltip: { trigger: "axis", renderMode: "richText" },
      xAxis: { type: "category", data: rows.map((row) => displayCell(row.group)) },
      yAxis: { type: "value" },
      series: [{
        type: "bar", barMaxWidth: 52, itemStyle: { color: "#1b6266" },
        data: rows.map(({ value }) => {
          if (value === null || typeof value === "boolean" || value === "") return null;
          const number = Number(value);
          return Number.isFinite(number) ? number : null;
        }),
      }],
    });
    return () => {
      observer.disconnect();
      chart.dispose();
    };
  }, [rows]);

  return <div className="query-chart" aria-label="Group summary chart" role="img" ref={container} />;
}
