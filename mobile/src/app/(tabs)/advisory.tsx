/**
 * app/(tabs)/advisory.tsx (Mobile)
 * Full advisory screen: chat mode + tips mode with tab switcher.
 */

import React, { useState, useRef, useEffect } from "react";
import {
  View, Text, StyleSheet, FlatList, TextInput,
  TouchableOpacity, KeyboardAvoidingView, Platform,
  ActivityIndicator, RefreshControl, Alert,
} from "react-native";
import { useMutation, useQuery } from "@tanstack/react-query";
import { useSafeAreaInsets } from "react-native-safe-area-context";
import Toast from "react-native-toast-message";
import { advisoryService } from "@/services/advisory.service";
import { useAuthStore } from "@/store/auth.store";

const BRAND_GREEN = "#16a34a";

// ─── Types ────────────────────────────────────────────────────────────────────

interface LocalMessage {
  id:         string;
  role:       "user" | "assistant";
  content:    string;
  source?:    string;
  confidence?: number;
}

// ─── Message bubble ───────────────────────────────────────────────────────────

function MessageBubble({ msg }: { msg: LocalMessage }) {
  const isUser = msg.role === "user";

  return (
    <View style={[styles.bubbleRow, isUser && styles.bubbleRowUser]}>
      {!isUser && (
        <View style={styles.avatar}>
          <Text style={styles.avatarText}>🌿</Text>
        </View>
      )}
      <View style={[styles.bubble, isUser ? styles.bubbleUser : styles.bubbleBot]}>
        <Text style={[styles.bubbleText, isUser && styles.bubbleTextUser]}>
          {msg.content}
        </Text>
        {!isUser && msg.source && (
          <View style={styles.sourceBadge}>
            <Text style={styles.sourceText}>
              {msg.source === "rule" ? "📚 Knowledge Base" :
               msg.source === "ai"   ? "🤖 AI Advisor" :
               msg.source === "search" ? "🔍 Article Match" :
               "ℹ️ General Advice"}
            </Text>
          </View>
        )}
      </View>
    </View>
  );
}

// ─── Tip card ─────────────────────────────────────────────────────────────────

function TipCard({ tip }: { tip: any }) {
  return (
    <View style={styles.tipCard}>
      <Text style={styles.tipEmoji}>{tip.emoji}</Text>
      <View style={styles.tipContent}>
        <Text style={styles.tipTitle}>{tip.title}</Text>
        <Text style={styles.tipBody}>{tip.content}</Text>
      </View>
    </View>
  );
}

// ─── Main Screen ──────────────────────────────────────────────────────────────

const SUGGESTIONS = [
  "How do I control fall armyworm?",
  "Best time to plant maize in Zimbabwe?",
  "How to store harvested grain?",
  "Signs of soil nutrient deficiency?",
];

