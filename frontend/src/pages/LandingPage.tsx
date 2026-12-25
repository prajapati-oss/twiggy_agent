import React, { useState } from "react";
import {
  ChevronDown,
  ChevronUp,
  MapPin,
  Play,
  Search,
  ShieldCheck,
  Sparkles,
  Truck,
  UtensilsCrossed,
  X,
} from "lucide-react";
import { useAuth } from "../store/AuthContext";
import { INDIAN_CITIES, SEEDED_CITIES } from "../utils/indianCities";

const FOOD_OPTIONS = [
  {
    name: "North Indian",
    img: "https://images.unsplash.com/photo-1585937421612-70a008356fbe?auto=format&fit=crop&w=300&q=80",
  },
  {
    name: "Biryani",
    img: "https://images.unsplash.com/photo-1563379091339-03b21ab4a4f8?auto=format&fit=crop&w=300&q=80",
  },
  {
    name: "Cakes",
    img: "https://images.unsplash.com/photo-1578985545062-69928b1d9587?auto=format&fit=crop&w=300&q=80",
  },
  {
    name: "Dessert",
    img: "https://images.unsplash.com/photo-1551024601-bec78aea704b?auto=format&fit=crop&w=300&q=80",
  },
  {
    name: "Burgers",
    img: "https://images.unsplash.com/photo-1568901346375-23c9450c58cd?auto=format&fit=crop&w=300&q=80",
  },
  {
    name: "Rolls",
    img: "https://images.unsplash.com/photo-1626700051175-6818013e1d4f?auto=format&fit=crop&w=300&q=80",
  },
  {
    name: "Dosa",
    img: "https://images.unsplash.com/photo-1630383249896-424e482df921?auto=format&fit=crop&w=300&q=80",
  },
  {
    name: "Noodles",
    img: "https://images.unsplash.com/photo-1585032226651-759b368d7246?auto=format&fit=crop&w=300&q=80",
  },
  {
    name: "Salad",
    img: "https://images.unsplash.com/photo-1512621776951-a57141f2eefd?auto=format&fit=crop&w=300&q=80",
  },
  {
    name: "Pasta",
    img: "https://images.unsplash.com/photo-1621996346565-e3dbc646d9a9?auto=format&fit=crop&w=300&q=80",
  },
  {
    name: "Idli",
    img: "https://images.unsplash.com/photo-1589301760014-d929f3979dbc?auto=format&fit=crop&w=300&q=80",
  },
  {
    name: "Chaat",
    img: "https://images.unsplash.com/photo-1601050690597-df0568f70950?auto=format&fit=crop&w=300&q=80",
  },
];

const FEATURED_CITIES = [
  "Bengaluru",
  "Mumbai",
  "Delhi",
  "Hyderabad",
  "Pune",
  "Chennai",
  "Gurugram",
  "Kolkata",
  "Ahmedabad",
  "Chandigarh",
  "Jaipur",
];

