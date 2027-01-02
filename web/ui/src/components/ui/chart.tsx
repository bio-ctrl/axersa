import * as React from "react";
import * as RechartsPrimitive from "recharts";
import { cn } from "@/lib/utils";

export type ChartConfig = {
  [key: string]: {
    label?: React.ReactNode;
    icon?: React.ComponentType;
    color?: string;
  };
};

const ChartContext = React.createContext<{ config: ChartConfig } | null>(null);

function useChart() {
  const context = React.useContext(ChartContext);
  if (!context) throw new Error("Chart components must be used inside ChartContainer.");
  return context;
}

function ChartStyle({ id, config }: { id: string; config: ChartConfig }) {
  const entries = Object.entries(config).filter(([, value]) => value.color);
  if (!entries.length) return null;
  return (
    <style
      dangerouslySetInnerHTML={{
        __html: entries.map(([key, value]) => {
          const escaped = key.replace(/[^a-zA-Z0-9_-]/g, "");
          return `[data-chart="${id}"]{--color-${escaped}:${value.color};}`;
        }).join("\n")
      }}
    />
  );
}

export function ChartContainer({
  id,
  config,
  className,
  children,
  ...props
}: React.HTMLAttributes<HTMLDivElement> & {
  id: string;
  config: ChartConfig;
  children: React.ReactElement;
}) {
  return (
    <ChartContext.Provider value={{ config }}>
      <div
        data-slot="chart"
        data-chart={id}
        className={cn("flex aspect-video w-full justify-center text-xs [&_.recharts-cartesian-axis-tick_text]:fill-muted-foreground [&_.recharts-cartesian-grid_line]:stroke-border/70 [&_.recharts-tooltip-cursor]:stroke-border [&_.recharts-dot]:stroke-background [&_.recharts-layer]:outline-none [&_.recharts-surface]:outline-none", className)}
        {...props}
      >
        <ChartStyle id={id} config={config} />
        <RechartsPrimitive.ResponsiveContainer>{children}</RechartsPrimitive.ResponsiveContainer>
      </div>
    </ChartContext.Provider>
  );
}

export function ChartTooltipContent({
  active,
  payload,
  label,
  className,
  indicator = "line"
}: {
  active?: boolean;
  payload?: Array<{ dataKey?: string; name?: string; value?: string | number; color?: string; payload?: Record<string, unknown> }>;
  label?: React.ReactNode;
  className?: string;
  indicator?: "line" | "dot" | "dashed";
}) {
  const { config } = useChart();
  if (!active || !payload?.length) return null;
  return (
    <div className={cn("min-w-36 rounded-lg border bg-popover px-3 py-2 text-xs text-popover-foreground shadow-md", className)}>
      {label !== undefined && <p className="mb-2 font-medium text-muted-foreground">{label}</p>}
      <div className="grid gap-2">
        {payload.map((item, index) => {
          const key = String(item.dataKey || item.name || index);
          const itemConfig = config[key];
          return (
            <div key={key} className="flex items-center gap-2">
              <span
                className={cn("h-2.5 w-2.5 shrink-0 rounded-full", indicator === "line" && "h-0.5 w-3 rounded-none", indicator === "dashed" && "h-0.5 w-3 rounded-none border-t border-dashed bg-transparent")}
                style={{ backgroundColor: indicator === "dashed" ? "transparent" : item.color || itemConfig?.color || "currentColor", borderColor: item.color || itemConfig?.color }}
              />
              <span className="text-muted-foreground">{itemConfig?.label || item.name || key}</span>
              <span className="ml-auto font-mono font-medium tabular-nums">{item.value ?? "—"}</span>
            </div>
          );
        })}
      </div>
    </div>
  );
}