export default function AdvisoryScreen() {
  const insets  = useSafeAreaInsets();
  const user    = useAuthStore((s) => s.user);
  const [tab, setTab]           = useState<"chat" | "tips">("chat");
  const [input, setInput]       = useState("");
  const [messages, setMessages] = useState<LocalMessage[]>([]);
  const [sessionId, setSessionId] = useState<string | null>(null);
  const [isTyping, setIsTyping]   = useState(false);
  const flatListRef = useRef<FlatList>(null);

  useEffect(() => {
    if (messages.length > 0) {
      setTimeout(() => flatListRef.current?.scrollToEnd({ animated: true }), 100);
    }
  }, [messages, isTyping]);

  // Tips
  const { data: tipsData, isLoading: tipsLoading, refetch: refetchTips, isRefetching: tipsRefetching } = useQuery({
    queryKey: ["advisory", "tips"],
    queryFn:  () => advisoryService.getTips(20),
    enabled:  tab === "tips",
    staleTime: 1000 * 60 * 10,
  });
  const tips = (tipsData as any)?.data ?? [];

  const askMutation = useMutation({
    mutationFn: ({ q, sid }: { q: string; sid?: string }) =>
      advisoryService.ask(q, sid ?? undefined),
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
    },
    onError: (err: any) => {
      setIsTyping(false);
      Toast.show({ type: "error", text1: err.message || "Failed to get response." });
    },
  });

  function handleSend() {
    const q = input.trim();
    if (!q || askMutation.isPending) return;

    setMessages((prev) => [...prev, {
      id: `local-${Date.now()}`,
      role: "user",
      content: q,
    }]);
    setInput("");
    setIsTyping(true);
    askMutation.mutate({ q, sid: sessionId ?? undefined });
  }

  function newChat() {
    Alert.alert("Start New Chat", "Clear this conversation?", [
      { text: "Cancel", style: "cancel" },
      { text: "Clear", style: "destructive", onPress: () => {
        setMessages([]);
        setSessionId(null);
        setInput("");
      }},
    ]);
  }

  const isEmpty = messages.length === 0;

  return (
    <KeyboardAvoidingView
      style={{ flex: 1 }}
      behavior={Platform.OS === "ios" ? "padding" : "height"}
      keyboardVerticalOffset={insets.bottom}
    >
      <View style={[styles.container, { paddingTop: insets.top }]}>
        {/* Header */}
        <View style={styles.header}>
          <View>
            <Text style={styles.headerTitle}>Agricultural Advisor</Text>
            <Text style={styles.headerSub}>Ask about crops, pests & markets</Text>
          </View>
          {tab === "chat" && !isEmpty && (
            <TouchableOpacity onPress={newChat}>
              <Text style={styles.newChatBtn}>+ New</Text>
            </TouchableOpacity>
          )}
        </View>

        {/* Tab switcher */}
        <View style={styles.tabs}>
          {(["chat", "tips"] as const).map((t) => (
            <TouchableOpacity
              key={t}
              style={[styles.tab, tab === t && styles.tabActive]}
              onPress={() => setTab(t)}
            >
              <Text style={[styles.tabText, tab === t && styles.tabTextActive]}>
                {t === "chat" ? "💬 Chat" : "💡 Tips"}
              </Text>
            </TouchableOpacity>
          ))}
        </View>

        {/* ── Chat tab ── */}
        {tab === "chat" && (
          <>
            <FlatList
              ref={flatListRef}
              data={messages}
              keyExtractor={(item) => item.id}
              contentContainerStyle={[styles.messages, isEmpty && { flex: 1 }]}
              showsVerticalScrollIndicator={false}
              renderItem={({ item }) => <MessageBubble msg={item} />}
              ListEmptyComponent={
                <View style={styles.emptyChat}>
                  <Text style={styles.emptyChatEmoji}>🌱</Text>
                  <Text style={styles.emptyChatTitle}>How can I help you today?</Text>
                  <Text style={styles.emptyChatSub}>
                    Ask about farming, pests, prices, or irrigation.
                  </Text>
                  <View style={styles.suggestions}>
                    {SUGGESTIONS.map((s) => (
                      <TouchableOpacity
                        key={s}
                        style={styles.suggestionBtn}
                        onPress={() => setInput(s)}
                      >
                        <Text style={styles.suggestionText}>{s}</Text>
                      </TouchableOpacity>
                    ))}
                  </View>
                </View>
              }
              ListFooterComponent={
                isTyping ? (
                  <View style={styles.typingRow}>
                    <View style={styles.avatar}>
                      <Text style={styles.avatarText}>🌿</Text>
                    </View>
                    <View style={[styles.bubble, styles.bubbleBot]}>
                      <View style={styles.typingDots}>
                        {[0, 1, 2].map((i) => (
                          <View key={i} style={[styles.dot, { opacity: 0.3 + i * 0.35 }]} />
                        ))}
                      </View>
                    </View>
                  </View>
                ) : null
              }
            />

            {/* Input bar */}
            <View style={[styles.inputBar, { paddingBottom: insets.bottom + 8 }]}>
              <TextInput
                value={input}
                onChangeText={setInput}
                placeholder="Ask your question…"
                placeholderTextColor="#a3a3a3"
                style={styles.input}
                multiline
                maxLength={2000}
                returnKeyType="send"
                onSubmitEditing={handleSend}
              />
              <TouchableOpacity
                style={[styles.sendBtn, (!input.trim() || askMutation.isPending) && styles.sendBtnDisabled]}
                onPress={handleSend}
                disabled={!input.trim() || askMutation.isPending}
              >
                {askMutation.isPending
                  ? <ActivityIndicator color="#fff" size="small" />
                  : <Text style={styles.sendBtnText}>↑</Text>}
              </TouchableOpacity>
            </View>
          </>
        )}

        {/* ── Tips tab ── */}
        {tab === "tips" && (
          <FlatList
            data={tips}
            keyExtractor={(item: any) => item.id}
            contentContainerStyle={styles.tipsList}
            showsVerticalScrollIndicator={false}
            refreshControl={
              <RefreshControl refreshing={tipsRefetching} onRefresh={refetchTips} tintColor={BRAND_GREEN} />
            }
            renderItem={({ item }) => <TipCard tip={item} />}
            ListEmptyComponent={
              tipsLoading
                ? <ActivityIndicator color={BRAND_GREEN} style={{ marginTop: 40 }} />
                : <View style={styles.emptyChat}><Text style={styles.emptyChatSub}>No tips available.</Text></View>
            }
          />
        )}
      </View>
    </KeyboardAvoidingView>
  );
}

