import React, { useState } from "react";
import { ArrowLeft, CheckCircle2, ShieldCheck } from "lucide-react";
import { Link } from "react-router-dom";
import { api } from "../services/api";
import { useAuth } from "../store/AuthContext";
import { INDIAN_CITIES, SEEDED_CITIES } from "../utils/indianCities";

export const ProfilePage: React.FC = () => {
  const { user, refreshUser } = useAuth();
  const prof = user?.profile;

  const [address, setAddress] = useState(prof?.address || "");
  const [city, setCity] = useState(prof?.city || "Bengaluru");
  const [diet, setDiet] = useState<string>(prof?.diet || "veg");
  const [allergens, setAllergens] = useState((prof?.allergens || []).join(", "));
  const [budget, setBudget] = useState(prof?.default_budget ? String(prof.default_budget) : "");
  const [saved, setSaved] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaved(false);
    setError(null);
    try {
      await api.put("/api/profile", {
        address,
        city,
        diet,
        allergens: allergens
          .split(",")
          .map((s) => s.trim())
          .filter(Boolean),
        default_budget: budget ? Number(budget) : null,
      });
      await refreshUser();
      setSaved(true);
    } catch (err: any) {
      setError(err?.response?.data?.detail || "Failed to update profile.");
    }
  };

  return (
    <div className="min-h-screen bg-slate-950 p-4 md:p-8">
      <div className="mx-auto max-w-xl">
        <Link to="/" className="mb-4 inline-flex items-center gap-1.5 text-sm text-slate-400 hover:text-amber-400">
          <ArrowLeft className="h-4 w-4" />
          Back to Genie Chat
        </Link>

        <div className="rounded-2xl border border-slate-800 bg-slate-900/70 p-6">
          <div className="mb-5 flex items-center gap-2.5 border-b border-slate-800 pb-4">
            <ShieldCheck className="h-6 w-6 text-amber-400" />
            <div>
              <h1 className="text-lg font-semibold text-slate-100">Dietary & Delivery Profile</h1>
              <p className="text-xs text-slate-400">Authoritative guardrails enforced on every order</p>
            </div>
          </div>

          {saved && (
            <div className="mb-4 flex items-center gap-2 rounded-xl border border-emerald-500/40 bg-emerald-500/10 p-3 text-xs text-emerald-300">
              <CheckCircle2 className="h-4 w-4" />
              Profile updated successfully.
            </div>
          )}
          {error && (
            <div className="mb-4 rounded-xl border border-rose-500/40 bg-rose-500/10 p-3 text-xs text-rose-300">
              {error}
            </div>
          )}

          <form onSubmit={handleSave} className="space-y-4 text-sm">
            <div>
              <label className="mb-1 block text-xs text-slate-400">City</label>
              <select
                value={city}
                onChange={(e) => setCity(e.target.value)}
                className="w-full rounded-xl border border-slate-700 bg-slate-950 px-3 py-2 text-slate-100"
              >
                {INDIAN_CITIES.map((c) => (
                  <option key={c} value={c}>
                    {SEEDED_CITIES.has(c) ? `${c} ★` : c}
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label className="mb-1 block text-xs text-slate-400">Delivery Address</label>
              <input
                required
                value={address}
                onChange={(e) => setAddress(e.target.value)}
                className="w-full rounded-xl border border-slate-700 bg-slate-950 px-3 py-2 text-slate-100"
              />
            </div>

            <div>
              <label className="mb-1 block text-xs text-slate-400">Dietary Preference</label>
              <select
                value={diet}
                onChange={(e) => setDiet(e.target.value)}
                className="w-full rounded-xl border border-slate-700 bg-slate-950 px-3 py-2 text-slate-100"
              >
                <option value="veg">Vegetarian</option>
                <option value="jain">Jain</option>
                <option value="eggetarian">Eggetarian</option>
                <option value="nonveg">Non-Vegetarian</option>
              </select>
            </div>

            <div>
              <label className="mb-1 block text-xs text-slate-400">Allergens (comma-separated)</label>
              <input
                value={allergens}
                onChange={(e) => setAllergens(e.target.value)}
                placeholder="peanut, tree_nut, dairy, gluten, soy, egg, shellfish"
                className="w-full rounded-xl border border-slate-700 bg-slate-950 px-3 py-2 text-slate-100"
              />
            </div>

            <div>
              <label className="mb-1 block text-xs text-slate-400">Default Budget (₹)</label>
              <input
                type="number"
                value={budget}
                onChange={(e) => setBudget(e.target.value)}
                placeholder="500"
                className="w-full rounded-xl border border-slate-700 bg-slate-950 px-3 py-2 text-slate-100"
              />
            </div>

            <button
              type="submit"
              className="w-full rounded-xl bg-amber-500 py-2.5 font-semibold text-slate-950 hover:bg-amber-400 cursor-pointer"
            >
              Save Preferences
            </button>
          </form>
        </div>
      </div>
    </div>
  );
};
