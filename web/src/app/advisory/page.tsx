"use client";

import { useState, useRef, useEffect, useCallback } from "react";
import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { motion, AnimatePresence } from "framer-motion";
import {
  Send, Loader2, MessageCircle, Lightbulb, RefreshCw,
  Plus, Trash2, ChevronRight, Leaf, BookOpen,
} from "lucide-react";
import toast from "react-hot-toast";
import { advisoryApi } from "@/lib/api/advisory.api";

// ─── Source badge ─────────────────────────────────────────────────────────────

const SOURCE_BADGE: Record<string, { label: string; color: string }> = {
  rule:     { label: "Knowledge Base",  color: "bg-brand-100 text-brand-700"   },
  ai:       { label: "AI Advisor",      color: "bg-purple-100 text-purple-700" },
  search:   { label: "Article Match",   color: "bg-blue-100 text-blue-700"     },
  fallback: { label: "General Advice",  color: "bg-neutral-100 text-neutral-600" },
};

// ─── Message bubble ───────────────────────────────────────────────────────────

function MessageBubble({ msg }: { msg: {
  role: string; content: string;
  source?: string; confidence?: number; created_at?: string;
}}) {
  const isUser = msg.role === "user";
  const badge  = msg.source ? SOURCE_BADGE[msg.source] : null;

  return (
    <motion.div
      initial={{ opacity: 0, y: 8 }}
      animate={{ opacity: 1, y: 0 }}
      className={`flex ${isUser ? "justify-end" : "justify-start"} mb-4`}
    >
      {!isUser && (
        <div className="h-8 w-8 rounded-xl bg-brand-600 flex items-center justify-center mr-3 shrink-0 mt-0.5">
          <Leaf className="h-4 w-4 text-white" />
        </div>
      )}

      <div className={`max-w-[80%] ${isUser ? "order-first mr-0" : ""}`}>
        <div className={`rounded-2xl px-4 py-3 ${
          isUser
            ? "bg-brand-600 text-white rounded-tr-sm"
            : "bg-white border border-neutral-100 shadow-card text-neutral-800 rounded-tl-sm"
        }`}>
          <p className="text-sm leading-relaxed whitespace-pre-wrap">{msg.content}</p>
        </div>

        {!isUser && badge && (
          <div className="flex items-center gap-2 mt-1.5 px-1">
            <span className={`badge text-2xs ${badge.color}`}>{badge.label}</span>
            {msg.confidence && msg.confidence > 0 && (
              <span className="text-2xs text-neutral-400">
                {Math.round(msg.confidence * 100)}% confidence
              </span>
            )}
          </div>
        )}
      </div>
    </motion.div>
  );
}

// ─── Suggested questions ──────────────────────────────────────────────────────

const SUGGESTIONS = [
  "How do I control fall armyworm in my maize?",
  "What's the best time to plant tomatoes in Zimbabwe?",
  "How should I store harvested grain?",
  "What are signs of soil nutrient deficiency?",
  "How can I get better prices for my produce?",
  "What irrigation method is best for vegetables?",
];

// ─── Tips sidebar ──────────────────────────────────────────────────────────────

function TipsSidebar() {
  const { data } = useQuery({
    queryKey: ["advisory", "tips"],
    queryFn:  () => advisoryApi.getTips(6),
    staleTime: 1000 * 60 * 10,
  });
  const tips = (data as any)?.data ?? [];

  return (
    <div className="hidden lg:block w-72 shrink-0">
      <div className="card p-5 sticky top-24">
        <div className="flex items-center gap-2 mb-4">
          <Lightbulb className="h-4 w-4 text-amber-500" />
          <h3 className="font-display font-semibold text-neutral-800 text-sm">Quick Tips</h3>
        </div>
        <div className="space-y-3">
          {tips.map((tip: any) => (
            <div key={tip.id} className="flex items-start gap-2.5">
              <span className="text-lg shrink-0">{tip.emoji}</span>
              <div>
                <p className="text-xs font-semibold text-neutral-700">{tip.title}</p>
                <p className="text-xs text-neutral-500 mt-0.5 line-clamp-2">{tip.content}</p>
              </div>
            </div>
          ))}
        </div>

        <div className="mt-5 pt-4 border-t border-neutral-100">
          <a
            href="/advisory/articles"
            className="flex items-center justify-between text-xs text-brand-600 font-medium hover:text-brand-700"
          >
            <span className="flex items-center gap-1.5">
              <BookOpen className="h-3.5 w-3.5" /> Browse articles
            </span>
            <ChevronRight className="h-3.5 w-3.5" />
          </a>
        </div>
      </div>
    </div>
  );
}

// ─── Main Advisory Page ───────────────────────────────────────────────────────

interface LocalMessage {
  id:         string;
  role:       "user" | "assistant";
  content:    string;
  source?:    string;
  confidence?: number;
}

