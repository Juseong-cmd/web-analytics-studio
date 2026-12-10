import * as echarts from "echarts/core";
import { ScatterChart } from "echarts/charts";
import { BrushComponent, GridComponent, ToolboxComponent, TooltipComponent } from "echarts/components";
import { CanvasRenderer } from "echarts/renderers";

echarts.use([ScatterChart, BrushComponent, GridComponent, ToolboxComponent, TooltipComponent, CanvasRenderer]);

const status = document.querySelector("#status");
const element = document.querySelector("#chart");
const data = Array.from({ length: 186 }, (_, index) => {
  const region = index % 31;
  const source = Math.floor(index / 31);
  return [region, 20 + (region * 17 + source * 13) % 180, `region-${region}:source-${source}`];
});

const chart = echarts.init(element);
chart.on("click", ({ data: point }) => {
  status.textContent = `Selected ${point[2]}`;
});
chart.on("brushSelected", ({ batch }) => {
  const indices = batch[0]?.selected[0]?.dataIndex ?? [];
  status.textContent = `Brush selected ${indices.map((index) => data[index][2]).join(", ")}`;
});

const option = {
  animation: false,
  grid: { top: 20, left: 70, right: 30, bottom: 45 },
  xAxis: { min: -1, max: 31, name: "Region" },
  yAxis: { min: 0, max: 220, name: "Use" },
  tooltip: { trigger: "item", renderMode: "richText" },
  brush: { toolbox: ["rect", "clear"], xAxisIndex: 0, throttleType: "debounce", throttleDelay: 0 },
  toolbox: { top: 0, feature: { brush: { type: ["rect", "clear"] } } },
  series: [{ type: "scatter", symbolSize: 8, itemStyle: { color: "#1b6266" }, data }],
};

function measureRender() {
  return new Promise((resolve) => {
    const start = performance.now();
    const finished = () => {
      chart.off("finished", finished);
      requestAnimationFrame(() => requestAnimationFrame(() => resolve(performance.now() - start)));
    };
    chart.on("finished", finished);
    chart.setOption(option, { notMerge: true });
  });
}

const initialRender = await measureRender();
status.textContent = "Chart ready";
window.benchmark = {
  initialRender,
  measureRender,
  firstPoint: () => chart.convertToPixel({ seriesIndex: 0 }, data[0].slice(0, 2)),
  enableBrush: () => chart.dispatchAction({ type: "takeGlobalCursor", key: "brush", brushOption: { brushType: "rect" } }),
};