// ─── Styles ───────────────────────────────────────────────────────────────────

const styles = StyleSheet.create({
  container:     { flex: 1, backgroundColor: "#fafafa" },
  header:        { flexDirection: "row", justifyContent: "space-between", alignItems: "center", paddingHorizontal: 16, paddingBottom: 8, paddingTop: 4 },
  headerTitle:   { fontSize: 20, fontWeight: "700", color: "#171717" },
  headerSub:     { fontSize: 12, color: "#737373", marginTop: 2 },
  newChatBtn:    { fontSize: 14, fontWeight: "600", color: BRAND_GREEN },
  tabs:          { flexDirection: "row", paddingHorizontal: 16, gap: 8, marginBottom: 8 },
  tab:           { paddingHorizontal: 18, paddingVertical: 8, borderRadius: 20, backgroundColor: "#f5f5f5" },
  tabActive:     { backgroundColor: BRAND_GREEN },
  tabText:       { fontSize: 13, fontWeight: "600", color: "#737373" },
  tabTextActive: { color: "#fff" },

  // Chat
  messages:      { padding: 16, paddingBottom: 8 },
  bubbleRow:     { flexDirection: "row", alignItems: "flex-start", marginBottom: 12 },
  bubbleRowUser: { flexDirection: "row-reverse" },
  avatar:        { width: 32, height: 32, borderRadius: 10, backgroundColor: BRAND_GREEN, alignItems: "center", justifyContent: "center", marginRight: 8, flexShrink: 0 },
  avatarText:    { fontSize: 16 },
  bubble:        { maxWidth: "80%", borderRadius: 16, paddingHorizontal: 14, paddingVertical: 10 },
  bubbleUser:    { backgroundColor: BRAND_GREEN, borderBottomRightRadius: 4 },
  bubbleBot:     { backgroundColor: "#fff", borderWidth: 1, borderColor: "#f5f5f5", borderBottomLeftRadius: 4 },
  bubbleText:    { fontSize: 14, color: "#171717", lineHeight: 21 },
  bubbleTextUser: { color: "#fff" },
  sourceBadge:   { marginTop: 6, flexDirection: "row" },
  sourceText:    { fontSize: 10, color: "#a3a3a3", fontWeight: "500" },
  typingRow:     { flexDirection: "row", alignItems: "flex-end", marginBottom: 12, paddingHorizontal: 16 },
  typingDots:    { flexDirection: "row", gap: 5, paddingVertical: 6 },
  dot:           { width: 8, height: 8, borderRadius: 4, backgroundColor: "#a3a3a3" },

  emptyChat:     { flex: 1, alignItems: "center", justifyContent: "center", paddingHorizontal: 32, paddingTop: 40 },
  emptyChatEmoji: { fontSize: 48, marginBottom: 12 },
  emptyChatTitle: { fontSize: 18, fontWeight: "700", color: "#171717", textAlign: "center", marginBottom: 8 },
  emptyChatSub:   { fontSize: 13, color: "#737373", textAlign: "center", marginBottom: 20 },
  suggestions:    { width: "100%", gap: 8 },
  suggestionBtn:  { backgroundColor: "#fff", borderRadius: 12, padding: 12, borderWidth: 1.5, borderColor: "#e5e5e5" },
  suggestionText: { fontSize: 13, color: "#525252" },

  inputBar:      { flexDirection: "row", alignItems: "flex-end", paddingHorizontal: 12, paddingTop: 8, backgroundColor: "#fff", borderTopWidth: 1, borderTopColor: "#f5f5f5", gap: 8 },
  input:         { flex: 1, minHeight: 42, maxHeight: 100, paddingHorizontal: 14, paddingVertical: 10, backgroundColor: "#f5f5f5", borderRadius: 14, fontSize: 14, color: "#171717" },
  sendBtn:       { width: 42, height: 42, borderRadius: 14, backgroundColor: BRAND_GREEN, alignItems: "center", justifyContent: "center" },
  sendBtnText:   { color: "#fff", fontSize: 20, fontWeight: "700" },
  sendBtnDisabled: { opacity: 0.5 },

  // Tips
  tipsList:      { padding: 16, gap: 12, paddingBottom: 100 },
  tipCard:       { flexDirection: "row", backgroundColor: "#fff", borderRadius: 16, padding: 14, gap: 12, shadowColor: "#000", shadowOffset: { width: 0, height: 1 }, shadowOpacity: 0.05, elevation: 2 },
  tipEmoji:      { fontSize: 26, flexShrink: 0 },
  tipContent:    { flex: 1 },
  tipTitle:      { fontSize: 14, fontWeight: "700", color: "#171717", marginBottom: 4 },
  tipBody:       { fontSize: 13, color: "#737373", lineHeight: 19 },
});
