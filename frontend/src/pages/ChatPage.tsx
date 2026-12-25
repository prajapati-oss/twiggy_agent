import React, { useCallback, useEffect, useRef, useState } from "react";
import {
  LogOut,
  Menu,
  MessageSquarePlus,
  Mic,
  Package,
  RotateCcw,
  Send,
  ShoppingBag,
  Sparkles,
  User as UserIcon,
  UtensilsCrossed,
  Volume2,
  VolumeX,
  X,
} from "lucide-react";
import { Link, useNavigate } from "react-router-dom";
import { CartPanel } from "../components/CartPanel";
import {
  ChatOrderStatusCard,
  ChatPreviewCard,
  extractOrderStatusFromTraces,
  extractPreviewFromTraces,
} from "../components/ChatOrderCards";
import { DishCarousel, extractDishesFromTraces } from "../components/DishCarousel";
import { MarkdownMessage } from "../components/MarkdownMessage";
import { OrderConfirmModal } from "../components/OrderConfirmModal";
import { ToolTraceList } from "../components/ToolTraceList";
import { api, streamChatMessage } from "../services/api";
import { useAuth } from "../store/AuthContext";
import type { ChatMessage, Conversation, OrderPreview, ToolTrace } from "../types";

const FOOD_CATEGORIES = [
  {
    name: "South Indian",
    tagline: "Dosa, Idli & Filter Coffee",
    img: "https://images.unsplash.com/photo-1630383249896-424e482df921?auto=format&fit=crop&w=400&q=80",
    prompt: "Show me top-rated South Indian restaurants open right now.",
  },
  {
    name: "North Indian",
    tagline: "Paneer, Dal & Tandoori",
    img: "https://images.unsplash.com/photo-1631452180519-c014fe946bc7?auto=format&fit=crop&w=400&q=80",
    prompt: "Find great North Indian restaurants and spicy dishes under ₹400.",
  },
  {
    name: "Biryani",
    tagline: "Aromatic Dum & Pulao",
    img: "https://images.unsplash.com/photo-1563379091339-03b21ab4a4f8?auto=format&fit=crop&w=400&q=80",
    prompt: "Recommend top-rated Biryani restaurants near me.",
  },
  {
    name: "Street Food",
    tagline: "Chaat, Samosa & Snacks",
    img: "https://images.unsplash.com/photo-1601050690597-df0568f70950?auto=format&fit=crop&w=400&q=80",
    prompt: "I want some tasty Street Food under ₹250 arriving fast.",
  },
  {
    name: "Chinese",
    tagline: "Noodles, Momos & Bowls",
    img: "https://images.unsplash.com/photo-1585032226651-759b368d7246?auto=format&fit=crop&w=400&q=80",
    prompt: "Show me spicy Chinese restaurants with dishes under ₹350.",
  },
  {
    name: "Healthy",
    tagline: "Fresh Salads & Protein",
    img: "https://images.unsplash.com/photo-1512621776951-a57141f2eefd?auto=format&fit=crop&w=400&q=80",
    prompt: "Suggest healthy, fresh meal options within my budget.",
  },
  {
    name: "Desserts",
    tagline: "Sweets, Cakes & Treats",
    img: "https://images.unsplash.com/photo-1589119908995-c6837fa14848?auto=format&fit=crop&w=400&q=80",
    prompt: "Show me the best Desserts and sweets places open now.",
  },
  {
    name: "Seafood",
    tagline: "Coastal & Grilled Specials",
    img: "https://images.unsplash.com/photo-1565557623262-b51c2513a641?auto=format&fit=crop&w=400&q=80",
    prompt: "Find top-rated Seafood restaurants open right now.",
  },
];

const SUGGESTED_PROMPTS = [
  "I want something spicy, vegetarian, under ₹300, arriving within 30 minutes.",
  "Mujhe ₹400 ke andar kuch spicy veg khana hai, peanuts mat dena.",
  "Order something quick under ₹250 for lunch.",
  "Where is my order?",
];

