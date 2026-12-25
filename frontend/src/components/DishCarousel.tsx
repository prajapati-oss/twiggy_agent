import React, { useState } from "react";
import { Check, Clock, Flame, Plus, Star } from "lucide-react";
import { api } from "../services/api";
import { getDishImageUrl } from "../utils/foodImages";
import type { ToolTrace } from "../types";

export interface DishCardData {
  id: string;
  name: string;
  price: number;
  veg_type: string;
  jain_friendly?: boolean;
  jain?: boolean;
  spice_level?: number;
  spice?: number;
  prep_minutes?: number;
  prep_mins?: number;
  rating: number;
  allergens?: string[];
  trust_status?: string;
  trust_reason?: string;
}

export function extractDishesFromTraces(traces?: ToolTrace[] | null): DishCardData[] {
  if (!traces || traces.length === 0) return [];
  const seen = new Set<string>();
  const dishes: DishCardData[] = [];

  for (const t of traces) {
    if (t.tool === "get_menu" && t.status === "ok" && t.result && typeof t.result === "object") {
      const rawList = (t.result as { dishes?: DishCardData[] }).dishes;
      if (Array.isArray(rawList)) {
        for (const d of rawList) {
          if (d && d.id && !seen.has(d.id)) {
            seen.add(d.id);
            dishes.push(d);
          }
        }
      }
    }
  }
  return dishes.slice(0, 6);
}

export const DishCarousel: React.FC<{
  dishes: DishCardData[];
  onCartUpdated: () => Promise<void>;
}> = ({ dishes, onCartUpdated }) => {
  const [addingId, setAddingId] = useState<string | null>(null);
  const [addedIds, setAddedIds] = useState<Record<string, boolean>>({});
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  if (!dishes || dishes.length === 0) return null;

  const handleAdd = async (dishId: string) => {
    setAddingId(dishId);
    setErrorMsg(null);
    try {
      await api.post("/api/cart/items", { dish_id: dishId, quantity: 1 });
      await onCartUpdated();
      setAddedIds((prev) => ({ ...prev, [dishId]: true }));
    } catch (err: any) {
      setErrorMsg(err?.response?.data?.detail || "Could not add dish to cart.");
    } finally {
      setAddingId(null);
    }
  };

  return (
    <div className="mt-3 border-t border-stone-200/80 pt-3">
      <p className="mb-2 text-[11px] font-bold uppercase tracking-wider text-stone-500">
        Select a Dish to Order
      </p>
      {errorMsg && (
        <div className="mb-2 rounded-lg border border-rose-200 bg-rose-50 px-2.5 py-1.5 text-xs text-rose-700">
          {errorMsg}
        </div>
      )}
      <div className="grid grid-cols-1 gap-2.5 sm:grid-cols-2 md:grid-cols-3">
        {dishes.map((d) => {
          const isJain = Boolean(d.jain_friendly ?? d.jain);
          const spice = d.spice_level ?? d.spice ?? 0;
          const prep = d.prep_minutes ?? d.prep_mins ?? 15;
          const isAdded = Boolean(addedIds[d.id]);
          const isBusy = addingId === d.id;

          return (
            <div
              key={d.id}
              className="group flex flex-col overflow-hidden rounded-2xl border border-stone-200/90 bg-white shadow-xs transition-all hover:border-[#FF5200]/60 hover:shadow-md"
            >
              <div className="relative h-28 w-full overflow-hidden bg-stone-100">
                <img
                  src={getDishImageUrl(d.name)}
                  alt={d.name}
                  loading="lazy"
                  className="h-full w-full object-cover transition-transform duration-300 group-hover:scale-105"
                />
                <div className="absolute inset-0 bg-gradient-to-t from-black/45 via-transparent to-transparent" />
                <span
                  className={`absolute left-2 top-2 rounded-md px-1.5 py-0.5 text-[10px] font-bold shadow-xs ${
                    d.veg_type === "veg"
                      ? isJain
                        ? "bg-amber-400 text-stone-950"
                        : "bg-emerald-500 text-white"
                      : "bg-rose-500 text-white"
                  }`}
                >
                  {isJain ? "JAIN" : d.veg_type.toUpperCase()}
                </span>
                <span className="absolute right-2 top-2 flex items-center gap-0.5 rounded-md bg-white/95 px-1.5 py-0.5 text-[10px] font-bold text-stone-800 shadow-xs">
                  <Star className="h-2.5 w-2.5 fill-amber-400 text-amber-400" />
                  {d.rating}
                </span>
              </div>

              <div className="flex flex-1 flex-col justify-between p-2.5">
                <div>
                  <h4 className="line-clamp-1 text-xs font-bold text-stone-900" title={d.name}>
                    {d.name}
                  </h4>
                  <div className="mt-1 flex items-center gap-2 text-[11px] text-stone-500">
                    <span className="flex items-center gap-0.5">
                      <Clock className="h-3 w-3 text-stone-400" />
                      {prep}m
                    </span>
                    {spice > 0 && (
                      <span className="flex items-center gap-0.5 text-[#FF5200] font-medium">
                        <Flame className="h-3 w-3" />
                        {spice}/5
                      </span>
                    )}
                  </div>
                  {d.trust_status && (
                    <span
                      title={d.trust_reason || d.trust_status}
                      className={`mt-1.5 inline-block rounded-md px-1.5 py-0.5 text-[9px] font-bold ${
                        d.trust_status === "UNSAFE"
                          ? "bg-rose-50 text-rose-700"
                          : d.trust_status === "UNVERIFIED"
                          ? "bg-amber-50 text-amber-700"
                          : "bg-emerald-50 text-emerald-700"
                      }`}
                    >
                      {d.trust_status === "SAFE_AGAINST_LISTED_DATA" ? "TRUST VERIFIED" : d.trust_status}
                    </span>
                  )}
                </div>

                <div className="mt-2.5 flex items-center justify-between gap-2">
                  <span className="text-sm font-extrabold text-stone-900">₹{d.price}</span>
                  <button
                    type="button"
                    disabled={isBusy}
                    onClick={() => handleAdd(d.id)}
                    className={`flex items-center gap-1 rounded-lg px-2.5 py-1 text-[11px] font-bold transition-colors cursor-pointer ${
                      isAdded
                        ? "bg-emerald-50 text-emerald-700 border border-emerald-200"
                        : "bg-[#FF5200] text-white hover:bg-[#e54900]"
                    } disabled:opacity-50`}
                  >
                    {isAdded ? (
                      <>
                        <Check className="h-3 w-3" /> Added
                      </>
                    ) : (
                      <>
                        <Plus className="h-3 w-3" /> {isBusy ? "..." : "Add"}
                      </>
                    )}
                  </button>
                </div>
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
};
