import React, { useState } from "react";
import { AlertTriangle, Clock, Minus, Plus, ShoppingBag, Store, Trash2 } from "lucide-react";
import { api } from "../services/api";
import { useAuth } from "../store/AuthContext";
import type { OrderPreview } from "../types";

interface CartPanelProps {
  onPreviewReady: (preview: OrderPreview) => void;
}

const DietDot: React.FC<{ vegType: string; jainFriendly: boolean }> = ({ vegType, jainFriendly }) => {
  const borderOnly =
    vegType === "veg"
      ? jainFriendly
        ? "border-amber-500"
        : "border-emerald-600"
      : vegType === "egg"
      ? "border-yellow-500"
      : "border-rose-600";
  const fillOnly =
    vegType === "veg"
      ? jainFriendly
        ? "bg-amber-500"
        : "bg-emerald-600"
      : vegType === "egg"
      ? "bg-yellow-500"
      : "bg-rose-600";
  return (
    <span
      title={jainFriendly ? "Jain Friendly" : vegType}
      className={`inline-flex h-3.5 w-3.5 shrink-0 items-center justify-center rounded-[3px] border ${borderOnly} bg-white`}
    >
      <span className={`h-1.5 w-1.5 rounded-full ${fillOnly}`} />
    </span>
  );
};

