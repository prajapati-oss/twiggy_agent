import React, { useCallback, useEffect, useState } from "react";
import { ArrowLeft, CheckCircle2, Clock, Package, RefreshCw, XCircle } from "lucide-react";
import { Link } from "react-router-dom";
import { api } from "../services/api";
import type { Order } from "../types";

const LIFECYCLE = ["PLACED", "ACCEPTED", "PREPARING", "OUT_FOR_DELIVERY", "DELIVERED"];

export const OrdersPage: React.FC = () => {
  const [orders, setOrders] = useState<Order[]>([]);
  const [loading, setLoading] = useState(true);

  const fetchOrders = useCallback(async () => {
    try {
      const res = await api.get<Order[]>("/api/orders");
      setOrders(res.data);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    fetchOrders();
    const timer = setInterval(fetchOrders, 5000);
    return () => clearInterval(timer);
  }, [fetchOrders]);

  const cancelOrder = async (orderId: string) => {
    await api.post(`/api/orders/${orderId}/cancel`, { reason: "Cancelled by user from Orders page" });
    await fetchOrders();
  };

  return (
    <div className="min-h-screen bg-slate-950 p-4 md:p-8">
      <div className="mx-auto max-w-4xl">
        <div className="mb-6 flex items-center justify-between">
          <div className="flex items-center gap-3">
            <Link to="/" className="inline-flex items-center gap-1.5 text-sm text-slate-400 hover:text-amber-400">
              <ArrowLeft className="h-4 w-4" />
              Genie Chat
            </Link>
            <Link
              to="/browse"
              className="inline-flex items-center gap-1.5 rounded-xl bg-amber-500/15 border border-amber-500/40 px-3 py-1.5 text-xs font-medium text-amber-300 hover:bg-amber-500/25"
            >
              Explore & Order Menu
            </Link>
          </div>
          <button
            onClick={fetchOrders}
            className="inline-flex items-center gap-1.5 rounded-xl border border-slate-800 bg-slate-900 px-3 py-1.5 text-xs text-slate-300 hover:bg-slate-800 cursor-pointer"
          >
            <RefreshCw className="h-3.5 w-3.5" />
            Refresh
          </button>
        </div>

        <h1 className="mb-4 text-xl font-bold text-slate-100">Order History & Live Tracking</h1>

        {loading ? (
          <p className="text-sm text-slate-400">Loading orders...</p>
        ) : orders.length === 0 ? (
          <div className="rounded-2xl border border-slate-800 bg-slate-900/50 p-10 text-center text-slate-400">
            <Package className="mx-auto mb-2 h-8 w-8 opacity-40" />
            <p className="text-sm">No orders placed yet.</p>
          </div>
        ) : (
          <div className="space-y-4">
            {orders.map((o) => {
              const currentIdx = LIFECYCLE.indexOf(o.order_status);
              const canCancel = o.order_status === "PLACED" || o.order_status === "ACCEPTED";
              return (
                <div key={o.id} className="rounded-2xl border border-slate-800 bg-slate-900/70 p-5">
                  <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-800 pb-3">
                    <div>
                      <p className="font-semibold text-slate-100">
                        {o.restaurant_name || o.restaurant_id} · <span className="font-mono text-xs text-amber-400">{o.id}</span>
                      </p>
                      <p className="text-xs text-slate-400">
                        {o.delivery_address} · ETA {o.estimated_delivery_minutes} mins
                      </p>
                    </div>
                    <div className="flex items-center gap-3">
                      <span className="text-base font-bold text-slate-100">₹{o.total_amount.toFixed(2)}</span>
                      {canCancel && (
                        <button
                          onClick={() => cancelOrder(o.id)}
                          className="rounded-lg border border-rose-500/40 bg-rose-500/10 px-2.5 py-1 text-xs text-rose-300 hover:bg-rose-500/20 cursor-pointer"
                        >
                          Cancel
                        </button>
                      )}
                    </div>
                  </div>

                  {o.order_status === "CANCELLED" ? (
                    <div className="mt-3 flex items-center gap-2 text-xs text-rose-400">
                      <XCircle className="h-4 w-4" />
                      Cancelled: {o.cancellation_reason || "Cancelled by user"}
                    </div>
                  ) : (
                    <div className="mt-4 grid grid-cols-5 gap-2">
                      {LIFECYCLE.map((step, idx) => {
                        const done = idx <= currentIdx;
                        return (
                          <div key={step} className="flex flex-col items-center text-center">
                            <div
                              className={`flex h-6 w-6 items-center justify-center rounded-full border text-[10px] ${
                                done
                                  ? "border-emerald-500 bg-emerald-500/20 text-emerald-300"
                                  : "border-slate-700 bg-slate-950 text-slate-500"
                              }`}
                            >
                              {done ? <CheckCircle2 className="h-3.5 w-3.5" /> : <Clock className="h-3 w-3" />}
                            </div>
                            <span className={`mt-1 text-[10px] ${done ? "text-emerald-300 font-medium" : "text-slate-500"}`}>
                              {step.replace(/_/g, " ")}
                            </span>
                          </div>
                        );
                      })}
                    </div>
                  )}

                  <div className="mt-4 border-t border-slate-800/70 pt-3 text-xs text-slate-400 space-y-1">
                    {o.items.map((it) => (
                      <div key={it.id} className="flex justify-between">
                        <span>
                          {it.dish_name_snapshot} × {it.quantity}
                        </span>
                        <span>₹{it.subtotal.toFixed(2)}</span>
                      </div>
                    ))}
                  </div>
                </div>
              );
            })}
          </div>
        )}
      </div>
    </div>
  );
};
