import React, { useCallback, useEffect, useState } from "react";
import {
  ArrowLeft,
  Clock,
  Flame,
  MessageSquare,
  Search,
  ShoppingBag,
  Star,
  UtensilsCrossed,
} from "lucide-react";
import { Link, useNavigate } from "react-router-dom";
import { CartPanel } from "../components/CartPanel";
import { DishCarousel, type DishCardData } from "../components/DishCarousel";
import { OrderConfirmModal } from "../components/OrderConfirmModal";
import { api } from "../services/api";
import { useAuth } from "../store/AuthContext";
import type { OrderPreview } from "../types";
import { INDIAN_CITIES, SEEDED_CITIES } from "../utils/indianCities";

interface RestaurantItem {
  id: string;
  name: string;
  city: string;
  cuisine: string;
  rating: number;
  is_open: boolean;
  price_band: number;
  estimated_eta_minutes?: number;
}

const CUISINES = [
  "All",
  "South Indian",
  "North Indian",
  "Biryani",
  "Street Food",
  "Chinese",
  "Healthy",
  "Desserts",
  "Seafood",
];

export const BrowsePage: React.FC = () => {
  const { user, cart, refreshCart } = useAuth();
  const navigate = useNavigate();

  const [city, setCity] = useState(user?.profile?.city || "Bengaluru");
  const [cuisine, setCuisine] = useState("All");
  const [vegOnly, setVegOnly] = useState(user?.profile?.diet === "veg" || user?.profile?.diet === "jain");
  const [under300, setUnder300] = useState(false);
  const [fastDelivery, setFastDelivery] = useState(false);
  const [searchQuery, setSearchQuery] = useState("");

  const [restaurants, setRestaurants] = useState<RestaurantItem[]>([]);
  const [selectedRest, setSelectedRest] = useState<RestaurantItem | null>(null);
  const [dishes, setDishes] = useState<DishCardData[]>([]);
  const [loadingRests, setLoadingRests] = useState(true);
  const [loadingMenu, setLoadingMenu] = useState(false);
  const [preview, setPreview] = useState<OrderPreview | null>(null);
  const [cartOpenMobile, setCartOpenMobile] = useState(false);

  const loadRestaurants = useCallback(async () => {
    setLoadingRests(true);
    try {
      const params: Record<string, unknown> = {
        city,
        only_open: true,
        limit: 24,
      };
      if (cuisine !== "All") params.cuisine = cuisine;
      if (vegOnly) params.vegetarian = true;
      if (under300) params.max_budget = 300;
      if (fastDelivery) params.max_eta = 30;
      if (searchQuery.trim()) params.query = searchQuery.trim();

      const res = await api.get<RestaurantItem[]>("/api/restaurants", { params });
      setRestaurants(res.data);
    } finally {
      setLoadingRests(false);
    }
  }, [city, cuisine, vegOnly, under300, fastDelivery, searchQuery]);

  useEffect(() => {
    loadRestaurants();
  }, [loadRestaurants]);

  const openMenu = async (rest: RestaurantItem) => {
    setSelectedRest(rest);
    setLoadingMenu(true);
    try {
      const params: Record<string, unknown> = { safe_only: true };
      if (under300) params.max_price = 300;
      const res = await api.get<DishCardData[]>(`/api/restaurants/${rest.id}/menu`, { params });
      setDishes(res.data);
    } finally {
      setLoadingMenu(false);
    }
  };

  return (
    <div className="flex h-screen overflow-hidden bg-slate-950 text-slate-100">
      <div className="flex flex-1 flex-col min-w-0 overflow-hidden">
        {/* Top Bar */}
        <header className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-800 bg-slate-900/60 px-4 py-3">
          <div className="flex items-center gap-3">
            <img
              src="/logo.jpg"
              alt="Twiggy Genie"
              className="h-9 w-9 rounded-xl bg-white object-cover p-0.5 shadow-xs"
            />
            <div>
              <h1 className="text-base font-bold text-white">Explore & Order</h1>
              <p className="text-[11px] text-slate-400">
                Click any restaurant & dish — safe for {user?.profile?.diet?.toUpperCase()}
              </p>
            </div>
          </div>

          <div className="flex items-center gap-2">
            <Link
              to="/"
              className="inline-flex items-center gap-1.5 rounded-xl border border-slate-700 bg-slate-900 px-3 py-1.5 text-xs font-medium text-slate-200 hover:border-amber-500/50"
            >
              <MessageSquare className="h-3.5 w-3.5 text-amber-400" />
              AI Genie Chat
            </Link>
            <Link
              to="/orders"
              className="inline-flex items-center gap-1.5 rounded-xl border border-slate-700 bg-slate-900 px-3 py-1.5 text-xs font-medium text-slate-200 hover:border-amber-500/50"
            >
              Orders
            </Link>
            <button
              onClick={() => setCartOpenMobile(!cartOpenMobile)}
              className="flex items-center gap-1.5 rounded-xl bg-amber-500 px-3 py-1.5 text-xs font-semibold text-slate-950 xl:hidden cursor-pointer"
            >
              <ShoppingBag className="h-3.5 w-3.5" />
              Cart ({cart?.items.length || 0})
            </button>
          </div>
        </header>

        {/* Built-in Clickable Filters */}
        <div className="border-b border-slate-800/80 bg-slate-900/30 px-4 py-3 space-y-2.5">
          <div className="flex flex-wrap items-center gap-2">
            <select
              value={city}
              onChange={(e) => {
                setCity(e.target.value);
                setSelectedRest(null);
              }}
              className="rounded-xl border border-slate-700 bg-slate-900 px-3 py-1.5 text-xs font-medium text-slate-100 focus:border-amber-500 focus:outline-none"
            >
              {INDIAN_CITIES.map((c) => (
                <option key={c} value={c}>
                  {SEEDED_CITIES.has(c) ? `${c} ★` : c}
                </option>
              ))}
            </select>

            <button
              type="button"
              onClick={() => setVegOnly((v) => !v)}
              className={`rounded-xl border px-3 py-1.5 text-xs font-medium transition-colors cursor-pointer ${
                vegOnly
                  ? "border-emerald-500 bg-emerald-500/20 text-emerald-300"
                  : "border-slate-700 bg-slate-900 text-slate-400"
              }`}
            >
              Veg Only
            </button>
            <button
              type="button"
              onClick={() => setUnder300((v) => !v)}
              className={`rounded-xl border px-3 py-1.5 text-xs font-medium transition-colors cursor-pointer ${
                under300
                  ? "border-amber-500 bg-amber-500/20 text-amber-300"
                  : "border-slate-700 bg-slate-900 text-slate-400"
              }`}
            >
              Under ₹300
            </button>
            <button
              type="button"
              onClick={() => setFastDelivery((v) => !v)}
              className={`flex items-center gap-1 rounded-xl border px-3 py-1.5 text-xs font-medium transition-colors cursor-pointer ${
                fastDelivery
                  ? "border-orange-500 bg-orange-500/20 text-orange-300"
                  : "border-slate-700 bg-slate-900 text-slate-400"
              }`}
            >
              <Flame className="h-3 w-3" /> Under 30 mins
            </button>

            <div className="relative ml-auto min-w-[180px]">
              <Search className="absolute left-2.5 top-2 h-3.5 w-3.5 text-slate-500" />
              <input
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
                placeholder="Optional search..."
                className="w-full rounded-xl border border-slate-800 bg-slate-900 pl-8 pr-3 py-1.5 text-xs text-slate-200 placeholder-slate-500 focus:border-amber-500 focus:outline-none"
              />
            </div>
          </div>

          <div className="flex gap-1.5 overflow-x-auto pb-1">
            {CUISINES.map((c) => (
              <button
                key={c}
                type="button"
                onClick={() => {
                  setCuisine(c);
                  setSelectedRest(null);
                }}
                className={`shrink-0 rounded-full px-3 py-1 text-xs font-medium transition-colors cursor-pointer ${
                  cuisine === c
                    ? "bg-amber-500 text-slate-950 font-semibold"
                    : "bg-slate-900 text-slate-400 hover:bg-slate-800 hover:text-slate-200"
                }`}
              >
                {c}
              </button>
            ))}
          </div>
        </div>

        {/* Main Content: Restaurant List OR Selected Restaurant Visual Menu */}
        <div className="flex-1 overflow-y-auto p-4">
          {selectedRest ? (
            <div>
              <button
                type="button"
                onClick={() => setSelectedRest(null)}
                className="mb-4 inline-flex items-center gap-1.5 rounded-xl border border-slate-800 bg-slate-900 px-3 py-1.5 text-xs font-medium text-slate-300 hover:text-amber-400 cursor-pointer"
              >
                <ArrowLeft className="h-3.5 w-3.5" />
                All Restaurants in {city}
              </button>

              <div className="mb-4 rounded-2xl border border-slate-800 bg-slate-900/70 p-4">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div>
                    <h2 className="text-lg font-bold text-white">{selectedRest.name}</h2>
                    <p className="text-xs text-slate-400">
                      {selectedRest.cuisine} · {selectedRest.city}
                    </p>
                  </div>
                  <div className="flex items-center gap-3 text-xs">
                    <span className="flex items-center gap-1 rounded-lg bg-emerald-500/15 px-2.5 py-1 font-semibold text-emerald-300">
                      <Star className="h-3.5 w-3.5 fill-emerald-400 text-emerald-400" />
                      {selectedRest.rating}
                    </span>
                    {selectedRest.estimated_eta_minutes && (
                      <span className="flex items-center gap-1 text-slate-300">
                        <Clock className="h-3.5 w-3.5 text-amber-400" />
                        ~{selectedRest.estimated_eta_minutes} mins
                      </span>
                    )}
                  </div>
                </div>
              </div>

              {loadingMenu ? (
                <p className="text-sm text-slate-400">Loading safe dishes...</p>
              ) : dishes.length === 0 ? (
                <p className="text-sm text-slate-400">No dishes matched your current diet, allergen, and price filters.</p>
              ) : (
                <DishCarousel dishes={dishes} onCartUpdated={refreshCart} />
              )}
            </div>
          ) : loadingRests ? (
            <p className="text-sm text-slate-400">Finding open restaurants in {city}...</p>
          ) : restaurants.length === 0 ? (
            <div className="rounded-2xl border border-slate-800 bg-slate-900/50 p-6 text-center text-sm text-slate-400">
              <p>No open restaurants found in <strong className="text-slate-200">{city}</strong> for these filters.</p>
              {!SEEDED_CITIES.has(city) && (
                <p className="mt-1.5 text-xs text-amber-400">
                  Partner restaurants in the current dataset are seeded for ★ cities (Bengaluru, Mumbai, Delhi, Hyderabad, Chennai, Pune).
                </p>
              )}
            </div>
          ) : (
            <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-3">
              {restaurants.map((r) => (
                <button
                  key={r.id}
                  type="button"
                  onClick={() => openMenu(r)}
                  className="flex flex-col justify-between rounded-2xl border border-slate-800/90 bg-slate-900/70 p-4 text-left transition-all hover:border-amber-500/50 hover:bg-slate-900 cursor-pointer"
                >
                  <div>
                    <div className="flex items-start justify-between gap-2">
                      <h3 className="font-semibold text-slate-100">{r.name}</h3>
                      <span className="flex shrink-0 items-center gap-0.5 rounded-lg bg-emerald-500/15 px-2 py-0.5 text-xs font-semibold text-emerald-300">
                        <Star className="h-3 w-3 fill-emerald-400 text-emerald-400" />
                        {r.rating}
                      </span>
                    </div>
                    <p className="mt-1 text-xs text-slate-400">{r.cuisine}</p>
                  </div>
                  <div className="mt-4 flex items-center justify-between border-t border-slate-800/80 pt-2.5 text-xs text-slate-400">
                    <span className="flex items-center gap-1 text-amber-300">
                      <Clock className="h-3.5 w-3.5" />
                      {r.estimated_eta_minutes ? `${r.estimated_eta_minutes} mins` : "25 mins"}
                    </span>
                    <span className="text-slate-500">{"₹".repeat(r.price_band)}</span>
                  </div>
                </button>
              ))}
            </div>
          )}
        </div>
      </div>

      {/* Live Cart Panel */}
      <aside
        className={`fixed inset-y-0 right-0 z-40 w-80 bg-slate-950 p-3 xl:static xl:block ${
          cartOpenMobile ? "block" : "hidden"
        }`}
      >
        <CartPanel onPreviewReady={(p) => setPreview(p)} />
      </aside>

      <OrderConfirmModal
        preview={preview}
        onClose={() => setPreview(null)}
        onOrderPlaced={() => {
          setPreview(null);
          navigate("/orders");
        }}
      />
    </div>
  );
};