export default function AdvisoryPage() {
  const queryClient = useQueryClient();
  const [input,     setInput]     = useState("");
  const [messages,  setMessages]  = useState<LocalMessage[]>([]);
  const [sessionId, setSessionId] = useState<string | null>(null);
  const [isTyping,  setIsTyping]  = useState(false);
  const messagesEndRef = useRef<HTMLDivElement>(null);
  const inputRef       = useRef<HTMLTextAreaElement>(null);

  const scrollToBottom = useCallback(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
  }, []);

  useEffect(scrollToBottom, [messages, isTyping]);

  const askMutation = useMutation({
    mutationFn: ({ q, sid }: { q: string; sid?: string }) =>
      advisoryApi.ask(q, sid),
    onSuccess: (res) => {
      const data = (res as any).data;
      if (data.session_id && !sessionId) setSessionId(data.session_id);
      setIsTyping(false);
      setMessages((prev) => [
        ...prev,
        {
          id:         data.message.id,
          role:       "assistant",
          content:    data.message.content,
          source:     data.message.source,
          confidence: data.message.confidence,
        },
      ]);
      queryClient.invalidateQueries({ queryKey: ["advisory", "sessions"] });
    },
    onError: (err: any) => {
      setIsTyping(false);
      toast.error(err.message || "Failed to get response.");
    },
  });

  function handleSend() {
    const q = input.trim();
    if (!q || askMutation.isPending) return;

    const userMsg: LocalMessage = {
      id:      `local-${Date.now()}`,
      role:    "user",
      content: q,
    };
    setMessages((prev) => [...prev, userMsg]);
    setInput("");
    setIsTyping(true);

    askMutation.mutate({ q, sid: sessionId ?? undefined });
  }

  function handleKeyDown(e: React.KeyboardEvent) {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      handleSend();
    }
  }

  function handleSuggestion(s: string) {
    setInput(s);
    inputRef.current?.focus();
  }

  function startNewChat() {
    setMessages([]);
    setSessionId(null);
    setInput("");
    inputRef.current?.focus();
  }

  const isEmpty = messages.length === 0;

  return (
    <div className="container-app py-6 flex gap-6 h-[calc(100vh-80px)]">
      {/* Tips sidebar */}
      <TipsSidebar />

      {/* Chat area */}
      <div className="flex-1 flex flex-col min-w-0">
        {/* Header */}
        <div className="flex items-center justify-between mb-4 shrink-0">
          <div>
            <h1 className="text-display-md text-neutral-900">Agricultural Advisor</h1>
            <p className="text-sm text-neutral-500 mt-0.5">
              Ask anything about farming, crops, pests, or market prices
            </p>
          </div>
          {!isEmpty && (
            <button onClick={startNewChat} className="btn-md btn-secondary gap-2">
              <Plus className="h-4 w-4" /> New Chat
            </button>
          )}
        </div>

        {/* Messages */}
        <div className="flex-1 overflow-y-auto scrollbar-thin px-1">
          {isEmpty ? (
            <div className="h-full flex flex-col items-center justify-center text-center py-12">
              <div className="h-16 w-16 rounded-2xl bg-brand-50 flex items-center justify-center mb-4">
                <Leaf className="h-8 w-8 text-brand-600" />
              </div>
              <h3 className="text-display-sm text-neutral-800 mb-2">How can I help you today?</h3>
              <p className="text-sm text-neutral-500 mb-8 max-w-sm">
                Ask about crop management, pest control, irrigation, market prices, or anything agricultural.
              </p>
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-2 w-full max-w-lg">
                {SUGGESTIONS.map((s) => (
                  <button
                    key={s}
                    onClick={() => handleSuggestion(s)}
                    className="text-left text-sm text-neutral-700 bg-white hover:bg-brand-50 hover:text-brand-700
                               border border-neutral-200 hover:border-brand-200 rounded-xl px-4 py-3
                               transition-all duration-150"
                  >
                    {s}
                  </button>
                ))}
              </div>
            </div>
          ) : (
            <div className="py-4">
              {messages.map((msg) => (
                <MessageBubble key={msg.id} msg={msg} />
              ))}
              <AnimatePresence>
                {isTyping && (
                  <motion.div
                    initial={{ opacity: 0, y: 8 }}
                    animate={{ opacity: 1, y: 0 }}
                    exit={{ opacity: 0 }}
                    className="flex items-start mb-4"
                  >
                    <div className="h-8 w-8 rounded-xl bg-brand-600 flex items-center justify-center mr-3 shrink-0">
                      <Leaf className="h-4 w-4 text-white" />
                    </div>
                    <div className="bg-white border border-neutral-100 shadow-card rounded-2xl rounded-tl-sm px-4 py-3">
                      <div className="flex gap-1.5">
                        {[0, 1, 2].map((i) => (
                          <div
                            key={i}
                            className="h-2 w-2 rounded-full bg-neutral-300 animate-bounce"
                            style={{ animationDelay: `${i * 0.15}s` }}
                          />
                        ))}
                      </div>
                    </div>
                  </motion.div>
                )}
              </AnimatePresence>
              <div ref={messagesEndRef} />
            </div>
          )}
        </div>

        {/* Input */}
        <div className="shrink-0 pt-4">
          <div className="flex items-end gap-3 bg-white rounded-2xl border border-neutral-200 p-3 shadow-card focus-within:border-brand-400 focus-within:ring-2 focus-within:ring-brand-100 transition-all">
            <textarea
              ref={inputRef}
              value={input}
              onChange={(e) => setInput(e.target.value)}
              onKeyDown={handleKeyDown}
              placeholder="Ask about crops, pests, irrigation, market prices…"
              rows={1}
              className="flex-1 resize-none outline-none text-sm text-neutral-900 placeholder:text-neutral-400 leading-relaxed max-h-32 scrollbar-hide bg-transparent"
              style={{ minHeight: "24px" }}
            />
            <button
              onClick={handleSend}
              disabled={!input.trim() || askMutation.isPending}
              className="h-9 w-9 rounded-xl bg-brand-600 hover:bg-brand-700 disabled:bg-neutral-200
                         flex items-center justify-center text-white shrink-0 transition-colors"
            >
              {askMutation.isPending
                ? <Loader2 className="h-4 w-4 animate-spin" />
                : <Send className="h-4 w-4" />}
            </button>
          </div>
          <p className="text-xs text-neutral-400 mt-2 text-center">
            Press Enter to send • Shift+Enter for new line • Advice is for guidance only
          </p>
        </div>
      </div>
    </div>
  );
}