export const ChatPage: React.FC = () => {
  const { user, cart, logout, refreshCart } = useAuth();
  const navigate = useNavigate();

  const [conversations, setConversations] = useState<Conversation[]>([]);
  const [activeConvId, setActiveConvId] = useState<string | null>(null);
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [input, setInput] = useState("");
  const [streaming, setStreaming] = useState(false);
  const [liveTraces, setLiveTraces] = useState<ToolTrace[]>([]);
  const [liveText, setLiveText] = useState("");
  const [preview, setPreview] = useState<OrderPreview | null>(null);
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const [cartOpenMobile, setCartOpenMobile] = useState(false);
  const [voiceEnabled, setVoiceEnabled] = useState(false);
  const [suggestions, setSuggestions] = useState<{
    meal_period: string;
    time_prompt: string;
    last_order?: {
      order_id: string;
      restaurant_name: string;
      dish_id: string;
      dish_name: string;
      total_amount: number;
    } | null;
  } | null>(null);
  const [error, setError] = useState<string | null>(null);
  const bottomRef = useRef<HTMLDivElement>(null);

  const loadConversations = useCallback(async () => {
    const res = await api.get<Conversation[]>("/api/chat/conversations");
    setConversations(res.data);
    return res.data;
  }, []);

  const selectConversation = useCallback(async (id: string) => {
    setActiveConvId(id);
    const res = await api.get<Conversation>(`/api/chat/conversations/${id}`);
    setMessages(res.data.messages || []);
    setSidebarOpen(false);
  }, []);

  const createNewChat = useCallback(async () => {
    const res = await api.post<Conversation>("/api/chat/conversations", { title: "New Chat" });
    await loadConversations();
    setActiveConvId(res.data.id);
    setMessages([]);
    setSidebarOpen(false);
    return res.data.id;
  }, [loadConversations]);

  useEffect(() => {
    (async () => {
      try {
        const sug = await api.get("/api/chat/suggestions");
        setSuggestions(sug.data);
      } catch {
        // Non-critical
      }
      const list = await loadConversations();
      if (list.length > 0) {
        await selectConversation(list[0].id);
      } else {
        await createNewChat();
      }
    })();
  }, [loadConversations, selectConversation, createNewChat]);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, liveText, liveTraces]);

  const handleSend = async (promptText?: string) => {
    const text = (promptText ?? input).trim();
    if (!text || streaming) return;

    setError(null);
    let convId = activeConvId;
    if (!convId) {
      convId = await createNewChat();
    }

    const tempUserMsg: ChatMessage = {
      id: `local-${Date.now()}`,
      role: "user",
      content: text,
      created_at: new Date().toISOString(),
    };
    setMessages((prev) => [...prev, tempUserMsg]);
    if (!promptText) setInput("");
    setStreaming(true);
    setLiveTraces([]);
    setLiveText("");

    try {
      await streamChatMessage(convId, text, (event, data) => {
        if (event === "tool_start") {
          setLiveTraces((prev) => [...prev, { tool: String(data.tool), status: "running" }]);
        } else if (event === "tool_result") {
          setLiveTraces((prev) => {
            const copy = [...prev];
            const idx = copy.findIndex((t) => t.tool === data.tool && t.status === "running");
            const updated: ToolTrace = {
              tool: String(data.tool),
              status: data.status === "error" ? "error" : "ok",
              duration_ms: Number(data.duration_ms || 0),
            };
            if (idx >= 0) copy[idx] = updated;
            else copy.push(updated);
            return copy;
          });
        } else if (event === "text_delta") {
          setLiveText((prev) => prev + String(data.delta || ""));
        } else if (event === "error") {
          setError(String(data.message || "Streaming error"));
        }
      });

      await selectConversation(convId);
      await loadConversations();
      await refreshCart();
      if (voiceEnabled && "speechSynthesis" in window) {
        const latest = await api.get<Conversation>(`/api/chat/conversations/${convId}`);
        const lastMsg = latest.data.messages?.[latest.data.messages.length - 1];
        if (lastMsg?.role === "assistant") {
          window.speechSynthesis.cancel();
          const utter = new SpeechSynthesisUtterance(lastMsg.content.replace(/[*#`|_]/g, "").slice(0, 260));
          utter.lang = "en-IN";
          window.speechSynthesis.speak(utter);
        }
      }
    } catch (err: any) {
      setError(err?.message || "Failed to send message.");
    } finally {
      setStreaming(false);
      setLiveText("");
      setLiveTraces([]);
    }
  };

  const handleVoiceInput = () => {
    const SpeechRecognition = (window as any).SpeechRecognition || (window as any).webkitSpeechRecognition;
    if (!SpeechRecognition) {
      setError("Voice recognition is not supported in this browser.");
      return;
    }
    const recognition = new SpeechRecognition();
    recognition.lang = "en-IN";
    recognition.onresult = (event: any) => {
      const transcript = event.results[0][0].transcript;
      setInput((prev) => (prev ? `${prev} ${transcript}` : transcript));
    };
    recognition.start();
  };

  return (
    <div className="flex h-screen overflow-hidden bg-[#F8F7F4] text-stone-900">
      {/* Sidebar */}
      <aside
        className={`fixed inset-y-0 left-0 z-40 flex w-68 flex-col border-r border-stone-200/90 bg-white p-3.5 shadow-xs transition-transform lg:static lg:translate-x-0 ${
          sidebarOpen ? "translate-x-0" : "-translate-x-full"
        }`}
      >
        <div className="flex items-center justify-between px-2 py-2">
          <div className="flex items-center gap-2.5">
            <img
              src="/logo.jpg"
              alt="Twiggy Genie"
              className="h-10 w-10 rounded-xl border border-stone-200 bg-white object-cover shadow-xs"
            />
            <div>
              <span className="font-extrabold tracking-tight text-stone-900">Twiggy Genie</span>
              <p className="text-[10px] font-medium text-[#FF5200]">AI Food Concierge</p>
            </div>
          </div>
          <button onClick={() => setSidebarOpen(false)} className="lg:hidden text-stone-400 hover:text-stone-700">
            <X className="h-5 w-5" />
          </button>
        </div>

        <button
          onClick={createNewChat}
          className="mt-3 flex items-center justify-center gap-2 rounded-xl bg-[#FF5200] px-3 py-2.5 text-sm font-bold text-white shadow-md shadow-orange-500/20 hover:bg-[#e54900] transition-colors cursor-pointer"
        >
          <MessageSquarePlus className="h-4 w-4" />
          New Chat
        </button>

        <div className="mt-5 flex-1 space-y-1 overflow-y-auto">
          <p className="px-2 pb-1 text-[11px] font-bold uppercase tracking-wider text-stone-400">Conversations</p>
          {conversations.map((c) => (
            <button
              key={c.id}
              onClick={() => selectConversation(c.id)}
              className={`w-full truncate rounded-xl px-3 py-2 text-left text-xs transition-colors cursor-pointer ${
                c.id === activeConvId
                  ? "bg-orange-50 text-[#FF5200] font-semibold border border-orange-200/70"
                  : "text-stone-600 hover:bg-stone-100"
              }`}
            >
              {c.title}
            </button>
          ))}
        </div>

        <div className="mt-3 space-y-1 border-t border-stone-100 pt-3 text-xs font-medium">
          <Link
            to="/concierge"
            className="flex items-center gap-2.5 rounded-xl px-2.5 py-2 text-stone-700 hover:bg-orange-50 hover:text-[#FF5200]"
          >
            <Sparkles className="h-4 w-4 text-[#FF5200]" />
            Food DNA & Concierge
          </Link>
          <Link
            to="/browse"
            className="flex items-center gap-2.5 rounded-xl px-2.5 py-2 text-stone-700 hover:bg-orange-50 hover:text-[#FF5200]"
          >
            <UtensilsCrossed className="h-4 w-4 text-[#FF5200]" />
            Explore & Order Menu
          </Link>
          <Link
            to="/orders"
            className="flex items-center gap-2.5 rounded-xl px-2.5 py-2 text-stone-700 hover:bg-orange-50 hover:text-[#FF5200]"
          >
            <Package className="h-4 w-4 text-[#FF5200]" />
            Orders & Tracking
          </Link>
          <Link
            to="/profile"
            className="flex items-center gap-2.5 rounded-xl px-2.5 py-2 text-stone-700 hover:bg-orange-50 hover:text-[#FF5200]"
          >
            <UserIcon className="h-4 w-4 text-[#FF5200]" />
            Profile ({user?.profile?.diet || "veg"})
          </Link>
          <button
            onClick={logout}
            className="flex w-full items-center gap-2.5 rounded-xl px-2.5 py-2 text-rose-600 hover:bg-rose-50 cursor-pointer"
          >
            <LogOut className="h-4 w-4" />
            Sign Out
          </button>
        </div>
      </aside>

      {/* Main Chat Area */}
      <main className="flex flex-1 flex-col min-w-0">
        <header className="flex items-center justify-between border-b border-stone-200/80 bg-white/90 px-5 py-3.5 backdrop-blur-md">
          <div className="flex items-center gap-3">
            <button onClick={() => setSidebarOpen(true)} className="rounded-lg p-1.5 text-stone-500 lg:hidden">
              <Menu className="h-5 w-5" />
            </button>
            <div>
              <h2 className="text-sm font-bold text-stone-900">Genie Assistant</h2>
              <div className="flex flex-wrap items-center gap-1.5 text-[11px] text-stone-500">
                <span className="font-medium text-stone-700">{user?.profile?.city}</span>
                <span>·</span>
                <span className="rounded-full bg-emerald-50 px-2 py-0.5 font-semibold text-emerald-700 border border-emerald-200/60">
                  {user?.profile?.diet?.toUpperCase()}
                </span>
                {user?.profile?.allergens && user.profile.allergens.length > 0 && (
                  <span className="rounded-full bg-rose-50 px-2 py-0.5 font-semibold text-rose-600 border border-rose-200/60">
                    No {user.profile.allergens.join(", ")}
                  </span>
                )}
              </div>
            </div>
          </div>
          <div className="flex items-center gap-2">
            <button
              type="button"
              onClick={() => {
                if (voiceEnabled && "speechSynthesis" in window) window.speechSynthesis.cancel();
                setVoiceEnabled((v) => !v);
              }}
              title={voiceEnabled ? "Mute voice replies" : "Read replies aloud"}
              className={`flex items-center gap-1.5 rounded-xl border px-3 py-1.5 text-xs font-semibold transition-colors cursor-pointer ${
                voiceEnabled
                  ? "border-[#FF5200] bg-orange-50 text-[#FF5200]"
                  : "border-stone-200 bg-white text-stone-600 hover:bg-stone-50"
              }`}
            >
              {voiceEnabled ? <Volume2 className="h-4 w-4" /> : <VolumeX className="h-4 w-4" />}
              <span className="hidden sm:inline">{voiceEnabled ? "Voice On" : "Voice Off"}</span>
            </button>
            <button
              onClick={() => setCartOpenMobile(!cartOpenMobile)}
              className="flex items-center gap-1.5 rounded-xl border border-stone-200 bg-white px-3 py-1.5 text-xs font-semibold text-stone-800 shadow-xs xl:hidden cursor-pointer"
            >
              <ShoppingBag className="h-4 w-4 text-[#FF5200]" />
              Cart ({cart?.items.length || 0})
            </button>
          </div>
        </header>

        <div className="flex-1 overflow-y-auto p-4 sm:p-6 space-y-4">
          {messages.length === 0 && !streaming && (
            <div className="mx-auto max-w-3xl py-4 space-y-6">
              <div className="rounded-3xl border border-orange-200/80 bg-gradient-to-br from-[#FF5200] via-[#FF661A] to-amber-500 p-6 text-center text-white shadow-lg shadow-orange-500/15">
                <div className="mx-auto mb-3 flex h-12 w-12 items-center justify-center rounded-2xl bg-white text-[#FF5200] shadow-md">
                  <Sparkles className="h-6 w-6" />
                </div>
                <h3 className="text-xl font-extrabold">
                  Hi {user?.name?.split(" ")[0] || "there"}, what are you craving today?
                </h3>
                <p className="mx-auto mt-1.5 max-w-lg text-xs leading-relaxed text-white/90">
                  Pick a food category below to see safe dishes in{" "}
                  <span className="font-bold underline decoration-white/60">{user?.profile?.city || "your city"}</span>{" "}
                  for your <span className="font-bold">{user?.profile?.diet?.toUpperCase()}</span> diet, or tap a quick request.
                </p>
              </div>

              <div>
                <div className="mb-2.5 flex items-center justify-between px-1">
                  <h4 className="text-xs font-bold uppercase tracking-wider text-stone-500">
                    Explore by Food Category
                  </h4>
                  <Link to="/browse" className="text-xs font-bold text-[#FF5200] hover:underline">
                    Open Visual Menu →
                  </Link>
                </div>
                <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
                  {FOOD_CATEGORIES.map((cat) => (
                    <button
                      key={cat.name}
                      type="button"
                      onClick={() => handleSend(cat.prompt)}
                      className="group overflow-hidden rounded-2xl border border-stone-200/90 bg-white text-left shadow-xs transition-all hover:border-[#FF5200]/60 hover:shadow-md hover:-translate-y-0.5 cursor-pointer"
                    >
                      <div className="relative h-20 w-full overflow-hidden bg-stone-100">
                        <img
                          src={cat.img}
                          alt={cat.name}
                          loading="lazy"
                          className="h-full w-full object-cover transition-transform duration-300 group-hover:scale-105"
                        />
                        <div className="absolute inset-0 bg-gradient-to-t from-black/40 via-transparent to-transparent" />
                      </div>
                      <div className="p-2.5">
                        <p className="text-xs font-bold text-stone-900 group-hover:text-[#FF5200]">{cat.name}</p>
                        <p className="truncate text-[10px] text-stone-500">{cat.tagline}</p>
                      </div>
                    </button>
                  ))}
                </div>
              </div>

              <div>
                <h4 className="mb-2.5 px-1 text-xs font-bold uppercase tracking-wider text-stone-500">
                  {suggestions?.meal_period ? `${suggestions.meal_period} & Quick Requests` : "Quick Requests"}
                </h4>
                <div className="grid gap-2.5 sm:grid-cols-2">
                  {suggestions?.last_order && (
                    <button
                      type="button"
                      onClick={async () => {
                        await api.post("/api/cart/items", {
                          dish_id: suggestions.last_order!.dish_id,
                          quantity: 1,
                        });
                        await refreshCart();
                        await handleSend(`Preview my usual ${suggestions.last_order!.dish_name} order`);
                      }}
                      className="flex items-center justify-between gap-2 rounded-2xl border border-orange-300 bg-orange-50/70 p-3.5 text-left text-xs font-semibold text-stone-800 shadow-xs transition-all hover:border-[#FF5200] cursor-pointer"
                    >
                      <div>
                        <p className="flex items-center gap-1.5 text-[#FF5200] font-bold">
                          <RotateCcw className="h-3.5 w-3.5" />
                          Reorder Your Usual
                        </p>
                        <p className="mt-0.5 text-stone-700">
                          {suggestions.last_order.dish_name} · ₹{suggestions.last_order.total_amount}
                        </p>
                      </div>
                      <span className="rounded-lg bg-[#FF5200] px-2.5 py-1 text-[11px] font-bold text-white">
                        1-Tap
                      </span>
                    </button>
                  )}
                  {suggestions?.time_prompt && (
                    <button
                      type="button"
                      onClick={() => handleSend(suggestions.time_prompt)}
                      className="rounded-2xl border border-emerald-200 bg-emerald-50/60 p-3.5 text-left text-xs font-semibold text-emerald-900 shadow-xs transition-all hover:border-emerald-400 cursor-pointer"
                    >
                      <span className="block text-[10px] font-bold uppercase tracking-wider text-emerald-700">
                        {suggestions.meal_period} Pick
                      </span>
                      {suggestions.time_prompt}
                    </button>
                  )}
                  {SUGGESTED_PROMPTS.map((p, i) => (
                    <button
                      key={i}
                      type="button"
                      onClick={() => handleSend(p)}
                      className="rounded-2xl border border-stone-200/90 bg-white p-3.5 text-left text-xs font-medium text-stone-700 shadow-xs transition-all hover:border-[#FF5200]/60 hover:bg-orange-50/40 cursor-pointer"
                    >
                      {p}
                    </button>
                  ))}
                </div>
              </div>
            </div>
          )}

          {messages.map((m, idx) => {
            const isLastAssistant =
              m.role === "assistant" && idx === messages.length - 1 && !streaming;
            const asksForAction =
              isLastAssistant &&
              (m.content.toLowerCase().includes("place the order") ||
                m.content.toLowerCase().includes("place this order") ||
                m.content.toLowerCase().includes("confirmation"));

            return (
              <div key={m.id} className={`flex gap-3 ${m.role === "user" ? "justify-end" : "justify-start"}`}>
                {m.role === "assistant" && (
                  <div className="mt-1 flex h-8 w-8 shrink-0 items-center justify-center rounded-xl bg-[#FF5200] text-white shadow-sm shadow-orange-500/20">
                    <Sparkles className="h-4 w-4" />
                  </div>
                )}
                <div
                  className={`max-w-2xl rounded-2xl px-4 py-3 text-sm ${
                    m.role === "user"
                      ? "bg-gradient-to-r from-[#FF5200] to-[#FF6B2B] text-white font-medium shadow-md shadow-orange-500/15"
                      : "border border-stone-200/90 bg-white text-stone-800 shadow-xs"
                  }`}
                >
                  {m.role === "assistant" && m.tool_calls && m.tool_calls.length > 0 && (
                    <ToolTraceList traces={m.tool_calls} />
                  )}
                  {m.role === "user" ? (
                    <div className="whitespace-pre-wrap">{m.content}</div>
                  ) : (
                    <>
                      <MarkdownMessage content={m.content} />
                      <DishCarousel
                        dishes={extractDishesFromTraces(m.tool_calls)}
                        onCartUpdated={refreshCart}
                      />
                      {(() => {
                        const prevCard = extractPreviewFromTraces(m.tool_calls);
                        if (prevCard && activeConvId) {
                          return (
                            <ChatPreviewCard
                              preview={prevCard}
                              conversationId={activeConvId}
                              onOrderPlaced={async () => {
                                await selectConversation(activeConvId);
                                await refreshCart();
                              }}
                            />
                          );
                        }
                        const statusCard = extractOrderStatusFromTraces(m.tool_calls);
                        if (statusCard) {
                          return <ChatOrderStatusCard order={statusCard} />;
                        }
                        return null;
                      })()}
                    </>
                  )}
                  {asksForAction && cart && cart.items.length > 0 && (
                    <div className="mt-3 flex flex-wrap gap-2 border-t border-stone-100 pt-2.5">
                      <button
                        type="button"
                        onClick={() => handleSend("Yes, please preview and place this order")}
                        className="rounded-xl bg-emerald-600 px-3.5 py-1.5 text-xs font-bold text-white shadow-xs hover:bg-emerald-500 transition-colors cursor-pointer"
                      >
                        Place Order
                      </button>
                      <button
                        type="button"
                        onClick={() => handleSend("Make it two")}
                        className="rounded-xl border border-stone-200 bg-stone-50 px-3 py-1.5 text-xs font-semibold text-stone-700 hover:bg-stone-100 transition-colors cursor-pointer"
                      >
                        Make it 2
                      </button>
                      <button
                        type="button"
                        onClick={() => handleSend("Where is my order?")}
                        className="rounded-xl border border-stone-200 bg-stone-50 px-3 py-1.5 text-xs font-semibold text-stone-700 hover:bg-stone-100 transition-colors cursor-pointer"
                      >
                        Track Order
                      </button>
                    </div>
                  )}
                </div>
              </div>
            );
          })}

          {streaming && (
            <div className="flex gap-3 justify-start">
              <div className="mt-1 flex h-8 w-8 shrink-0 items-center justify-center rounded-xl bg-[#FF5200] text-white">
                <Sparkles className="h-4 w-4 animate-pulse" />
              </div>
              <div className="max-w-2xl rounded-2xl border border-stone-200/90 bg-white px-4 py-3 text-sm text-stone-800 shadow-xs">
                <ToolTraceList traces={liveTraces} defaultOpen={true} />
                {liveText ? <MarkdownMessage content={liveText} /> : <span className="text-stone-400">Thinking...</span>}
              </div>
            </div>
          )}

          {error && (
            <div className="mx-auto max-w-2xl rounded-xl border border-rose-200 bg-rose-50 p-3 text-xs text-rose-700">
              {error}
            </div>
          )}
          <div ref={bottomRef} />
        </div>

        <form
          onSubmit={(e) => {
            e.preventDefault();
            handleSend();
          }}
          className="border-t border-stone-200/80 bg-white/80 p-3.5 backdrop-blur-md"
        >
          <div className="mx-auto flex max-w-3xl items-center gap-2 rounded-2xl border border-stone-200 bg-white px-3.5 py-2 shadow-sm focus-within:border-[#FF5200] focus-within:ring-2 focus-within:ring-orange-500/10">
            <input
              value={input}
              onChange={(e) => setInput(e.target.value)}
              placeholder="Ask Genie in English or Hinglish..."
              className="flex-1 bg-transparent text-sm text-stone-900 placeholder-stone-400 focus:outline-none"
            />
            <button
              type="button"
              onClick={handleVoiceInput}
              title="Voice input"
              className="rounded-xl p-2 text-stone-400 hover:bg-orange-50 hover:text-[#FF5200] cursor-pointer"
            >
              <Mic className="h-4 w-4" />
            </button>
            <button
              type="submit"
              disabled={streaming || !input.trim()}
              className="rounded-xl bg-[#FF5200] p-2 text-white shadow-xs hover:bg-[#e54900] disabled:opacity-40 cursor-pointer"
            >
              <Send className="h-4 w-4" />
            </button>
          </div>
        </form>
      </main>

      {/* Live Cart Panel */}
      <aside
        className={`fixed inset-y-0 right-0 z-40 w-84 bg-[#F8F7F4] p-3.5 xl:static xl:block ${
          cartOpenMobile ? "block" : "hidden"
        }`}
      >
        <CartPanel onPreviewReady={(p) => setPreview(p)} />
      </aside>

      <OrderConfirmModal
        preview={preview}
        conversationId={activeConvId}
        onClose={() => setPreview(null)}
        onOrderPlaced={() => {
          setPreview(null);
          navigate("/orders");
        }}
      />
    </div>
  );
};
