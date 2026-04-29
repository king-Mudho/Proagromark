/**
 * app/payment/index.tsx (Mobile)
 * Payment flow: method selection → initiation → polling → result.
 */

import React, { useState, useEffect, useRef } from "react";
import {
  View, Text, TouchableOpacity, StyleSheet,
  TextInput, ScrollView, ActivityIndicator,
  Linking, Platform, KeyboardAvoidingView,
} from "react-native";
import { router, useLocalSearchParams } from "expo-router";
import { useMutation, useQuery } from "@tanstack/react-query";
import { useSafeAreaInsets } from "react-native-safe-area-context";
import Toast from "react-native-toast-message";
import { paymentService } from "@/services/payment.service";

const BRAND_GREEN = "#16a34a";
const BRAND_DARK  = "#15803d";

type PageState = "select" | "processing" | "success" | "failed";
type Method    = "PAYNOW" | "ECOCASH" | "ONEMONEY" | "CASH";

const METHODS: Array<{
  id: Method; label: string; desc: string;
  emoji: string; requiresMobile: boolean;
}> = [
  { id: "PAYNOW",   label: "Card / Bank",    desc: "Pay via Paynow secure checkout",       emoji: "💳", requiresMobile: false },
  { id: "ECOCASH",  label: "EcoCash",        desc: "USSD push to your Econet number",       emoji: "📱", requiresMobile: true  },
  { id: "ONEMONEY", label: "OneMoney",       desc: "USSD push to your NetOne number",       emoji: "📲", requiresMobile: true  },
  { id: "CASH",     label: "Cash on Delivery", desc: "Pay in cash when order arrives",      emoji: "💵", requiresMobile: false },
];

