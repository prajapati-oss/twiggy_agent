import React, { useState } from "react";
import { AlertTriangle, CheckCircle2, Clock, MapPin, X } from "lucide-react";
import { api } from "../services/api";
import { useAuth } from "../store/AuthContext";
import type { Order, OrderPreview } from "../types";

interface OrderConfirmModalProps {
  preview: OrderPreview | null;
  conversationId?: string | null;
  onClose: () => void;
  onOrderPlaced: (order: Order) => void;
}

export const OrderConfirmModal: React.FC<OrderConfirmModalProps> = ({
  preview,
  conversationId,
  onClose,
  onOrderPlaced,
}) => {
  const { refreshCart } = useAuth();
  const [hvChecked, setHvChecked] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  if (!preview) return null;

  const handleConfirm = async () => {
    setSubmitting(true);
    setError(null);
    try {
      let order: Order;
      if (conversationId) {
        const res = await api.post<{ order: Order }>(`/api/chat/conversations/${conversationId}/confirm`, {
          confirmation_id: preview.confirmation_id,
          high_value_confirmed: preview.requires_high_value_confirmation ? hvChecked : false,
        });
        order = res.data.order;
      } else {
        const res = await api.post<Order>("/api/orders", {
          confirmation_id: preview.confirmation_id,
          high_value_confirmed: preview.requires_high_value_confirmation ? hvChecked : false,
        });
        order = res.data;
      }
      await refreshCart();
      onOrderPlaced(order);
    } catch (err: any) {
      setError(err?.response?.data?.detail || "Failed to place order.");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/70 p-4 backdrop-blur-sm">
      <div className="w-full max-w-lg rounded-2xl border border-slate-800 bg-slate-900 p-6 shadow-2xl">
        <div className="flex items-center justify-between border-b border-slate-800 pb-3">
          <div>
            <h3 className="text-lg font-semibold text-slate-100">Confirm Your Order</h3>
            <p className="font-mono text-xs text-slate-400">ID: {preview.confirmation_id}</p>
          </div>
          <button onClick={onClose} className="rounded-lg p-1 text-slate-400 hover:bg-slate-800 cursor-pointer">
            <X className="h-5 w-5" />
          </button>
        </div>

        <div className="mt-4 space-y-3 text-sm">
          <div className="rounded-xl bg-slate-950/70 p-3 space-y-1">
            <p className="font-medium text-slate-100">{preview.restaurant_name}</p>
            <p className="flex items-center gap-1.5 text-xs text-slate-400">
              <MapPin className="h-3.5 w-3.5 text-amber-400" />
              {preview.delivery_address}
            </p>
            <p className="flex items-center gap-1.5 text-xs text-emerald-400">
              <Clock className="h-3.5 w-3.5" />
              Estimated Delivery: {preview.estimated_delivery_minutes} mins
            </p>
          </div>

          <div className="max-h-44 space-y-1.5 overflow-y-auto rounded-xl border border-slate-800 p-3">
            {preview.items.map((item) => (
              <div key={item.id} className="flex justify-between text-slate-300">
                <span>
                  {item.dish_name} × {item.quantity}
                </span>
                <span>₹{item.subtotal.toFixed(2)}</span>
              </div>
            ))}
          </div>

          <div className="flex justify-between border-t border-slate-800 pt-2 text-base font-semibold text-slate-100">
            <span>Total Amount</span>
            <span>₹{preview.total_amount.toFixed(2)}</span>
          </div>

          {preview.requires_high_value_confirmation && (
            <label className="flex items-start gap-2.5 rounded-xl border border-amber-500/40 bg-amber-500/10 p-3 text-xs text-amber-200 cursor-pointer">
              <input
                type="checkbox"
                checked={hvChecked}
                onChange={(e) => setHvChecked(e.target.checked)}
                className="mt-0.5 accent-amber-500"
              />
              <span>
                <AlertTriangle className="mr-1 inline h-3.5 w-3.5 text-amber-400" />
                This order exceeds ₹2,000. I explicitly confirm placing this high-value order.
              </span>
            </label>
          )}

          {error && (
            <div className="rounded-xl border border-rose-500/40 bg-rose-500/10 p-2.5 text-xs text-rose-300">
              {error}
            </div>
          )}
        </div>

        <div className="mt-5 flex justify-end gap-3">
          <button
            onClick={onClose}
            disabled={submitting}
            className="rounded-xl border border-slate-700 px-4 py-2 text-sm text-slate-300 hover:bg-slate-800 cursor-pointer"
          >
            Cancel
          </button>
          <button
            onClick={handleConfirm}
            disabled={submitting || (preview.requires_high_value_confirmation && !hvChecked)}
            className="flex items-center gap-1.5 rounded-xl bg-emerald-500 px-4 py-2 text-sm font-semibold text-slate-950 hover:bg-emerald-400 disabled:opacity-50 cursor-pointer"
          >
            <CheckCircle2 className="h-4 w-4" />
            {submitting ? "Placing Order..." : "Confirm & Place Order"}
          </button>
        </div>
      </div>
    </div>
  );
};
