import React, { useState } from "react";
import { CheckCircle2, ChevronDown, ChevronRight, Loader2, Wrench, XCircle } from "lucide-react";
import type { ToolTrace } from "../types";

const TOOL_LABELS: Record<string, string> = {
  search_restaurants: "Searching restaurants",
  get_menu: "Retrieving restaurant menu",
  add_to_cart: "Adding dish to cart",
  update_cart_item: "Updating cart item",
  view_cart: "Checking current cart",
  preview_order: "Generating order preview",
  place_order: "Placing order",
  track_order: "Checking order status",
  cancel_order: "Cancelling order",
};

export const ToolTraceList: React.FC<{ traces: ToolTrace[]; defaultOpen?: boolean }> = ({
  traces,
  defaultOpen = false,
}) => {
  const isRunning = traces.some((t) => t.status === "running");
  const [open, setOpen] = useState(defaultOpen || isRunning);

  if (!traces || traces.length === 0) return null;

  const totalMs = traces.reduce((acc, t) => acc + (t.duration_ms || 0), 0);
  const hasError = traces.some((t) => t.status === "error");

  return (
    <div className="mb-3 rounded-xl border border-orange-200/70 bg-orange-50/60 text-xs overflow-hidden">
      <button
        type="button"
        onClick={() => setOpen((v) => !v)}
        className="flex w-full items-center justify-between gap-2 px-3 py-2 text-left hover:bg-orange-100/50 transition-colors cursor-pointer"
      >
        <div className="flex items-center gap-2 text-stone-700">
          {isRunning ? (
            <Loader2 className="h-3.5 w-3.5 animate-spin text-[#FF5200]" />
          ) : hasError ? (
            <XCircle className="h-3.5 w-3.5 text-rose-500" />
          ) : (
            <Wrench className="h-3.5 w-3.5 text-[#FF5200]" />
          )}
          <span className="font-medium">
            {isRunning
              ? "Running Genie tools..."
              : `${traces.length} tool${traces.length > 1 ? "s" : ""} executed`}
          </span>
        </div>
        <div className="flex items-center gap-2 text-[11px] text-stone-500">
          {totalMs > 0 && <span className="font-mono">{totalMs.toFixed(0)}ms</span>}
          {open ? <ChevronDown className="h-3.5 w-3.5" /> : <ChevronRight className="h-3.5 w-3.5" />}
        </div>
      </button>

      {(open || isRunning) && (
        <div className="space-y-1 border-t border-orange-200/60 bg-white/80 px-2.5 py-2">
          {traces.map((t, idx) => (
            <div
              key={`${t.tool}-${idx}`}
              className="flex items-center justify-between gap-2 rounded-lg bg-stone-50 px-2.5 py-1.5"
            >
              <div className="flex items-center gap-2 min-w-0">
                {t.status === "running" && <Loader2 className="h-3.5 w-3.5 shrink-0 animate-spin text-[#FF5200]" />}
                {t.status === "ok" && <CheckCircle2 className="h-3.5 w-3.5 shrink-0 text-emerald-600" />}
                {t.status === "error" && <XCircle className="h-3.5 w-3.5 shrink-0 text-rose-500" />}
                <span className="truncate font-medium text-stone-700">{TOOL_LABELS[t.tool] || t.tool}</span>
              </div>
              {t.duration_ms !== undefined && (
                <span className="shrink-0 font-mono text-[11px] text-stone-400">{t.duration_ms}ms</span>
              )}
            </div>
          ))}
        </div>
      )}
    </div>
  );
};