export default function PaymentScreen() {
  const insets   = useSafeAreaInsets();
  const params   = useLocalSearchParams<{ order_id: string; amount: string; reference: string }>();
  const orderId  = params.order_id ?? "";
  const amount   = params.amount   ?? "0";
  const reference = params.reference ?? "";

  const [selected,  setSelected]  = useState<Method>("ECOCASH");
  const [mobileNum, setMobileNum] = useState("+263");
  const [pageState, setPageState] = useState<PageState>("select");
  const [paymentId, setPaymentId] = useState("");
  const [redirectUrl, setRedirectUrl] = useState("");
  const pollCount = useRef(0);
  const maxPolls  = 40;

  const selectedMethod = METHODS.find((m) => m.id === selected)!;

  // ── Initiate ────────────────────────────────────────────────────────────────

  const initiateMutation = useMutation({
    mutationFn: () => paymentService.initiate({
      order_id:      orderId,
      method:        selected,
      mobile_number: selectedMethod.requiresMobile ? mobileNum : undefined,
    }),
    onSuccess: (res) => {
      const payment = (res as any).data;
      setPaymentId(payment.id);
      setRedirectUrl(payment.paynow_redirect_url || "");
      setPageState("processing");
      if (payment.paynow_redirect_url) {
        Linking.openURL(payment.paynow_redirect_url).catch(() => {
          Toast.show({ type: "info", text1: "Open the Paynow URL in your browser." });
        });
      }
    },
    onError: (err: any) => {
      Toast.show({ type: "error", text1: err.message || "Payment failed to start." });
    },
  });

  // ── Poll ────────────────────────────────────────────────────────────────────

  const { data: statusData } = useQuery({
    queryKey: ["payment-status", orderId],
    queryFn:  () => paymentService.getStatus(orderId),
    enabled:  pageState === "processing",
    refetchInterval: 3000,
  });

  const payStatus = (statusData as any)?.data;

  useEffect(() => {
    if (!payStatus) return;
    pollCount.current++;
    if (payStatus.is_confirmed) {
      setPageState("success");
    } else if (payStatus.status === "FAILED" || payStatus.status === "CANCELLED" || pollCount.current >= maxPolls) {
      setPageState("failed");
    }
  }, [payStatus]);

  // ── Retry ───────────────────────────────────────────────────────────────────

  const retryMutation = useMutation({
    mutationFn: () => paymentService.retry(paymentId),
    onSuccess: (res) => {
      pollCount.current = 0;
      const payment = (res as any).data;
      setRedirectUrl(payment.paynow_redirect_url || "");
      setPageState("processing");
      if (payment.paynow_redirect_url) Linking.openURL(payment.paynow_redirect_url);
    },
    onError: (err: any) => Toast.show({ type: "error", text1: err.message }),
  });

  const canPay = !selectedMethod.requiresMobile || mobileNum.length === 13;

  return (
    <KeyboardAvoidingView
      style={{ flex: 1, backgroundColor: "#fafafa" }}
      behavior={Platform.OS === "ios" ? "padding" : "height"}
    >
      <ScrollView
        contentContainerStyle={[styles.container, { paddingTop: insets.top + 16, paddingBottom: insets.bottom + 24 }]}
        keyboardShouldPersistTaps="handled"
        showsVerticalScrollIndicator={false}
      >
        {/* Header */}
        <TouchableOpacity onPress={() => router.back()} style={styles.back}>
          <Text style={styles.backText}>← Back</Text>
        </TouchableOpacity>

        {/* Order summary */}
        <View style={styles.summary}>
          <Text style={styles.summaryRef}>Order {reference}</Text>
          <Text style={styles.summaryAmount}>${Number(amount).toFixed(2)}</Text>
        </View>

        {/* ── Select state ── */}
        {pageState === "select" && (
          <View>
            <Text style={styles.title}>Choose Payment Method</Text>

            {METHODS.map((method) => (
              <TouchableOpacity
                key={method.id}
                style={[styles.methodCard, selected === method.id && styles.methodCardActive]}
                onPress={() => setSelected(method.id)}
                activeOpacity={0.75}
              >
                <Text style={styles.methodEmoji}>{method.emoji}</Text>
                <View style={styles.methodInfo}>
                  <Text style={[styles.methodLabel, selected === method.id && styles.methodLabelActive]}>
                    {method.label}
                  </Text>
                  <Text style={styles.methodDesc}>{method.desc}</Text>
                </View>
                <View style={[styles.radio, selected === method.id && styles.radioActive]}>
                  {selected === method.id && <View style={styles.radioDot} />}
                </View>
              </TouchableOpacity>
            ))}

            {selectedMethod.requiresMobile && (
              <View style={styles.mobileInput}>
                <Text style={styles.inputLabel}>
                  {selected === "ECOCASH" ? "Econet" : "NetOne"} Number
                </Text>
                <TextInput
                  value={mobileNum}
                  onChangeText={(v) => { if (v.startsWith("+263")) setMobileNum(v); }}
                  keyboardType="phone-pad"
                  maxLength={13}
                  placeholder="+263771234567"
                  placeholderTextColor="#a3a3a3"
                  style={styles.input}
                />
                <Text style={styles.inputHint}>You'll receive a USSD prompt on this number</Text>
              </View>
            )}

            <View style={styles.securityNote}>
              <Text style={styles.securityText}>🔒 Payments processed securely via Paynow Zimbabwe</Text>
            </View>

            <TouchableOpacity
              style={[styles.payBtn, (!canPay || initiateMutation.isPending) && styles.btnDisabled]}
              onPress={() => initiateMutation.mutate()}
              disabled={!canPay || initiateMutation.isPending}
            >
              {initiateMutation.isPending
                ? <ActivityIndicator color="#fff" />
                : <Text style={styles.payBtnText}>Pay ${Number(amount).toFixed(2)}</Text>}
            </TouchableOpacity>
          </View>
        )}

        {/* ── Processing state ── */}
        {pageState === "processing" && (
          <View style={styles.stateCard}>
            {redirectUrl ? (
              <>
                <Text style={styles.stateEmoji}>💳</Text>
                <Text style={styles.stateTitle}>Complete in Browser</Text>
                <Text style={styles.stateBody}>
                  Paynow has opened in your browser. Complete your payment there and return here.
                </Text>
                <TouchableOpacity
                  style={styles.payBtn}
                  onPress={() => Linking.openURL(redirectUrl)}
                >
                  <Text style={styles.payBtnText}>Open Paynow</Text>
                </TouchableOpacity>
              </>
            ) : (
              <>
                <ActivityIndicator color={BRAND_GREEN} size="large" style={{ marginBottom: 16 }} />
                <Text style={styles.stateTitle}>
                  {selectedMethod.requiresMobile ? "Check Your Phone" : "Processing…"}
                </Text>
                <Text style={styles.stateBody}>
                  {selectedMethod.requiresMobile
                    ? "A USSD prompt was sent to your phone. Approve it to continue."
                    : "Waiting for payment confirmation…"}
                </Text>
              </>
            )}
            <Text style={styles.pollingNote}>This page updates automatically</Text>
          </View>
        )}

        {/* ── Success state ── */}
        {pageState === "success" && (
          <View style={styles.stateCard}>
            <Text style={[styles.stateEmoji, { fontSize: 56 }]}>✅</Text>
            <Text style={styles.stateTitle}>Payment Confirmed!</Text>
            <Text style={styles.stateBody}>
              Your order is confirmed. The farmer has been notified and will start preparing it.
            </Text>
            <TouchableOpacity
              style={styles.payBtn}
              onPress={() => router.replace("/(tabs)/orders" as any)}
            >
              <Text style={styles.payBtnText}>Track My Order</Text>
            </TouchableOpacity>
          </View>
        )}

        {/* ── Failed state ── */}
        {pageState === "failed" && (
          <View style={styles.stateCard}>
            <Text style={[styles.stateEmoji, { fontSize: 56 }]}>❌</Text>
            <Text style={styles.stateTitle}>Payment Failed</Text>
            <Text style={styles.stateBody}>
              Your payment could not be processed. Please try again or choose a different method.
            </Text>
            <TouchableOpacity
              style={styles.payBtn}
              onPress={() => retryMutation.mutate()}
              disabled={retryMutation.isPending}
            >
              {retryMutation.isPending
                ? <ActivityIndicator color="#fff" />
                : <Text style={styles.payBtnText}>🔄 Retry Payment</Text>}
            </TouchableOpacity>
            <TouchableOpacity
              style={[styles.payBtn, { backgroundColor: "#f5f5f5", marginTop: 12 }]}
              onPress={() => { pollCount.current = 0; setPageState("select"); }}
            >
              <Text style={[styles.payBtnText, { color: "#525252" }]}>Choose Different Method</Text>
            </TouchableOpacity>
          </View>
        )}
      </ScrollView>
    </KeyboardAvoidingView>
  );
}