const DIET_OPTIONS = [
  { id: "veg", label: "Veg", dot: "bg-emerald-500" },
  { id: "jain", label: "Jain", dot: "bg-amber-500" },
  { id: "eggetarian", label: "Egg", dot: "bg-yellow-500" },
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

export const LandingPage: React.FC = () => {
  const { login, register } = useAuth();
  const [authModalOpen, setAuthModalOpen] = useState(false);
  const [authMode, setAuthMode] = useState<"login" | "register">("login");
  const [selectedCity, setSelectedCity] = useState("Bengaluru");
  const [searchTerm, setSearchTerm] = useState("");
  const [showAllCities, setShowAllCities] = useState(false);

  // Auth form state
  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [address, setAddress] = useState("100 Feet Road, Indiranagar");
  const [diet, setDiet] = useState("veg");
  const [selectedAllergens, setSelectedAllergens] = useState<string[]>([]);
  const [budget, setBudget] = useState("500");
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  const openAuth = (mode: "login" | "register", cityOverride?: string) => {
    if (cityOverride) setSelectedCity(cityOverride);
    setAuthMode(mode);
    setError(null);
    setAuthModalOpen(true);
  };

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
      if (authMode === "login") {
        await login(email, password);
      } else {
        await register({
          name,
          email,
          password,
          city: selectedCity,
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

  const displayedCities = showAllCities ? INDIAN_CITIES : FEATURED_CITIES;

  return (
    <div className="min-h-screen bg-white text-slate-900">
      {/* Orange Swiggy-Style Hero Section */}
      <div className="relative overflow-hidden bg-[#FF5200] text-white">
        {/* Top Navbar */}
        <header className="mx-auto flex max-w-7xl items-center justify-between px-4 py-5 sm:px-8">
          <div className="flex items-center gap-2.5">
            <img
              src="/logo.jpg"
              alt="Twiggy Genie"
              className="h-11 w-11 rounded-xl bg-white object-cover p-0.5 shadow-md"
            />
            <span className="text-2xl font-extrabold tracking-tight text-white">Twiggy Genie</span>
          </div>

          <nav className="flex items-center gap-3 sm:gap-6 text-sm font-semibold">
            <a href="#video-showcase" className="hidden md:inline hover:text-white/80">
              How Genie Works
            </a>
            <a href="#best-food" className="hidden md:inline hover:text-white/80">
              Explore Menu
            </a>
            <button
              type="button"
              onClick={() => openAuth("register")}
              className="rounded-xl border border-white/60 px-4 py-2 text-white hover:bg-white/15 transition-colors cursor-pointer"
            >
              Register
            </button>
            <button
              type="button"
              onClick={() => openAuth("login")}
              className="rounded-xl bg-slate-950 px-5 py-2.5 text-white shadow-md hover:bg-slate-900 transition-colors cursor-pointer"
            >
              Sign in
            </button>
          </nav>
        </header>

        {/* Hero Copy + Search */}
        <div className="relative mx-auto max-w-5xl px-4 pb-14 pt-6 text-center sm:px-8 sm:pt-10">
          <h1 className="mx-auto max-w-3xl text-3xl font-extrabold leading-tight tracking-tight sm:text-5xl">
            Order food with AI. Discover best restaurants. Twiggy Genie it!
          </h1>
          <p className="mx-auto mt-3 max-w-xl text-sm text-white/90 sm:text-base">
            Allergy-safe, diet-verified ordering across 120+ restaurants &amp; 3,000+ dishes in India.
          </p>

          {/* Location + Search Bar */}
          <div className="mx-auto mt-8 flex max-w-3xl flex-col gap-3 sm:flex-row">
            <div className="flex items-center gap-2 rounded-2xl bg-white px-4 py-3.5 text-slate-800 shadow-lg sm:w-64">
              <MapPin className="h-5 w-5 shrink-0 text-[#FF5200]" />
              <select
                value={selectedCity}
                onChange={(e) => setSelectedCity(e.target.value)}
                aria-label="Select your city"
                className="w-full bg-transparent text-sm font-semibold text-slate-800 focus:outline-none cursor-pointer"
              >
                {INDIAN_CITIES.map((c) => (
                  <option key={c} value={c}>
                    {SEEDED_CITIES.has(c) ? `${c} ★` : c}
                  </option>
                ))}
              </select>
            </div>

            <form
              onSubmit={(e) => {
                e.preventDefault();
                openAuth("register");
              }}
              className="flex flex-1 items-center rounded-2xl bg-white px-4 py-3.5 text-slate-800 shadow-lg"
            >
              <input
                value={searchTerm}
                onChange={(e) => setSearchTerm(e.target.value)}
                placeholder="Search for restaurant, biryani, dosa or craving..."
                className="w-full bg-transparent text-sm text-slate-800 placeholder-slate-400 focus:outline-none"
              />
              <button type="submit" aria-label="Search" className="ml-2 text-slate-500 hover:text-[#FF5200] cursor-pointer">
                <Search className="h-5 w-5" />
              </button>
            </form>
          </div>

          {/* 3 Service Cards */}
          <div className="mt-10 grid grid-cols-1 gap-4 text-left sm:grid-cols-3">
            <button
              type="button"
              onClick={() => openAuth("register")}
              className="group rounded-3xl bg-white p-6 text-slate-900 shadow-xl transition-transform hover:-translate-y-1 cursor-pointer"
            >
              <p className="text-lg font-extrabold tracking-tight text-slate-900">AI GENIE CHAT</p>
              <p className="text-xs font-semibold uppercase tracking-wide text-slate-500">
                ENGLISH &amp; HINGLISH AGENT
              </p>
              <span className="mt-2 inline-block rounded-full bg-orange-50 px-3 py-1 text-xs font-bold text-[#FF5200]">
                ALLERGY &amp; DIET SAFE
              </span>
              <div className="mt-4 flex items-center justify-between">
                <span className="text-xs font-medium text-slate-500 group-hover:text-[#FF5200]">
                  Start chatting →
                </span>
                <div className="flex h-12 w-12 items-center justify-center rounded-2xl bg-orange-100 text-[#FF5200]">
                  <Sparkles className="h-6 w-6" />
                </div>
              </div>
            </button>

            <button
              type="button"
              onClick={() => openAuth("register")}
              className="group rounded-3xl bg-white p-6 text-slate-900 shadow-xl transition-transform hover:-translate-y-1 cursor-pointer"
            >
              <p className="text-lg font-extrabold tracking-tight text-slate-900">FOOD DELIVERY</p>
              <p className="text-xs font-semibold uppercase tracking-wide text-slate-500">
                FROM 120+ RESTAURANTS
              </p>
              <span className="mt-2 inline-block rounded-full bg-emerald-50 px-3 py-1 text-xs font-bold text-emerald-700">
                3,000+ VERIFIED DISHES
              </span>
              <div className="mt-4 flex items-center justify-between">
                <span className="text-xs font-medium text-slate-500 group-hover:text-[#FF5200]">
                  Browse visual menu →
                </span>
                <div className="flex h-12 w-12 items-center justify-center rounded-2xl bg-emerald-100 text-emerald-700">
                  <ShieldCheck className="h-6 w-6" />
                </div>
              </div>
            </button>

            <button
              type="button"
              onClick={() => openAuth("login")}
              className="group rounded-3xl bg-white p-6 text-slate-900 shadow-xl transition-transform hover:-translate-y-1 cursor-pointer"
            >
              <p className="text-lg font-extrabold tracking-tight text-slate-900">LIVE TRACKING</p>
              <p className="text-xs font-semibold uppercase tracking-wide text-slate-500">
                REAL-TIME ORDER LIFECYCLE
              </p>
              <span className="mt-2 inline-block rounded-full bg-amber-50 px-3 py-1 text-xs font-bold text-amber-700">
                SMART ETA &amp; MCP READY
              </span>
              <div className="mt-4 flex items-center justify-between">
                <span className="text-xs font-medium text-slate-500 group-hover:text-[#FF5200]">
                  Sign in to track →
                </span>
                <div className="flex h-12 w-12 items-center justify-center rounded-2xl bg-amber-100 text-amber-700">
                  <Truck className="h-6 w-6" />
                </div>
              </div>
            </button>
          </div>
        </div>
      </div>

      {/* Animated Food & Ordering Video Showcase */}
      <section id="video-showcase" className="mx-auto max-w-7xl px-4 py-14 sm:px-8">
        <div className="grid items-center gap-8 rounded-3xl border border-slate-200 bg-slate-950 p-6 text-white shadow-2xl md:grid-cols-2 md:p-10">
          <div className="space-y-4">
            <span className="inline-flex items-center gap-1.5 rounded-full bg-[#FF5200]/20 px-3 py-1 text-xs font-semibold text-[#FF8547]">
              <Play className="h-3.5 w-3.5 fill-current" />
              Interactive Food Ordering Experience
            </span>
            <h2 className="text-2xl font-extrabold leading-snug sm:text-3xl">
              Watch how Twiggy Genie turns a craving into a safe, hot delivery.
            </h2>
            <p className="text-sm leading-relaxed text-slate-300">
              Whether you tap visual food categories or chat in English or Hinglish, Genie checks every
              ingredient against your diet and allergies before placing your order.
            </p>
            <div className="grid grid-cols-3 gap-3 pt-2 text-xs">
              <div className="rounded-2xl border border-slate-800 bg-slate-900/80 p-3">
                <p className="font-bold text-amber-400">1. Craving</p>
                <p className="mt-0.5 text-slate-400">Tap dish or ask AI</p>
              </div>
              <div className="rounded-2xl border border-slate-800 bg-slate-900/80 p-3">
                <p className="font-bold text-emerald-400">2. Guardrails</p>
                <p className="mt-0.5 text-slate-400">Diet &amp; allergy check</p>
              </div>
              <div className="rounded-2xl border border-slate-800 bg-slate-900/80 p-3">
                <p className="font-bold text-[#FF8547]">3. Delivered</p>
                <p className="mt-0.5 text-slate-400">Live kitchen-to-door</p>
              </div>
            </div>
            <div className="pt-2">
              <button
                type="button"
                onClick={() => openAuth("register")}
                className="rounded-xl bg-[#FF5200] px-6 py-3 text-sm font-bold text-white shadow-lg shadow-orange-500/25 hover:bg-[#e54900] transition-colors cursor-pointer"
              >
                Create Free Account &amp; Order
              </button>
            </div>
          </div>

          {/* Animated Video Player with Smooth Ken-Burns Fallback Poster */}
          <div className="relative overflow-hidden rounded-2xl border border-slate-800 bg-slate-900 aspect-video shadow-inner">
            <video
              autoPlay
              loop
              muted
              playsInline
              poster="https://images.unsplash.com/photo-1504674900247-0877df9cc836?auto=format&fit=crop&w=1200&q=80"
              className="h-full w-full object-cover animate-[pulse_12s_ease-in-out_infinite]"
            >
              <source
                src="https://assets.mixkit.co/videos/preview/mixkit-chef-preparing-a-dish-in-a-kitchen-42396-large.mp4"
                type="video/mp4"
              />
              <source
                src="https://assets.mixkit.co/videos/preview/mixkit-serving-a-plate-of-food-43616-large.mp4"
                type="video/mp4"
              />
            </video>
            <div className="pointer-events-none absolute inset-0 bg-gradient-to-t from-slate-950/80 via-transparent to-transparent" />
            <div className="absolute bottom-3 left-3 right-3 flex items-center justify-between rounded-xl bg-slate-950/75 px-3.5 py-2 text-xs backdrop-blur-md">
              <span className="flex items-center gap-2 font-medium text-white">
                <span className="h-2 w-2 rounded-full bg-emerald-400 animate-ping" />
                Freshly prepared · Live ETA tracking
              </span>
              <span className="font-semibold text-amber-400">Under 30 mins</span>
            </div>
          </div>
        </div>
      </section>

      {/* Order our best food options */}
      <section id="best-food" className="mx-auto max-w-7xl px-4 py-10 sm:px-8">
        <div className="mb-8 flex items-center justify-between">
          <h2 className="text-2xl font-extrabold text-slate-900">Order our best food options</h2>
          <button
            type="button"
            onClick={() => openAuth("register")}
            className="text-sm font-bold text-[#FF5200] hover:underline cursor-pointer"
          >
            Order any dish →
          </button>
        </div>

        <div className="grid grid-cols-3 gap-6 sm:grid-cols-4 md:grid-cols-6">
          {FOOD_OPTIONS.map((item) => (
            <button
              key={item.name}
              type="button"
              onClick={() => openAuth("register")}
              className="group flex flex-col items-center text-center cursor-pointer"
            >
              <div className="h-24 w-24 overflow-hidden rounded-full border-4 border-amber-900/15 bg-slate-100 shadow-md transition-transform duration-300 group-hover:scale-105 sm:h-28 sm:w-28">
                <img
                  src={item.img}
                  alt={item.name}
                  loading="lazy"
                  className="h-full w-full object-cover"
                />
              </div>
              <span className="mt-2.5 text-sm font-semibold text-slate-800 group-hover:text-[#FF5200]">
                {item.name}
              </span>
            </button>
          ))}
        </div>
      </section>

      {/* Cities with food delivery */}
      <section className="mx-auto max-w-7xl px-4 py-12 sm:px-8">
        <h2 className="mb-6 text-2xl font-extrabold text-slate-900">Cities with food delivery</h2>
        <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 md:grid-cols-4">
          {displayedCities.map((c) => (
            <button
              key={c}
              type="button"
              onClick={() => openAuth("register", c)}
              className="rounded-2xl border border-slate-200 px-4 py-3.5 text-center text-sm font-medium text-slate-700 transition-colors hover:border-[#FF5200] hover:text-[#FF5200] cursor-pointer"
            >
              Order food online in {c}
              {SEEDED_CITIES.has(c) ? " ★" : ""}
            </button>
          ))}
          <button
            type="button"
            onClick={() => setShowAllCities((v) => !v)}
            className="flex items-center justify-center gap-1.5 rounded-2xl border border-slate-200 px-4 py-3.5 text-sm font-bold text-[#FF5200] hover:border-[#FF5200] cursor-pointer"
          >
            {showAllCities ? (
              <>
                Show Less <ChevronUp className="h-4 w-4" />
              </>
            ) : (
              <>
                Show More ({INDIAN_CITIES.length} Cities) <ChevronDown className="h-4 w-4" />
              </>
            )}
          </button>
        </div>
      </section>

      {/* Footer */}
      <footer className="border-t border-slate-200 bg-slate-100 py-10 text-slate-600">
        <div className="mx-auto grid max-w-7xl gap-8 px-4 sm:grid-cols-4 sm:px-8">
          <div>
            <div className="flex items-center gap-2.5 text-[#FF5200]">
              <img src="/logo.jpg" alt="Twiggy Genie" className="h-8 w-8 rounded-lg object-cover shadow-xs" />
              <span className="text-xl font-extrabold">Twiggy Genie</span>
            </div>
            <p className="mt-2 text-xs text-slate-500">© 2026 Twiggy Genie AI Commerce</p>
          </div>
          <div className="space-y-1.5 text-xs">
            <p className="font-bold text-slate-900">Platform</p>
            <p>AI Genie Agent</p>
            <p>Remote MCP Server (/mcp)</p>
            <p>Visual Menu Explorer</p>
          </div>
          <div className="space-y-1.5 text-xs">
            <p className="font-bold text-slate-900">Safety</p>
            <p>Allergen Guardrails</p>
            <p>Veg / Jain / Egg Rules</p>
            <p>Order Confirmation Lock</p>
          </div>
          <div className="space-y-1.5 text-xs">
            <p className="font-bold text-slate-900">Available In</p>
            <p>Bengaluru · Mumbai · Delhi</p>
            <p>Hyderabad · Chennai · Pune</p>
            <p>+ {INDIAN_CITIES.length - 6} Indian Cities</p>
          </div>
        </div>
      </footer>

      {/* Sign In / Register Modal */}
      {authModalOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/70 p-4 backdrop-blur-sm">
          <div className="max-h-[92vh] w-full max-w-md overflow-y-auto rounded-3xl border border-slate-800 bg-slate-900 p-6 text-slate-100 shadow-2xl">
            <div className="mb-4 flex items-center justify-between">
              <div className="flex items-center gap-2">
                <img src="/logo.jpg" alt="Twiggy Genie" className="h-9 w-9 rounded-xl bg-white object-cover p-0.5" />
                <span className="font-bold text-white">Twiggy Genie</span>
              </div>
              <button
                type="button"
                onClick={() => setAuthModalOpen(false)}
                className="rounded-lg p-1 text-slate-400 hover:bg-slate-800 cursor-pointer"
              >
                <X className="h-5 w-5" />
              </button>
            </div>

            <div className="mb-5 grid grid-cols-2 gap-2 rounded-2xl border border-slate-800 bg-slate-950 p-1">
              <button
                type="button"
                onClick={() => setAuthMode("login")}
                className={`rounded-xl py-2 text-sm font-semibold transition-all cursor-pointer ${
                  authMode === "login" ? "bg-[#FF5200] text-white" : "text-slate-400 hover:text-slate-200"
                }`}
              >
                Sign In
              </button>
              <button
                type="button"
                onClick={() => setAuthMode("register")}
                className={`rounded-xl py-2 text-sm font-semibold transition-all cursor-pointer ${
                  authMode === "register" ? "bg-[#FF5200] text-white" : "text-slate-400 hover:text-slate-200"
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

            <form onSubmit={handleSubmit} className="space-y-3 text-sm">
              {authMode === "register" && (
                <div>
                  <label className="mb-1 block text-xs text-slate-400">Full Name</label>
                  <input
                    required
                    value={name}
                    onChange={(e) => setName(e.target.value)}
                    placeholder="Aarav Sharma"
                    className="w-full rounded-xl border border-slate-700 bg-slate-950 px-3.5 py-2 text-slate-100 focus:border-[#FF5200] focus:outline-none"
                  />
                </div>
              )}

              <div>
                <label className="mb-1 block text-xs text-slate-400">Email</label>
                <input
                  required
                  type="email"
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  placeholder="you@example.com"
                  className="w-full rounded-xl border border-slate-700 bg-slate-950 px-3.5 py-2 text-slate-100 focus:border-[#FF5200] focus:outline-none"
                />
              </div>

              <div>
                <label className="mb-1 block text-xs text-slate-400">Password</label>
                <input
                  required
                  type="password"
                  minLength={6}
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  placeholder="••••••••"
                  className="w-full rounded-xl border border-slate-700 bg-slate-950 px-3.5 py-2 text-slate-100 focus:border-[#FF5200] focus:outline-none"
                />
              </div>

              {authMode === "register" && (
                <>
                  <div className="grid grid-cols-2 gap-3">
                    <div>
                      <label className="mb-1 block text-xs text-slate-400">City</label>
                      <select
                        value={selectedCity}
                        onChange={(e) => setSelectedCity(e.target.value)}
                        className="w-full rounded-xl border border-slate-700 bg-slate-950 px-3 py-2 text-slate-100 focus:border-[#FF5200] focus:outline-none"
                      >
                        {INDIAN_CITIES.map((c) => (
                          <option key={c} value={c}>
                            {SEEDED_CITIES.has(c) ? `${c} ★` : c}
                          </option>
                        ))}
                      </select>
                    </div>
                    <div>
                      <label className="mb-1 block text-xs text-slate-400">Budget (₹)</label>
                      <div className="flex gap-1">
                        {BUDGET_PRESETS.map((b) => (
                          <button
                            key={b}
                            type="button"
                            onClick={() => setBudget(b)}
                            className={`flex-1 rounded-xl border py-2 text-xs font-medium cursor-pointer ${
                              budget === b
                                ? "border-[#FF5200] bg-[#FF5200]/20 text-orange-300"
                                : "border-slate-700 bg-slate-950 text-slate-400"
                            }`}
                          >
                            ₹{b}
                          </button>
                        ))}
                      </div>
                    </div>
                  </div>

                  <div>
                    <label className="mb-1 block text-xs text-slate-400">Dietary Preference</label>
                    <div className="grid grid-cols-4 gap-1.5">
                      {DIET_OPTIONS.map((opt) => (
                        <button
                          key={opt.id}
                          type="button"
                          onClick={() => setDiet(opt.id)}
                          className={`flex items-center justify-center gap-1.5 rounded-xl border py-2 text-xs font-medium cursor-pointer ${
                            diet === opt.id
                              ? "border-[#FF5200] bg-[#FF5200]/15 text-white"
                              : "border-slate-800 bg-slate-950 text-slate-400"
                          }`}
                        >
                          <span className={`h-2 w-2 rounded-full ${opt.dot}`} />
                          {opt.label}
                        </button>
                      ))}
                    </div>
                  </div>

                  <div>
                    <label className="mb-1 block text-xs text-slate-400">Allergens to Block</label>
                    <div className="flex flex-wrap gap-1.5">
                      {ALLERGEN_OPTIONS.map((a) => {
                        const active = selectedAllergens.includes(a.id);
                        return (
                          <button
                            key={a.id}
                            type="button"
                            onClick={() => toggleAllergen(a.id)}
                            className={`rounded-lg border px-2.5 py-1 text-xs cursor-pointer ${
                              active
                                ? "border-rose-500/70 bg-rose-500/20 text-rose-200 font-medium"
                                : "border-slate-800 bg-slate-950 text-slate-400"
                            }`}
                          >
                            {active ? `✕ ${a.label}` : a.label}
                          </button>
                        );
                      })}
                    </div>
                  </div>

                  <div>
                    <label className="mb-1 block text-xs text-slate-400">Delivery Address</label>
                    <input
                      required
                      value={address}
                      onChange={(e) => setAddress(e.target.value)}
                      className="w-full rounded-xl border border-slate-700 bg-slate-950 px-3.5 py-2 text-slate-100 focus:border-[#FF5200] focus:outline-none"
                    />
                  </div>
                </>
              )}

              <button
                type="submit"
                disabled={submitting}
                className="mt-2 w-full rounded-xl bg-[#FF5200] py-3 font-bold text-white shadow-lg shadow-orange-500/20 hover:bg-[#e54900] disabled:opacity-50 cursor-pointer"
              >
                {submitting ? "Please wait..." : authMode === "login" ? "Sign In & Order" : "Create Account & Order"}
              </button>
            </form>
          </div>
        </div>
      )}
    </div>
  );
};