export const CartPanel: React.FC<CartPanelProps> = ({ onPreviewReady }) => {
  const { cart, refreshCart } = useAuth();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const updateQty = async (dishId: string, quantity: number) => {
    setBusy(true);
    setError(null);
    try {
      await api.put(`/api/cart/items/${dishId}`, { quantity });
      await refreshCart();
    } catch (err: any) {
      setError(err?.response?.data?.detail || "Failed to update cart item.");
    } finally {
      setBusy(false);
    }
  };

  const clearCart = async () => {
    setBusy(true);
    setError(null);
    try {
      await api.delete("/api/cart");
      await refreshCart();
    } catch (err: any) {
      setError(err?.response?.data?.detail || "Failed to clear cart.");
    } finally {
      setBusy(false);
    }
  };

  const handlePreview = async () => {
    setBusy(true);
    setError(null);
    try {
      const res = await api.post<OrderPreview>("/api/orders/preview");
      onPreviewReady(res.data);
    } catch (err: any) {
      setError(err?.response?.data?.detail || "Could not preview order.");
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="flex h-full flex-col rounded-2xl border border-stone-200/90 bg-white p-4 shadow-sm">
      <div className="flex items-center justify-between border-b border-stone-100 pb-3">
        <div className="flex items-center gap-2.5">
          <div className="flex h-8 w-8 items-center justify-center rounded-xl bg-orange-50 text-[#FF5200]">
            <ShoppingBag className="h-4 w-4" />
          </div>
          <div>
            <h2 className="text-sm font-bold text-stone-900">Live Cart</h2>
            {cart && cart.items.length > 0 && (
              <p className="text-[11px] text-stone-500">{cart.items.length} item(s)</p>
            )}
          </div>
        </div>
        {cart && cart.items.length > 0 && (
          <button
            onClick={clearCart}
            disabled={busy}
            className="rounded-lg px-2 py-1 text-xs font-medium text-stone-500 hover:bg-rose-50 hover:text-rose-600 transition-colors cursor-pointer"
          >
            Clear all
          </button>
        )}
      </div>

      {error && (
        <div className="mt-3 rounded-xl border border-rose-200 bg-rose-50 p-2.5 text-xs text-rose-700">
          {error}
        </div>
      )}

      {!cart || cart.items.length === 0 ? (
        <div className="flex flex-1 flex-col items-center justify-center py-10 text-center">
          <div className="mb-3 flex h-14 w-14 items-center justify-center rounded-2xl bg-orange-50 text-[#FF5200]/70">
            <ShoppingBag className="h-7 w-7" />
          </div>
          <p className="text-sm font-semibold text-stone-800">Your cart is empty</p>
          <p className="mt-1 max-w-[200px] text-xs text-stone-500">
            Ask Genie for dishes or pick from a category to start ordering.
          </p>
        </div>
      ) : (
        <>
          <div className="mt-3 flex-1 space-y-2.5 overflow-y-auto pr-1">
            {cart.restaurant_name && (
              <div className="rounded-xl border border-orange-100 bg-orange-50/60 p-3">
                <div className="flex items-center gap-1.5 text-[11px] font-medium text-[#FF5200]">
                  <Store className="h-3.5 w-3.5" />
                  <span>Ordering from</span>
                </div>
                <p className="mt-0.5 text-sm font-bold text-stone-900">{cart.restaurant_name}</p>
                {cart.estimated_delivery_minutes && (
                  <p className="mt-1 flex items-center gap-1.5 text-xs font-medium text-emerald-700">
                    <Clock className="h-3.5 w-3.5" />
                    ETA ~{cart.estimated_delivery_minutes} mins
                    {!cart.eta_is_exact && " (est.)"}
                  </p>
                )}
              </div>
            )}

            {cart.warnings.map((w, i) => (
              <div
                key={i}
                className="flex items-start gap-2 rounded-xl border border-amber-200 bg-amber-50 p-2.5 text-xs text-amber-800"
              >
                <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-amber-600" />
                <span>{w}</span>
              </div>
            ))}

            {cart.items.map((item) => (
              <div
                key={item.id}
                className="rounded-xl border border-stone-200/80 bg-stone-50/70 p-3 transition-colors hover:border-orange-200"
              >
                <div className="flex items-start justify-between gap-2">
                  <div className="flex items-start gap-2 min-w-0">
                    <div className="mt-1">
                      <DietDot vegType={item.veg_type} jainFriendly={item.jain_friendly} />
                    </div>
                    <div className="min-w-0">
                      <p className="text-sm font-semibold text-stone-900 leading-snug">{item.dish_name}</p>
                      <p className="mt-0.5 text-xs text-stone-500">₹{item.unit_price.toFixed(0)} each</p>
                    </div>
                  </div>
                  <span className="shrink-0 text-sm font-bold text-stone-900">₹{item.subtotal.toFixed(0)}</span>
                </div>

                <div className="mt-2.5 flex items-center justify-end gap-1.5">
                  <button
                    onClick={() => updateQty(item.dish_id, item.quantity - 1)}
                    disabled={busy}
                    aria-label="Decrease quantity"
                    className="rounded-lg border border-stone-200 bg-white p-1 text-stone-700 hover:bg-stone-100 cursor-pointer"
                  >
                    <Minus className="h-3 w-3" />
                  </button>
                  <span className="w-6 text-center text-xs font-bold text-stone-900">{item.quantity}</span>
                  <button
                    onClick={() => updateQty(item.dish_id, item.quantity + 1)}
                    disabled={busy}
                    aria-label="Increase quantity"
                    className="rounded-lg border border-stone-200 bg-white p-1 text-stone-700 hover:bg-stone-100 cursor-pointer"
                  >
                    <Plus className="h-3 w-3" />
                  </button>
                  <button
                    onClick={() => updateQty(item.dish_id, 0)}
                    disabled={busy}
                    aria-label="Remove item"
                    className="ml-1 rounded-lg p-1 text-stone-400 hover:bg-rose-50 hover:text-rose-600 cursor-pointer"
                  >
                    <Trash2 className="h-3.5 w-3.5" />
                  </button>
                </div>
              </div>
            ))}
          </div>

          <div className="mt-4 space-y-2 rounded-xl border border-stone-200/80 bg-stone-50 p-3 text-xs">
            <div className="flex justify-between text-stone-600">
              <span>Subtotal</span>
              <span className="font-medium text-stone-900">₹{cart.subtotal.toFixed(2)}</span>
            </div>
            <div className="flex justify-between text-stone-600">
              <span>Delivery Fee</span>
              <span className="font-semibold text-emerald-600">
                {cart.delivery_fee === 0 ? "FREE" : `₹${cart.delivery_fee.toFixed(2)}`}
              </span>
            </div>
            <div className="flex justify-between border-t border-stone-200 pt-2 text-sm font-bold text-stone-900">
              <span>Total</span>
              <span className="text-[#FF5200]">₹{cart.total_amount.toFixed(2)}</span>
            </div>
            <button
              onClick={handlePreview}
              disabled={busy}
              className="mt-1 w-full rounded-xl bg-[#FF5200] px-4 py-2.5 text-sm font-bold text-white shadow-md shadow-orange-500/20 hover:bg-[#e54900] disabled:opacity-50 transition-all cursor-pointer"
            >
              {busy ? "Preparing Preview..." : "Preview & Confirm Order"}
            </button>
          </div>
        </>
      )}
    </div>
  );
};
