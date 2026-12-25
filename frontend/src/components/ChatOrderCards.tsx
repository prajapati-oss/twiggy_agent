import React, { useState } from "react";
import { AlertTriangle, CheckCircle2, Clock, MapPin, Package, ShieldCheck, Truck } from "lucide-react";
import { api } from "../services/api";
import type { Order, OrderPreview, ToolTrace } from "../types";

const LIFECYCLE = ["PLACED", "ACCEPTED", "PREPARING", "OUT_FOR_DELIVERY", "DELIVERED"];

export function extractPreviewFromTraces(traces?: ToolTrace[] | null): OrderPreview | null {
  if (!traces) return null;
  // If place_order already succeeded in the same turn, don't show preview card
  if (traces.some((t) => t.tool === "place_order" && t.status === "ok")) return null;
  for (let i = traces.length - 1; i >= 0; i--) {
    const t = traces[i];
    if (t.tool === "preview_order" && t.status === "ok" && t.result && typeof t.result === "object") {
      const r = t.result as OrderPreview;
      if (r.confirmation_id) return r;
    }
  }
  return null;
}

export function extractOrderStatusFromTraces(traces?: ToolTrace[] | null): Partial<Order> | null {
  if (!traces) return null;
  for (let i = traces.length - 1; i >= 0; i--) {
    const t = traces[i];
    if (
      (t.tool === "track_order" || t.tool === "place_order") &&
      t.status === "ok" &&
      t.result &&
      typeof t.result === "object"
    ) {
      const r = t.result as Partial<Order>;
      if (r.id && r.order_status) return r;
    }
  }
  return null;
}

export const ChatPreviewCard: React.FC<{
  preview: OrderPreview;
  conversationId: string;
  onOrderPlaced: (message: string) => Promise<void>;
}> = ({ preview, conversationId, onOrderPlaced }) => {
  const [hvChecked, setHvChecked] = useState(false);
  const [busy, setBusy] = useState(false);
  const [done, setDone] = useState(false);
  const [error, setError] = useState<string | null>(null);

  if (done) return null;

  const handleConfirm = async () => {
    setBusy(true);
    setError(null);
    try {
      const res = await api.post<{ message: string }>(`/api/chat/conversations/${conversationId}/confirm`, {
        confirmation_id: preview.confirmation_id,
        high_value_confirmed: preview.requires_high_value_confirmation ? hvChecked : false,
      });
      setDone(true);
      await onOrderPlaced(res.data.message);
    } catch (err: any) {
      setError(err?.response?.data?.detail || "Could not confirm order.");
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="mt-3 rounded-2xl border border-orange-200 bg-gradient-to-br from-orange-50/80 to-white p-4 shadow-xs">
      <div className="flex items-center justify-between border-b border-orange-100 pb-2.5">
        <div className="flex items-center gap-2">
          <ShieldCheck className="h-4 w-4 text-[#FF5200]" />
          <span className="text-xs font-extrabold uppercase tracking-wide text-stone-900">
            Order Confirmation Card
          </span>
        </div>
        <span className="rounded-md bg-white px-2 py-0.5 font-mono text-[10px] font-semibold text-stone-500 border border-stone-200">
          {preview.confirmation_id}
        </span>
      </div>

      <div className="mt-2.5 space-y-1.5 text-xs text-stone-700">
        <p className="font-bold text-stone-900">{preview.restaurant_name}</p>
        <p className="flex items-center gap-1.5 text-stone-500">
          <MapPin className="h-3.5 w-3.5 text-[#FF5200]" />
          {preview.delivery_address}
        </p>
        <p className="flex items-center gap-1.5 font-semibold text-emerald-700">
          <Clock className="h-3.5 w-3.5" />
          Estimated Delivery: ~{preview.estimated_delivery_minutes} mins
        </p>
      </div>

      {preview.requires_high_value_confirmation && (
        <label className="mt-3 flex items-start gap-2 rounded-xl border border-amber-200 bg-amber-50 p-2.5 text-xs text-amber-900 cursor-pointer">
          <input
            type="checkbox"
            checked={hvChecked}
            onChange={(e) => setHvChecked(e.target.checked)}
            className="mt-0.5 accent-[#FF5200]"
          />
          <span>
            <AlertTriangle className="mr-1 inline h-3.5 w-3.5 text-amber-600" />
            Order exceeds ₹2,000. Check to explicitly confirm.
          </span>
        </label>
      )}

      {error && (
        <div className="mt-2.5 rounded-xl border border-rose-200 bg-rose-50 p-2 text-xs text-rose-700">
          {error}
        </div>
      )}

      <div className="mt-3 flex items-center justify-between border-t border-orange-100 pt-3">
        <div>
          <span className="text-[11px] text-stone-500">Total Payable</span>
          <p className="text-base font-extrabold text-[#FF5200]">₹{preview.total_amount.toFixed(2)}</p>
        </div>
        <button
          type="button"
          onClick={handleConfirm}
          disabled={busy || (preview.requires_high_value_confirmation && !hvChecked)}
          className="flex items-center gap-1.5 rounded-xl bg-emerald-600 px-4 py-2 text-xs font-bold text-white shadow-sm hover:bg-emerald-500 disabled:opacity-50 transition-colors cursor-pointer"
        >
          <CheckCircle2 className="h-4 w-4" />
          {busy ? "Placing..." : "Confirm & Place Order"}
        </button>
      </div>
    </div>
  );
};

export const ChatOrderStatusCard: React.FC<{ order: Partial<Order> }> = ({ order }) => {
  const status = order.order_status || "PLACED";
  const currentIdx = LIFECYCLE.indexOf(status);

  return (
    <div className="mt-3 rounded-2xl border border-stone-200 bg-stone-50/80 p-4">
      <div className="flex items-center justify-between border-b border-stone-200/80 pb-2.5">
        <div className="flex items-center gap-2">
          {status === "DELIVERED" ? (
            <Package className="h-4 w-4 text-emerald-600" />
          ) : (
            <Truck className="h-4 w-4 text-[#FF5200]" />
          )}
          <span className="text-xs font-bold text-stone-900">
            {order.restaurant_name || "Order"} ·{" "}
            <span className="font-mono text-[#FF5200]">{order.id}</span>
          </span>
        </div>
        <span
          className={`rounded-full px-2.5 py-0.5 text-[10px] font-bold ${
            status === "DELIVERED"
              ? "bg-emerald-100 text-emerald-700"
              : status === "CANCELLED"
              ? "bg-rose-100 text-rose-700"
              : "bg-orange-100 text-[#FF5200]"
          }`}
        >
          {status.replace(/_/g, " ")}
        </span>
      </div>

      {status !== "CANCELLED" && (
        <div className="mt-3 grid grid-cols-5 gap-1.5">
          {LIFECYCLE.map((step, idx) => {
            const done = idx <= currentIdx;
            return (
              <div key={step} className="flex flex-col items-center text-center">
                <div
                  className={`h-1.5 w-full rounded-full ${
                    done ? "bg-emerald-500" : "bg-stone-200"
                  }`}
                />
                <span
                  className={`mt-1.5 text-[9px] leading-tight ${
                    done ? "font-bold text-emerald-700" : "text-stone-400"
                  }`}
                >
                  {step.replace(/_/g, " ")}
                </span>
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
};
