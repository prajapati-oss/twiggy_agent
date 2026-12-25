import React, { useCallback, useEffect, useState } from "react";
import {
  ArrowLeft,
  Calculator,
  Camera,
  CheckCircle2,
  ChevronDown,
  ChevronUp,
  Compass,
  Dna,
  FileCheck2,
  Flame,
  Plus,
  ShieldCheck,
  SlidersHorizontal,
  Sparkles,
  Trash2,
  Users,
} from "lucide-react";
import { Link, useNavigate } from "react-router-dom";
import { api } from "../services/api";
import { useAuth } from "../store/AuthContext";

type TabId = "mission" | "craving" | "vision" | "dna" | "budget" | "group" | "recs";

export const ConciergePage: React.FC = () => {
  const { user, refreshCart } = useAuth();
  const navigate = useNavigate();
  const [tab, setTab] = useState<TabId>("mission");

  // Mission & What-If state
  const [missionObj, setMissionObj] = useState(
    "I have ₹700. I need dinner for four people. Find the best combination near me and don't place an order without asking."
  );
  const [missionResult, setMissionResult] = useState<any>(null);
  const [missionBusy, setMissionBusy] = useState(false);
  const [whatIfBudget, setWhatIfBudget] = useState("900");
  const [whatIfPeople, setWhatIfPeople] = useState("4");
  const [whatIfResult, setWhatIfResult] = useState<any>(null);

  // Craving state
  const [cravingText, setCravingText] = useState("I want something crispy, cheesy and spicy");
  const [cravingResult, setCravingResult] = useState<any>(null);
  const [passportModal, setPassportModal] = useState<any>(null);

  // Menu Vision state
  const [visionHint, setVisionHint] = useState("paneer, dosa, biryani");
  const [visionImgB64, setVisionImgB64] = useState("");
  const [visionResult, setVisionResult] = useState<any>(null);
  const [visionBusy, setVisionBusy] = useState(false);

  // Food DNA state
  const [dna, setDna] = useState<any>(null);
  const [prefCat, setPrefCat] = useState("cuisine");
  const [prefVal, setPrefVal] = useState("");
  const [dnaLoading, setDnaLoading] = useState(false);

  // Budget Optimizer state
  const [optBudget, setOptBudget] = useState("500");
  const [optPeople, setOptPeople] = useState("2");
  const [optMode, setOptMode] = useState("BEST_VALUE");
  const [optResult, setOptResult] = useState<any>(null);
  const [optBusy, setOptBusy] = useState(false);

  // Group Consensus state
  const [groupBudget, setGroupBudget] = useState("1200");
  const [members, setMembers] = useState([
    { name: "Friend 1 (Jain)", diet: "jain", allergens: [] as string[], spice_preference: 2 },
    { name: "Friend 2 (Spicy Veg)", diet: "veg", allergens: [] as string[], spice_preference: 4 },
    { name: "Friend 3 (Non-Veg)", diet: "nonveg", allergens: [] as string[], spice_preference: 3 },
  ]);
  const [groupResult, setGroupResult] = useState<any>(null);
  const [groupBusy, setGroupBusy] = useState(false);

  // Explainable Recs state
  const [recs, setRecs] = useState<any[]>([]);
  const [expandedRec, setExpandedRec] = useState<string | null>(null);

  const loadDna = useCallback(async () => {
    setDnaLoading(true);
    try {
      const res = await api.get("/api/food-dna");
      setDna(res.data);
    } finally {
      setDnaLoading(false);
    }
  }, []);

  const loadRecs = useCallback(async () => {
    const res = await api.get("/api/concierge/recommendations", { params: { limit: 6 } });
    setRecs(res.data.recommendations || []);
  }, []);

  useEffect(() => {
    loadDna();
    loadRecs();
  }, [loadDna, loadRecs]);

  const handleAddPref = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!prefVal.trim()) return;
    await api.post("/api/food-dna/preferences", {
      category: prefCat,
      value: prefVal.trim(),
      source: "explicit",
      confidence: 1.0,
    });
    setPrefVal("");
    await loadDna();
    await loadRecs();
  };

  const handleDeletePref = async (id: string) => {
    await api.delete(`/api/food-dna/preferences/${id}`);
    await loadDna();
    await loadRecs();
  };

  const handleOptimizeBudget = async (e: React.FormEvent) => {
    e.preventDefault();
    setOptBusy(true);
    try {
      const res = await api.post("/api/concierge/optimize-budget", {
        budget: Number(optBudget),
        people: Number(optPeople),
        mode: optMode,
      });
      setOptResult(res.data);
    } finally {
      setOptBusy(false);
    }
  };

  const loadComboToCart = async (combo: any) => {
    await api.delete("/api/cart");
    for (const item of combo.items) {
      await api.post("/api/cart/items", { dish_id: item.dish_id, quantity: item.quantity });
    }
    await refreshCart();
    navigate("/");
  };

  const handlePlanGroup = async (e: React.FormEvent) => {
    e.preventDefault();
    setGroupBusy(true);
    try {
      const res = await api.post("/api/groups", {
        title: "Friends Meal",
        total_budget: groupBudget ? Number(groupBudget) : null,
        members,
      });
      setGroupResult(res.data);
    } finally {
      setGroupBusy(false);
    }
  };

  const toggleGroupApprove = async (groupId: string, itemId: string, approved: boolean) => {
    const res = await api.post(`/api/groups/${groupId}/items/${itemId}/approve`, { approved });
    setGroupResult((prev: any) => ({ ...prev, group: res.data }));
  };

  const loadGroupToCart = async (groupId: string) => {
    await api.post(`/api/groups/${groupId}/load-cart`);
    await refreshCart();
    navigate("/");
  };

  const handleRunMission = async (e: React.FormEvent) => {
    e.preventDefault();
    setMissionBusy(true);
    setWhatIfResult(null);
    try {
      const res = await api.post("/api/missions", { objective: missionObj });
      setMissionResult(res.data);
      setWhatIfBudget(String(Math.round(res.data.budget + 200)));
      setWhatIfPeople(String(res.data.people));
    } finally {
      setMissionBusy(false);
    }
  };

  const handleRunWhatIf = async () => {
    if (!missionResult) return;
    const res = await api.post("/api/missions/what-if", {
      baseline_budget: missionResult.budget,
      baseline_people: missionResult.people,
      new_budget: Number(whatIfBudget),
      new_people: Number(whatIfPeople),
    });
    setWhatIfResult(res.data);
  };

  const handleCravingSearch = async (e: React.FormEvent) => {
    e.preventDefault();
    const res = await api.post("/api/missions/craving", { craving: cravingText });
    setCravingResult(res.data);
  };

  const openPassport = async (dishId: string) => {
    const res = await api.get(`/api/missions/passport/${dishId}`);
    setPassportModal(res.data);
  };

  const handleMenuVisionFile = (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    const reader = new FileReader();
    reader.onload = () => {
      const raw = String(reader.result || "");
      setVisionImgB64(raw.includes(",") ? raw.split(",")[1] : raw);
    };
    reader.readAsDataURL(file);
  };

  const handleAnalyzeVision = async (e: React.FormEvent) => {
    e.preventDefault();
    setVisionBusy(true);
    try {
      const res = await api.post("/api/missions/menu-vision", {
        image_base64: visionImgB64,
        hint_text: visionHint,
      });
      setVisionResult(res.data);
    } finally {
      setVisionBusy(false);
    }
  };

  return (
    <div className="min-h-screen bg-[#F8F7F4] text-stone-900 p-4 md:p-8">
      <div className="mx-auto max-w-5xl space-y-6">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-3">
            <Link
              to="/"
              className="inline-flex items-center gap-1.5 rounded-xl border border-stone-200 bg-white px-3 py-2 text-xs font-semibold text-stone-700 hover:border-[#FF5200] hover:text-[#FF5200]"
            >
              <ArrowLeft className="h-4 w-4" />
              Back to Genie Chat
            </Link>
            <div>
              <h1 className="text-xl font-extrabold text-stone-900">Twiggy Genie 2.0 — Food Concierge</h1>
              <p className="text-xs text-stone-500">
                Personal Food DNA · Food Trust Engine · Smart Budget Optimizer · Group Consensus
              </p>
            </div>
          </div>
          <span className="rounded-full bg-emerald-50 border border-emerald-200 px-3 py-1 text-xs font-bold text-emerald-700">
            <ShieldCheck className="mr-1 inline h-3.5 w-3.5" />
            {user?.profile?.diet?.toUpperCase()} · {user?.profile?.city}
          </span>
        </div>

        {/* Navigation Tabs */}
        <div className="grid grid-cols-2 gap-2 rounded-2xl border border-stone-200 bg-white p-1.5 shadow-xs sm:grid-cols-4 lg:grid-cols-7">
          {[
            { id: "mission", label: "Food Mission", icon: Compass },
            { id: "craving", label: "Craving AI", icon: Flame },
            { id: "vision", label: "Menu Vision", icon: Camera },
            { id: "dna", label: "Food DNA", icon: Dna },
            { id: "budget", label: "Budget Opt.", icon: Calculator },
            { id: "group", label: "Group Feast", icon: Users },
            { id: "recs", label: "Explained", icon: Sparkles },
          ].map((t) => {
            const Icon = t.icon;
            return (
              <button
                key={t.id}
                type="button"
                onClick={() => setTab(t.id as TabId)}
                className={`flex items-center justify-center gap-2 rounded-xl py-2.5 text-xs font-bold transition-all cursor-pointer ${
                  tab === t.id
                    ? "bg-[#FF5200] text-white shadow-sm"
                    : "text-stone-600 hover:bg-stone-100"
                }`}
              >
                <Icon className="h-4 w-4" />
                {t.label}
              </button>
            );
          })}
        </div>

        {/* TAB: FOOD MISSION & WHAT-IF SIMULATOR */}
        {tab === "mission" && (
          <div className="space-y-6">
            <div className="rounded-2xl border border-stone-200 bg-white p-5 shadow-xs space-y-4">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div>
                  <h2 className="text-base font-bold text-stone-900">Genie Food Mission Mode &amp; What-If Simulator</h2>
                  <p className="text-xs text-stone-500">
                    Describe your complete meal mission; Genie plans, allocates budget, and lets you simulate changes.
                  </p>
                </div>
                <button
                  type="button"
                  onClick={() =>
                    setMissionObj(
                      "I have ₹700. I need dinner for four people. Find the best combination near me and don't place an order without asking."
                    )
                  }
                  className="rounded-xl bg-orange-50 border border-orange-200 px-3 py-1.5 text-xs font-bold text-[#FF5200] cursor-pointer"
                >
                  Load Competition Demo
                </button>
              </div>

              <form onSubmit={handleRunMission} className="flex flex-col gap-3 sm:flex-row">
                <input
                  value={missionObj}
                  onChange={(e) => setMissionObj(e.target.value)}
                  className="flex-1 rounded-xl border border-stone-200 px-3.5 py-2.5 text-sm text-stone-900 focus:border-[#FF5200] focus:outline-none"
                />
                <button
                  type="submit"
                  disabled={missionBusy}
                  className="rounded-xl bg-[#FF5200] px-5 py-2.5 text-sm font-bold text-white hover:bg-[#e54900] cursor-pointer"
                >
                  {missionBusy ? "Planning Mission..." : "Execute Mission"}
                </button>
              </form>

              {missionResult && (
                <div className="grid gap-4 md:grid-cols-2 pt-2">
                  <div className="rounded-2xl border border-stone-200 bg-stone-50 p-4 space-y-2 text-xs">
                    <div className="flex justify-between font-bold text-stone-900">
                      <span>Mission Status: {missionResult.status.toUpperCase()}</span>
                      <span>
                        {missionResult.people} people · ₹{missionResult.budget}
                      </span>
                    </div>
                    <ul className="space-y-1 text-stone-600">
                      {missionResult.steps_completed?.map((s: string, i: number) => (
                        <li key={i}>✓ {s}</li>
                      ))}
                    </ul>
                    {missionResult.allocated_plan?.primary_plan && (
                      <div className="mt-3 rounded-xl border border-stone-200 bg-white p-3 space-y-1.5">
                        <p className="font-bold text-stone-900">
                          {missionResult.allocated_plan.primary_plan.restaurant_name} (₹
                          {missionResult.allocated_plan.primary_plan.estimated_total})
                        </p>
                        {missionResult.allocated_plan.primary_plan.items.map((it: any) => (
                          <div key={it.dish_id} className="flex justify-between">
                            <span>
                              {it.dish_name} × {it.quantity}
                            </span>
                            <button
                              type="button"
                              onClick={() => openPassport(it.dish_id)}
                              className="text-[#FF5200] font-semibold hover:underline cursor-pointer"
                            >
                              Passport
                            </button>
                          </div>
                        ))}
                        <button
                          type="button"
                          onClick={async () => {
                            await api.post(`/api/missions/${missionResult.id}/load-cart`);
                            await refreshCart();
                            navigate("/");
                          }}
                          className="mt-2 w-full rounded-xl bg-emerald-600 py-2 text-xs font-bold text-white hover:bg-emerald-500 cursor-pointer"
                        >
                          Approve &amp; Load Mission Into Cart
                        </button>
                      </div>
                    )}
                  </div>

                  {/* What-If Simulator */}
                  <div className="rounded-2xl border border-orange-200 bg-orange-50/40 p-4 space-y-3 text-xs">
                    <div className="flex items-center gap-2 font-bold text-stone-900">
                      <SlidersHorizontal className="h-4 w-4 text-[#FF5200]" />
                      <span>What-If Meal Simulator</span>
                    </div>
                    <div className="grid grid-cols-2 gap-2">
                      <div>
                        <label className="block text-stone-500 mb-1">What if Budget (₹)</label>
                        <input
                          type="number"
                          value={whatIfBudget}
                          onChange={(e) => setWhatIfBudget(e.target.value)}
                          className="w-full rounded-lg border border-stone-200 bg-white px-2.5 py-1.5"
                        />
                      </div>
                      <div>
                        <label className="block text-stone-500 mb-1">What if People</label>
                        <input
                          type="number"
                          value={whatIfPeople}
                          onChange={(e) => setWhatIfPeople(e.target.value)}
                          className="w-full rounded-lg border border-stone-200 bg-white px-2.5 py-1.5"
                        />
                      </div>
                    </div>
                    <button
                      type="button"
                      onClick={handleRunWhatIf}
                      className="w-full rounded-xl bg-stone-900 py-2 font-bold text-white hover:bg-stone-800 cursor-pointer"
                    >
                      Simulate Scenario
                    </button>
                    {whatIfResult && (
                      <div className="rounded-xl border border-stone-200 bg-white p-3 space-y-1">
                        {whatIfResult.benefits?.map((b: string, i: number) => (
                          <p key={i} className="text-stone-700">
                            • {b}
                          </p>
                        ))}
                        {whatIfResult.simulated && (
                          <p className="font-bold text-[#FF5200] pt-1">
                            Simulated: {whatIfResult.simulated.restaurant_name} · ₹
                            {whatIfResult.simulated.estimated_total} ({whatIfResult.simulated.avg_dish_rating}★)
                          </p>
                        )}
                      </div>
                    )}
                  </div>
                </div>
              )}
            </div>
          </div>
        )}

        {/* TAB: CRAVING INTELLIGENCE */}
        {tab === "craving" && (
          <div className="rounded-2xl border border-stone-200 bg-white p-5 shadow-xs space-y-4">
            <h2 className="text-base font-bold text-stone-900">Craving Intelligence</h2>
            <form onSubmit={handleCravingSearch} className="flex gap-2">
              <input
                value={cravingText}
                onChange={(e) => setCravingText(e.target.value)}
                placeholder="e.g. crispy, cheesy and spicy or light but filling"
                className="flex-1 rounded-xl border border-stone-200 px-3.5 py-2 text-sm"
              />
              <button
                type="submit"
                className="rounded-xl bg-[#FF5200] px-4 py-2 text-xs font-bold text-white hover:bg-[#e54900] cursor-pointer"
              >
                Match Craving
              </button>
            </form>
            {cravingResult && (
              <div className="grid gap-3 sm:grid-cols-2">
                {cravingResult.matches?.map((m: any) => (
                  <div key={m.dish_id} className="rounded-xl border border-stone-200 bg-stone-50 p-3.5 text-xs space-y-1.5">
                    <div className="flex justify-between font-bold text-stone-900">
                      <span>{m.dish_name}</span>
                      <span>₹{m.price}</span>
                    </div>
                    <p className="text-stone-500">
                      {m.restaurant_name} · Spice {m.spice_level}/5 · {m.rating}★
                    </p>
                    <p className="text-stone-700">{m.explanation}</p>
                    <div className="flex gap-2 pt-1">
                      <button
                        type="button"
                        onClick={() => openPassport(m.dish_id)}
                        className="rounded-lg border border-stone-200 bg-white px-2.5 py-1 font-semibold text-stone-700 cursor-pointer"
                      >
                        <FileCheck2 className="mr-1 inline h-3 w-3 text-[#FF5200]" />
                        Decision Passport
                      </button>
                      <button
                        type="button"
                        onClick={async () => {
                          await api.post("/api/cart/items", { dish_id: m.dish_id, quantity: 1 });
                          await refreshCart();
                          navigate("/");
                        }}
                        className="rounded-lg bg-[#FF5200] px-2.5 py-1 font-bold text-white cursor-pointer"
                      >
                        Add to Cart
                      </button>
                    </div>
                  </div>
                ))}
              </div>
            )}
          </div>
        )}

        {/* TAB: MENU VISION */}
        {tab === "vision" && (
          <div className="rounded-2xl border border-stone-200 bg-white p-5 shadow-xs space-y-4">
            <h2 className="text-base font-bold text-stone-900">Genie Menu Vision</h2>
            <p className="text-xs text-stone-500">
              Upload a menu or dish photo to match against verified restaurant dishes. Image estimates are clearly labelled as unverified.
            </p>
            <form onSubmit={handleAnalyzeVision} className="space-y-3 text-xs">
              <input type="file" accept="image/*" onChange={handleMenuVisionFile} className="block text-stone-600" />
              <input
                value={visionHint}
                onChange={(e) => setVisionHint(e.target.value)}
                placeholder="Optional dish keywords (e.g. paneer, dosa, biryani)"
                className="w-full rounded-xl border border-stone-200 px-3 py-2 text-sm"
              />
              <button
                type="submit"
                disabled={visionBusy}
                className="rounded-xl bg-[#FF5200] px-4 py-2 font-bold text-white hover:bg-[#e54900] cursor-pointer"
              >
                {visionBusy ? "Analyzing..." : "Analyze & Match Catalogue"}
              </button>
            </form>
            {visionResult && (
              <div className="space-y-3">
                <div className="rounded-xl border border-amber-200 bg-amber-50 p-3 text-xs text-amber-900">
                  {visionResult.uncertainty_notice}
                </div>
                <div className="grid gap-3 sm:grid-cols-2">
                  {visionResult.verified_catalogue_matches?.map((d: any) => (
                    <div key={d.dish_id} className="rounded-xl border border-stone-200 bg-stone-50 p-3 text-xs">
                      <p className="font-bold text-stone-900">
                        {d.dish_name} · ₹{d.price}
                      </p>
                      <p className="text-stone-500">
                        {d.restaurant_name} · {d.trust_status}
                      </p>
                    </div>
                  ))}
                </div>
              </div>
            )}
          </div>
        )}

        {/* TAB 1: FOOD DNA */}
        {tab === "dna" && (
          <div className="grid gap-6 md:grid-cols-2">
            <div className="rounded-2xl border border-stone-200 bg-white p-5 shadow-xs">
              <h2 className="text-base font-bold text-stone-900">Your Food DNA</h2>
              <p className="mt-1 text-xs text-stone-500">
                Explicit preferences are saved permanently; inferred patterns never override safety rules.
              </p>

              <form onSubmit={handleAddPref} className="mt-4 flex flex-wrap gap-2">
                <select
                  value={prefCat}
                  onChange={(e) => setPrefCat(e.target.value)}
                  className="rounded-xl border border-stone-200 bg-stone-50 px-3 py-2 text-xs font-medium text-stone-800"
                >
                  <option value="cuisine">Preferred Cuisine</option>
                  <option value="ingredient_like">Liked Ingredient</option>
                  <option value="ingredient_dislike">Disliked Ingredient</option>
                  <option value="spice_level">Spice Level (mild/spicy)</option>
                  <option value="price_range">Price Range</option>
                </select>
                <input
                  value={prefVal}
                  onChange={(e) => setPrefVal(e.target.value)}
                  placeholder="e.g. North Indian, paneer, mild"
                  className="flex-1 rounded-xl border border-stone-200 bg-white px-3 py-2 text-xs text-stone-900 focus:border-[#FF5200] focus:outline-none"
                />
                <button
                  type="submit"
                  className="inline-flex items-center gap-1 rounded-xl bg-[#FF5200] px-3.5 py-2 text-xs font-bold text-white hover:bg-[#e54900] cursor-pointer"
                >
                  <Plus className="h-3.5 w-3.5" /> Save
                </button>
              </form>

              <div className="mt-5 space-y-2">
                {dnaLoading ? (
                  <p className="text-xs text-stone-400">Loading Food DNA...</p>
                ) : dna ? (
                  Object.entries(dna.preferences || {}).flatMap(([groupName, items]: [string, any]) =>
                    items.map((p: any) => (
                      <div
                        key={p.id}
                        className="flex items-center justify-between rounded-xl border border-stone-200 bg-stone-50/70 px-3 py-2 text-xs"
                      >
                        <div>
                          <span className="font-bold text-stone-900">{p.value}</span>
                          <span className="ml-2 text-stone-500">({groupName.replace("_", " ")})</span>
                          <span className="ml-2 rounded-full bg-orange-50 px-2 py-0.5 text-[10px] font-semibold text-[#FF5200]">
                            {p.source}
                          </span>
                        </div>
                        <button
                          type="button"
                          onClick={() => handleDeletePref(p.id)}
                          className="text-stone-400 hover:text-rose-600 cursor-pointer"
                        >
                          <Trash2 className="h-3.5 w-3.5" />
                        </button>
                      </div>
                    ))
                  )
                ) : null}
              </div>
            </div>

            <div className="rounded-2xl border border-stone-200 bg-white p-5 shadow-xs space-y-4">
              <h2 className="text-base font-bold text-stone-900">Safety & Ordering Profile</h2>
              <div className="space-y-2 text-xs">
                <div className="flex justify-between rounded-xl bg-stone-50 p-3">
                  <span className="text-stone-500">Dietary Rule</span>
                  <span className="font-bold text-emerald-700">{dna?.dietary_preference?.toUpperCase()}</span>
                </div>
                <div className="flex justify-between rounded-xl bg-stone-50 p-3">
                  <span className="text-stone-500">Blocked Allergens</span>
                  <span className="font-bold text-rose-600">
                    {dna?.allergens?.length ? dna.allergens.join(", ") : "None"}
                  </span>
                </div>
                <div className="flex justify-between rounded-xl bg-stone-50 p-3">
                  <span className="text-stone-500">Default Budget</span>
                  <span className="font-bold text-stone-900">
                    {dna?.default_budget ? `₹${dna.default_budget}` : "Not set"}
                  </span>
                </div>
              </div>
              {dna?.inferred_patterns?.top_ordered_cuisines?.length > 0 && (
                <div>
                  <p className="mb-2 text-xs font-bold text-stone-700">Inferred Order Patterns</p>
                  <div className="flex flex-wrap gap-2">
                    {dna.inferred_patterns.top_ordered_cuisines.map((c: any) => (
                      <span
                        key={c.cuisine}
                        className="rounded-full border border-stone-200 bg-stone-50 px-3 py-1 text-xs text-stone-700"
                      >
                        {c.cuisine} ({c.order_count} orders)
                      </span>
                    ))}
                  </div>
                </div>
              )}
            </div>
          </div>
        )}

        {/* TAB 2: BUDGET OPTIMIZER */}
        {tab === "budget" && (
          <div className="rounded-2xl border border-stone-200 bg-white p-5 shadow-xs space-y-5">
            <form onSubmit={handleOptimizeBudget} className="grid gap-3 sm:grid-cols-4">
              <div>
                <label className="mb-1 block text-xs font-medium text-stone-500">Total Budget (₹)</label>
                <input
                  type="number"
                  value={optBudget}
                  onChange={(e) => setOptBudget(e.target.value)}
                  className="w-full rounded-xl border border-stone-200 px-3 py-2 text-sm"
                />
              </div>
              <div>
                <label className="mb-1 block text-xs font-medium text-stone-500">People</label>
                <input
                  type="number"
                  min={1}
                  max={10}
                  value={optPeople}
                  onChange={(e) => setOptPeople(e.target.value)}
                  className="w-full rounded-xl border border-stone-200 px-3 py-2 text-sm"
                />
              </div>
              <div>
                <label className="mb-1 block text-xs font-medium text-stone-500">Optimization Mode</label>
                <select
                  value={optMode}
                  onChange={(e) => setOptMode(e.target.value)}
                  className="w-full rounded-xl border border-stone-200 px-3 py-2 text-sm"
                >
                  <option value="BEST_VALUE">BEST_VALUE</option>
                  <option value="CHEAPEST">CHEAPEST</option>
                  <option value="BEST_RATED">BEST_RATED</option>
                </select>
              </div>
              <div className="flex items-end">
                <button
                  type="submit"
                  disabled={optBusy}
                  className="w-full rounded-xl bg-[#FF5200] py-2.5 text-sm font-bold text-white hover:bg-[#e54900] cursor-pointer"
                >
                  {optBusy ? "Optimizing..." : "Optimize Meal"}
                </button>
              </div>
            </form>

            {optResult && !optResult.found && (
              <div className="rounded-xl border border-amber-200 bg-amber-50 p-4 text-xs text-amber-900">
                {optResult.reason}
              </div>
            )}

            {optResult?.combinations?.length > 0 && (
              <div className="grid gap-4 md:grid-cols-2">
                {optResult.combinations.map((c: any) => (
                  <div key={c.restaurant_id} className="rounded-2xl border border-stone-200 bg-stone-50/70 p-4 space-y-3">
                    <div className="flex items-start justify-between">
                      <div>
                        <h3 className="font-bold text-stone-900">{c.restaurant_name}</h3>
                        <p className="text-xs text-stone-500">
                          {c.cuisine} · {c.restaurant_rating}★ · ~{c.estimated_eta_minutes} mins
                        </p>
                      </div>
                      <span className="rounded-full bg-orange-100 px-2.5 py-0.5 text-[10px] font-bold text-[#FF5200]">
                        {c.optimization_mode}
                      </span>
                    </div>
                    <div className="space-y-1 text-xs">
                      {c.items.map((it: any) => (
                        <div key={it.dish_id} className="flex justify-between text-stone-700">
                          <span>
                            {it.dish_name} × {it.quantity}
                          </span>
                          <span className="font-semibold">₹{it.subtotal}</span>
                        </div>
                      ))}
                    </div>
                    <p className="text-[11px] text-stone-600">{c.explanation}</p>
                    <div className="flex items-center justify-between border-t border-stone-200 pt-2.5">
                      <div className="text-xs">
                        <span className="font-extrabold text-stone-900">Total: ₹{c.estimated_total}</span>
                        <span className="ml-2 text-emerald-700">(Saved ₹{c.remaining_budget})</span>
                      </div>
                      <button
                        type="button"
                        onClick={() => loadComboToCart(c)}
                        className="rounded-xl bg-[#FF5200] px-3 py-1.5 text-xs font-bold text-white hover:bg-[#e54900] cursor-pointer"
                      >
                        Load Into Cart
                      </button>
                    </div>
                  </div>
                ))}
              </div>
            )}
          </div>
        )}

        {/* TAB 3: GROUP CONSENSUS */}
        {tab === "group" && (
          <div className="rounded-2xl border border-stone-200 bg-white p-5 shadow-xs space-y-5">
            <form onSubmit={handlePlanGroup} className="space-y-4">
              <div className="flex flex-wrap items-end justify-between gap-3">
                <div className="w-48">
                  <label className="mb-1 block text-xs font-medium text-stone-500">Group Budget (₹)</label>
                  <input
                    type="number"
                    value={groupBudget}
                    onChange={(e) => setGroupBudget(e.target.value)}
                    className="w-full rounded-xl border border-stone-200 px-3 py-2 text-sm"
                  />
                </div>
                <div className="flex gap-2">
                  <button
                    type="button"
                    onClick={() =>
                      setMembers((prev) => [
                        ...prev,
                        { name: `Friend ${prev.length + 1}`, diet: "veg", allergens: [], spice_preference: 3 },
                      ])
                    }
                    className="rounded-xl border border-stone-200 px-3 py-2 text-xs font-semibold text-stone-700 hover:bg-stone-50 cursor-pointer"
                  >
                    + Add Member
                  </button>
                  <button
                    type="submit"
                    disabled={groupBusy}
                    className="rounded-xl bg-[#FF5200] px-4 py-2 text-xs font-bold text-white hover:bg-[#e54900] cursor-pointer"
                  >
                    {groupBusy ? "Finding Consensus..." : "Find Group Meal"}
                  </button>
                </div>
              </div>

              <div className="grid gap-2 sm:grid-cols-3">
                {members.map((m, idx) => (
                  <div key={idx} className="rounded-xl border border-stone-200 bg-stone-50 p-3 space-y-2 text-xs">
                    <input
                      value={m.name}
                      onChange={(e) => {
                        const copy = [...members];
                        copy[idx].name = e.target.value;
                        setMembers(copy);
                      }}
                      className="w-full rounded-lg border border-stone-200 bg-white px-2.5 py-1.5 font-semibold"
                    />
                    <select
                      value={m.diet}
                      onChange={(e) => {
                        const copy = [...members];
                        copy[idx].diet = e.target.value;
                        setMembers(copy);
                      }}
                      className="w-full rounded-lg border border-stone-200 bg-white px-2.5 py-1.5"
                    >
                      <option value="veg">Veg</option>
                      <option value="jain">Jain</option>
                      <option value="eggetarian">Eggetarian</option>
                      <option value="nonveg">Non-Veg</option>
                    </select>
                  </div>
                ))}
              </div>
            </form>

            {groupResult && !groupResult.found && (
              <div className="rounded-xl border border-amber-200 bg-amber-50 p-4 text-xs text-amber-900">
                {groupResult.reason}
              </div>
            )}

            {groupResult?.found && groupResult.group && (
              <div className="rounded-2xl border border-stone-200 bg-stone-50 p-4 space-y-3">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div>
                    <h3 className="font-bold text-stone-900">{groupResult.group.restaurant_name}</h3>
                    <p className="text-xs text-stone-600">{groupResult.explanation}</p>
                  </div>
                  <button
                    type="button"
                    onClick={() => loadGroupToCart(groupResult.group.id)}
                    className="rounded-xl bg-emerald-600 px-4 py-2 text-xs font-bold text-white hover:bg-emerald-500 cursor-pointer"
                  >
                    Load Group Into Cart (₹{groupResult.group.total_cost})
                  </button>
                </div>

                <div className="space-y-2">
                  {groupResult.group.items.map((it: any) => (
                    <div
                      key={it.id}
                      className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-stone-200 bg-white p-3 text-xs"
                    >
                      <div>
                        <p className="font-bold text-stone-900">
                          {it.member_name} ({it.member_diet.toUpperCase()}) → {it.dish_name}
                        </p>
                        <p className="text-stone-500">{it.compatibility_note}</p>
                      </div>
                      <div className="flex items-center gap-3">
                        <span className="font-bold text-stone-900">₹{it.subtotal}</span>
                        <button
                          type="button"
                          onClick={() => toggleGroupApprove(groupResult.group.id, it.id, !it.approved)}
                          className={`inline-flex items-center gap-1 rounded-lg px-2.5 py-1 font-semibold cursor-pointer ${
                            it.approved
                              ? "bg-emerald-100 text-emerald-700"
                              : "border border-stone-200 bg-stone-50 text-stone-600"
                          }`}
                        >
                          <CheckCircle2 className="h-3.5 w-3.5" />
                          {it.approved ? "Approved" : "Approve"}
                        </button>
                      </div>
                    </div>
                  ))}
                </div>
              </div>
            )}
          </div>
        )}

        {/* TAB 4: EXPLAINABLE RECOMMENDATIONS */}
        {tab === "recs" && (
          <div className="grid gap-4 md:grid-cols-2">
            {recs.map((r) => {
              const isOpen = expandedRec === r.dish_id;
              return (
                <div key={r.dish_id} className="rounded-2xl border border-stone-200 bg-white p-4 shadow-xs space-y-2.5">
                  <div className="flex items-start justify-between gap-2">
                    <div>
                      <h3 className="font-bold text-stone-900">{r.dish_name}</h3>
                      <p className="text-xs text-stone-500">
                        {r.restaurant_name} · {r.cuisine} · ~{r.eta_minutes}m
                      </p>
                    </div>
                    <span className="rounded-xl bg-orange-50 border border-orange-200 px-2.5 py-1 text-xs font-extrabold text-[#FF5200]">
                      Score {r.score}/100
                    </span>
                  </div>

                  <div className="flex flex-wrap items-center gap-2 text-[11px]">
                    <span className="rounded-full bg-emerald-50 border border-emerald-200 px-2 py-0.5 font-semibold text-emerald-700">
                      {r.trust_status}
                    </span>
                    <span className="font-bold text-stone-900">₹{r.price}</span>
                    <span className="text-stone-500">★ {r.rating}</span>
                  </div>

                  <button
                    type="button"
                    onClick={() => setExpandedRec(isOpen ? null : r.dish_id)}
                    className="flex items-center gap-1 text-xs font-semibold text-[#FF5200] cursor-pointer"
                  >
                    Why recommended?
                    {isOpen ? <ChevronUp className="h-3.5 w-3.5" /> : <ChevronDown className="h-3.5 w-3.5" />}
                  </button>

                  {isOpen && (
                    <ul className="list-disc ml-4 space-y-1 text-xs text-stone-600">
                      {r.key_reasons.map((reason: string, idx: number) => (
                        <li key={idx}>{reason}</li>
                      ))}
                      {r.trade_offs?.map((t: string, idx: number) => (
                        <li key={`t-${idx}`} className="text-amber-700">
                          Trade-off: {t}
                        </li>
                      ))}
                    </ul>
                  )}

                  <div className="pt-1">
                    <button
                      type="button"
                      onClick={async () => {
                        await api.post("/api/cart/items", { dish_id: r.dish_id, quantity: 1 });
                        await refreshCart();
                        navigate("/");
                      }}
                      className="rounded-xl bg-[#FF5200] px-3.5 py-1.5 text-xs font-bold text-white hover:bg-[#e54900] cursor-pointer"
                    >
                      Add to Cart
                    </button>
                  </div>
                </div>
              );
            })}
          </div>
        )}
        {/* Decision Passport Modal */}
        {passportModal && (
          <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 p-4 backdrop-blur-xs">
            <div className="w-full max-w-lg rounded-2xl border border-stone-200 bg-white p-5 shadow-2xl space-y-3 text-xs">
              <div className="flex items-center justify-between border-b border-stone-100 pb-2">
                <h3 className="text-base font-bold text-stone-900">
                  Decision Passport · {passportModal.dish_name}
                </h3>
                <button
                  type="button"
                  onClick={() => setPassportModal(null)}
                  className="text-stone-500 font-bold cursor-pointer"
                >
                  ✕
                </button>
              </div>
              <p className="text-stone-700">{passportModal.ai_assessment?.summary}</p>
              <div className="rounded-xl bg-emerald-50 border border-emerald-200 p-3 space-y-1">
                <p className="font-bold text-emerald-800">
                  Food Trust: {passportModal.food_trust?.status} (Confidence: {passportModal.ai_assessment?.confidence_level})
                </p>
                <p className="text-emerald-700">{passportModal.food_trust?.data_limitation_note}</p>
              </div>
              <div className="rounded-xl bg-amber-50 border border-amber-200 p-3">
                <p className="font-bold text-amber-900 mb-1">Unverified / Unavailable Fields:</p>
                <ul className="list-disc ml-4 text-amber-800 space-y-0.5">
                  {passportModal.unverified_or_unavailable_fields?.map((u: string, i: number) => (
                    <li key={i}>{u}</li>
                  ))}
                </ul>
              </div>
            </div>
          </div>
        )}
      </div>
    </div>
  );
};
