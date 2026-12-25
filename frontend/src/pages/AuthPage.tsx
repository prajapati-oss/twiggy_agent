import React, { useState } from "react";
import { Clock, ShieldCheck, Sparkles, UtensilsCrossed } from "lucide-react";
import { useAuth } from "../store/AuthContext";
import { INDIAN_CITIES, SEEDED_CITIES } from "../utils/indianCities";

const DIET_OPTIONS = [
  { id: "veg", label: "Veg", dot: "bg-emerald-400" },
  { id: "jain", label: "Jain", dot: "bg-amber-400" },
  { id: "eggetarian", label: "Egg", dot: "bg-yellow-400" },
  { id: "nonveg", label: "Non-Veg", dot: "bg-rose-500" },
];

const ALLERGEN_OPTIONS = [
  { id: "peanut", label: "Peanut" },
  { id: "tree_nut", label: "Tree Nut" },
  { id: "dairy", label: "Dairy" },
  { id: "gluten", label: "Gluten" },
  { id: "soy", label: "Soy" },
  { id: "egg", label: "Egg" },
  { id: "shellfish", label: "Shellfish" },
];

const BUDGET_PRESETS = ["300", "500", "800", "1500"];

export const AuthPage: React.FC = () => {
  const { login, register } = useAuth();
  const [mode, setMode] = useState<"login" | "register">("register");
  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [city, setCity] = useState("Bengaluru");
  const [address, setAddress] = useState("100 Feet Road, Indiranagar");
  const [diet, setDiet] = useState("veg");
  const [selectedAllergens, setSelectedAllergens] = useState<string[]>([]);
  const [budget, setBudget] = useState("500");
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  const toggleAllergen = (id: string) => {
    setSelectedAllergens((prev) =>
      prev.includes(id) ? prev.filter((a) => a !== id) : [...prev, id]
    );
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setSubmitting(true);
    try {
      if (mode === "login") {
        await login(email, password);
      } else {
        await register({
          name,
          email,
          password,
          city,
          address,
          diet,
          allergens: selectedAllergens,
          default_budget: budget ? Number(budget) : undefined,
        });
      }
    } catch (err: any) {
      setError(err?.response?.data?.detail || "Authentication failed.");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="flex min-h-screen bg-slate-950 text-slate-100">
      {/* Left Food Hero Showcase */}
      <div className="relative hidden lg:flex lg:w-1/2 flex-col justify-between overflow-hidden p-10">
        <img
          src="https://images.unsplash.com/photo-1585937421612-70a008356fbe?auto=format&fit=crop&w=1400&q=85"
          alt="Indian feast"
          className="absolute inset-0 h-full w-full object-cover"
        />
        <div className="absolute inset-0 bg-gradient-to-t from-slate-950 via-slate-950/75 to-slate-950/40" />

        <div className="relative z-10 flex items-center gap-3">
          <img
            src="/logo.jpg"
            alt="Twiggy Genie"
            className="h-11 w-11 rounded-2xl bg-white object-cover p-0.5 shadow-lg"
          />
          <div>
            <span className="text-xl font-bold tracking-tight text-white">Twiggy Genie</span>
            <p className="text-xs text-amber-300/90">Smart Food Ordering Ecosystem</p>
          </div>
        </div>

        <div className="relative z-10 max-w-lg space-y-6">
          <h1 className="text-4xl font-extrabold leading-tight text-white">
            Craving something delicious?{" "}
            <span className="bg-gradient-to-r from-amber-400 to-orange-400 bg-clip-text text-transparent">
              Order safely in seconds.
            </span>
          </h1>
          <p className="text-sm leading-relaxed text-slate-300">
            Browse 120+ curated restaurants and 3,000+ dishes across 6 cities, or let our AI Genie find the
            perfect meal tailored to your diet, spice preference, and allergies.
          </p>

          <div className="grid grid-cols-3 gap-3 pt-2">
            <div className="rounded-2xl border border-white/10 bg-slate-950/70 p-3 backdrop-blur-md">
              <ShieldCheck className="mb-1.5 h-5 w-5 text-emerald-400" />
              <p className="text-xs font-semibold text-white">Allergy Safe</p>
              <p className="text-[11px] text-slate-400">Strict server checks</p>
            </div>
            <div className="rounded-2xl border border-white/10 bg-slate-950/70 p-3 backdrop-blur-md">
              <Clock className="mb-1.5 h-5 w-5 text-amber-400" />
              <p className="text-xs font-semibold text-white">Live ETA</p>
              <p className="text-[11px] text-slate-400">Real-time tracking</p>
            </div>
            <div className="rounded-2xl border border-white/10 bg-slate-950/70 p-3 backdrop-blur-md">
              <Sparkles className="mb-1.5 h-5 w-5 text-orange-400" />
              <p className="text-xs font-semibold text-white">Visual & AI</p>
              <p className="text-[11px] text-slate-400">Click or chat to order</p>
            </div>
          </div>
        </div>
      </div>

      {/* Right Auth Card */}
      <div className="flex w-full items-center justify-center p-4 sm:p-8 lg:w-1/2">
        <div className="w-full max-w-md rounded-3xl border border-slate-800/90 bg-slate-900/80 p-6 sm:p-8 shadow-2xl">
          <div className="mb-5 flex items-center gap-3 lg:hidden">
            <img
              src="/logo.jpg"
              alt="Twiggy Genie"
              className="h-10 w-10 rounded-xl bg-white object-cover p-0.5"
            />
            <div>
              <h1 className="text-xl font-bold text-white">Twiggy Genie</h1>
              <p className="text-xs text-slate-400">Smart Food Ordering</p>
            </div>
          </div>

          <div className="mb-5 grid grid-cols-2 gap-2 rounded-2xl bg-slate-950 p-1.5 border border-slate-800">
            <button
              type="button"
              onClick={() => setMode("login")}
              className={`rounded-xl py-2 text-sm font-semibold transition-all cursor-pointer ${
                mode === "login"
                  ? "bg-gradient-to-r from-amber-500 to-orange-500 text-slate-950 shadow"
                  : "text-slate-400 hover:text-slate-200"
              }`}
            >
              Sign In
            </button>
            <button
              type="button"
              onClick={() => setMode("register")}
              className={`rounded-xl py-2 text-sm font-semibold transition-all cursor-pointer ${
                mode === "register"
                  ? "bg-gradient-to-r from-amber-500 to-orange-500 text-slate-950 shadow"
                  : "text-slate-400 hover:text-slate-200"
              }`}
            >
              Create Account
            </button>
          </div>

          {error && (
            <div className="mb-4 rounded-xl border border-rose-500/40 bg-rose-500/10 p-3 text-xs text-rose-300">
              {error}
            </div>
          )}

          <form onSubmit={handleSubmit} className="space-y-3.5 text-sm">
            {mode === "register" && (
              <div>
                <label className="mb-1 block text-xs font-medium text-slate-400">Full Name</label>
                <input
                  required
                  value={name}
                  onChange={(e) => setName(e.target.value)}
                  placeholder="Aarav Sharma"
                  className="w-full rounded-xl border border-slate-700/80 bg-slate-950 px-3.5 py-2.5 text-slate-100 focus:border-amber-500 focus:outline-none"
                />
              </div>
            )}

            <div>
              <label className="mb-1 block text-xs font-medium text-slate-400">Email</label>
              <input
                required
                type="email"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                placeholder="you@example.com"
                className="w-full rounded-xl border border-slate-700/80 bg-slate-950 px-3.5 py-2.5 text-slate-100 focus:border-amber-500 focus:outline-none"
              />
            </div>

            <div>
              <label className="mb-1 block text-xs font-medium text-slate-400">Password</label>
              <input
                required
                type="password"
                minLength={6}
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                placeholder="••••••••"
                className="w-full rounded-xl border border-slate-700/80 bg-slate-950 px-3.5 py-2.5 text-slate-100 focus:border-amber-500 focus:outline-none"
              />
            </div>

            {mode === "register" && (
              <>
                <div className="grid grid-cols-2 gap-3">
                  <div>
                    <label className="mb-1 block text-xs font-medium text-slate-400">City</label>
                    <select
                      value={city}
                      onChange={(e) => setCity(e.target.value)}
                      className="w-full rounded-xl border border-slate-700/80 bg-slate-950 px-3 py-2.5 text-slate-100 focus:border-amber-500 focus:outline-none"
                    >
                      {INDIAN_CITIES.map((c) => (
                        <option key={c} value={c}>
                          {SEEDED_CITIES.has(c) ? `${c} ★` : c}
                        </option>
                      ))}
                    </select>
                  </div>
                  <div>
                    <label className="mb-1 block text-xs font-medium text-slate-400">Budget (₹)</label>
                    <div className="flex gap-1">
                      {BUDGET_PRESETS.map((b) => (
                        <button
                          key={b}
                          type="button"
                          onClick={() => setBudget(b)}
                          className={`flex-1 rounded-xl border py-2 text-xs font-medium transition-colors cursor-pointer ${
                            budget === b
                              ? "border-amber-500 bg-amber-500/20 text-amber-300"
                              : "border-slate-700/80 bg-slate-950 text-slate-400 hover:border-slate-600"
                          }`}
                        >
                          ₹{b}
                        </button>
                      ))}
                    </div>
                  </div>
                </div>

                <div>
                  <label className="mb-1.5 block text-xs font-medium text-slate-400">Dietary Preference</label>
                  <div className="grid grid-cols-4 gap-1.5">
                    {DIET_OPTIONS.map((opt) => (
                      <button
                        key={opt.id}
                        type="button"
                        onClick={() => setDiet(opt.id)}
                        className={`flex items-center justify-center gap-1.5 rounded-xl border py-2 text-xs font-medium transition-all cursor-pointer ${
                          diet === opt.id
                            ? "border-amber-500 bg-amber-500/15 text-white"
                            : "border-slate-800 bg-slate-950 text-slate-400 hover:border-slate-700"
                        }`}
                      >
                        <span className={`h-2 w-2 rounded-full ${opt.dot}`} />
                        {opt.label}
                      </button>
                    ))}
                  </div>
                </div>

                <div>
                  <label className="mb-1.5 block text-xs font-medium text-slate-400">
                    Allergens to Block (tap to select)
                  </label>
                  <div className="flex flex-wrap gap-1.5">
                    {ALLERGEN_OPTIONS.map((a) => {
                      const active = selectedAllergens.includes(a.id);
                      return (
                        <button
                          key={a.id}
                          type="button"
                          onClick={() => toggleAllergen(a.id)}
                          className={`rounded-lg border px-2.5 py-1 text-xs transition-colors cursor-pointer ${
                            active
                              ? "border-rose-500/70 bg-rose-500/20 text-rose-200 font-medium"
                              : "border-slate-800 bg-slate-950 text-slate-400 hover:border-slate-700"
                          }`}
                        >
                          {active ? `✕ ${a.label}` : a.label}
                        </button>
                      );
                    })}
                  </div>
                </div>

                <div>
                  <label className="mb-1 block text-xs font-medium text-slate-400">Delivery Address</label>
                  <input
                    required
                    value={address}
                    onChange={(e) => setAddress(e.target.value)}
                    className="w-full rounded-xl border border-slate-700/80 bg-slate-950 px-3.5 py-2 text-slate-100 focus:border-amber-500 focus:outline-none"
                  />
                </div>
              </>
            )}

            <button
              type="submit"
              disabled={submitting}
              className="mt-2 w-full rounded-xl bg-gradient-to-r from-amber-500 to-orange-500 py-3 font-semibold text-slate-950 shadow-lg shadow-amber-500/20 hover:from-amber-400 hover:to-orange-400 disabled:opacity-50 transition-all cursor-pointer"
            >
              {submitting ? "Setting up your kitchen..." : mode === "login" ? "Sign In & Order" : "Start Ordering"}
            </button>
          </form>
        </div>
      </div>
    </div>
  );
};