// ─── Styles ───────────────────────────────────────────────────────────────────

const styles = StyleSheet.create({
  container:         { padding: 20 },
  back:              { marginBottom: 16 },
  backText:          { color: "#737373", fontSize: 14 },
  summary:           { flexDirection: "row", justifyContent: "space-between", alignItems: "center", backgroundColor: "#fff", borderRadius: 16, padding: 16, marginBottom: 24, shadowColor: "#000", shadowOffset: { width: 0, height: 1 }, shadowOpacity: 0.06, elevation: 2 },
  summaryRef:        { fontSize: 13, color: "#737373" },
  summaryAmount:     { fontSize: 24, fontWeight: "700", color: BRAND_GREEN },
  title:             { fontSize: 20, fontWeight: "700", color: "#171717", marginBottom: 16 },
  methodCard:        { flexDirection: "row", alignItems: "center", backgroundColor: "#fff", borderRadius: 14, padding: 14, marginBottom: 10, borderWidth: 2, borderColor: "#e5e5e5", gap: 12 },
  methodCardActive:  { borderColor: BRAND_GREEN, backgroundColor: "#f0fdf4" },
  methodEmoji:       { fontSize: 24, width: 32, textAlign: "center" },
  methodInfo:        { flex: 1 },
  methodLabel:       { fontSize: 14, fontWeight: "600", color: "#171717" },
  methodLabelActive: { color: BRAND_GREEN },
  methodDesc:        { fontSize: 12, color: "#737373", marginTop: 2 },
  radio:             { width: 20, height: 20, borderRadius: 10, borderWidth: 2, borderColor: "#d4d4d4", alignItems: "center", justifyContent: "center" },
  radioActive:       { borderColor: BRAND_GREEN },
  radioDot:          { width: 10, height: 10, borderRadius: 5, backgroundColor: BRAND_GREEN },
  mobileInput:       { marginTop: 8, marginBottom: 8 },
  inputLabel:        { fontSize: 13, fontWeight: "600", color: "#404040", marginBottom: 8 },
  input:             { borderWidth: 1.5, borderColor: "#e5e5e5", borderRadius: 12, paddingHorizontal: 14, paddingVertical: 13, fontSize: 15, color: "#171717", backgroundColor: "#fff" },
  inputHint:         { fontSize: 11, color: "#a3a3a3", marginTop: 4 },
  securityNote:      { padding: 12, backgroundColor: "#f0fdf4", borderRadius: 10, marginVertical: 16 },
  securityText:      { fontSize: 12, color: "#16a34a", textAlign: "center" },
  payBtn:            { backgroundColor: BRAND_GREEN, borderRadius: 14, paddingVertical: 16, alignItems: "center", marginTop: 8 },
  payBtnText:        { color: "#fff", fontWeight: "700", fontSize: 16 },
  btnDisabled:       { opacity: 0.5 },
  stateCard:         { alignItems: "center", backgroundColor: "#fff", borderRadius: 20, padding: 28, marginTop: 8, shadowColor: "#000", shadowOffset: { width: 0, height: 2 }, shadowOpacity: 0.06, elevation: 3 },
  stateEmoji:        { fontSize: 56, marginBottom: 16 },
  stateTitle:        { fontSize: 22, fontWeight: "700", color: "#171717", marginBottom: 10, textAlign: "center" },
  stateBody:         { fontSize: 14, color: "#737373", textAlign: "center", lineHeight: 22, marginBottom: 24, paddingHorizontal: 8 },
  pollingNote:       { fontSize: 11, color: "#a3a3a3", marginTop: 16 },
});
