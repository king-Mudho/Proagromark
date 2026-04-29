/**
 * app/(auth)/verify-phone.tsx (Mobile)
 * OTP verification screen after registration.
 */

import React, { useState, useRef } from "react";
import {
  View, Text, TextInput, TouchableOpacity,
  StyleSheet, Platform, ActivityIndicator, KeyboardAvoidingView,
} from "react-native";
import { router, useLocalSearchParams } from "expo-router";
import { useMutation } from "@tanstack/react-query";
import { useSafeAreaInsets } from "react-native-safe-area-context";
import Toast from "react-native-toast-message";
import { useAuthStore } from "@/store/auth.store";
import { authService } from "@/services/auth.service";

const BRAND_GREEN = "#16a34a";

export default function VerifyPhoneScreen() {
  const insets = useSafeAreaInsets();
  const { phone } = useLocalSearchParams<{ phone: string }>();
  const { setUser } = useAuthStore();
  const [otp, setOtp] = useState(["", "", "", "", "", ""]);
  const inputs = useRef<(TextInput | null)[]>([]);

  const verifyMutation = useMutation({
    mutationFn: () => authService.verifyPhone(phone!, otp.join("")),
    onSuccess: (res) => {
      setUser(res.data);
      Toast.show({ type: "success", text1: "Phone verified!", text2: "Welcome to Proagromark." });
      const routes: Record<string, string> = {
        CUSTOMER: "/(tabs)/",
        FARMER:   "/(tabs)/dashboard",
        DRIVER:   "/(tabs)/deliveries",
      };
      router.replace((routes[res.data.role] || "/(tabs)/") as any);
    },
    onError: (err: any) => {
      Toast.show({ type: "error", text1: err.message || "Invalid OTP." });
      setOtp(["", "", "", "", "", ""]);
      inputs.current[0]?.focus();
    },
  });

  const resendMutation = useMutation({
    mutationFn: () => authService.requestOTP(phone!, "PHONE_VERIFY"),
    onSuccess: () => Toast.show({ type: "success", text1: "New OTP sent." }),
    onError: (err: any) => Toast.show({ type: "error", text1: err.message }),
  });

  function handleChange(i: number, v: string) {
    if (!/^\d?$/.test(v)) return;
    const next = [...otp];
    next[i] = v;
    setOtp(next);
    if (v && i < 5) inputs.current[i + 1]?.focus();
    if (v && i === 5 && next.every(Boolean)) verifyMutation.mutate();
  }

  function handleKeyPress(i: number, key: string) {
    if (key === "Backspace" && !otp[i] && i > 0) inputs.current[i - 1]?.focus();
  }

  const masked = phone
    ? phone.slice(0, 5) + "***" + phone.slice(-3)
    : "your phone";

  return (
    <KeyboardAvoidingView
      style={{ flex: 1, backgroundColor: "#fafafa" }}
      behavior={Platform.OS === "ios" ? "padding" : "height"}
    >
      <View style={[styles.container, { paddingTop: insets.top + 24 }]}>
        <View style={styles.icon}><Text style={styles.iconText}>📱</Text></View>

        <Text style={styles.title}>Verify your number</Text>
        <Text style={styles.subtitle}>
          Enter the 6-digit code sent to{"\n"}
          <Text style={styles.phone}>{masked}</Text>
        </Text>

        <View style={styles.otpRow}>
          {otp.map((digit, i) => (
            <TextInput
              key={i}
              ref={(r) => { inputs.current[i] = r; }}
              value={digit}
              onChangeText={(v) => handleChange(i, v)}
              onKeyPress={({ nativeEvent }) => handleKeyPress(i, nativeEvent.key)}
              keyboardType="number-pad"
              maxLength={1}
              style={[styles.otpBox, digit ? styles.otpBoxFilled : {}]}
              autoFocus={i === 0}
              selectTextOnFocus
            />
          ))}
        </View>

        <TouchableOpacity
          style={[styles.primaryBtn, (otp.join("").length < 6 || verifyMutation.isPending) && styles.btnDisabled]}
          onPress={() => verifyMutation.mutate()}
          disabled={otp.join("").length < 6 || verifyMutation.isPending}
        >
          {verifyMutation.isPending
            ? <ActivityIndicator color="#fff" />
            : <Text style={styles.primaryBtnText}>Confirm</Text>}
        </TouchableOpacity>

        <View style={styles.resendRow}>
          <Text style={styles.resendLabel}>Didn't receive it? </Text>
          <TouchableOpacity onPress={() => resendMutation.mutate()} disabled={resendMutation.isPending}>
            <Text style={styles.resendLink}>
              {resendMutation.isPending ? "Sending…" : "Resend code"}
            </Text>
          </TouchableOpacity>
        </View>
      </View>
    </KeyboardAvoidingView>
  );
}

const styles = StyleSheet.create({
  container:     { flex: 1, paddingHorizontal: 24, alignItems: "center" },
  icon:          { width: 72, height: 72, borderRadius: 20, backgroundColor: "#f0fdf4", alignItems: "center", justifyContent: "center", marginBottom: 24 },
  iconText:      { fontSize: 32 },
  title:         { fontSize: 24, fontWeight: "700", color: "#171717", marginBottom: 8, textAlign: "center" },
  subtitle:      { fontSize: 14, color: "#737373", textAlign: "center", lineHeight: 22, marginBottom: 32 },
  phone:         { color: BRAND_GREEN, fontWeight: "600" },
  otpRow:        { flexDirection: "row", gap: 10, marginBottom: 28 },
  otpBox: {
    width: 48, height: 58, borderWidth: 2, borderColor: "#e5e5e5",
    borderRadius: 12, textAlign: "center", fontSize: 24, fontWeight: "700",
    color: "#171717", backgroundColor: "#fff",
  },
  otpBoxFilled:  { borderColor: BRAND_GREEN, backgroundColor: "#f0fdf4" },
  primaryBtn:    { backgroundColor: BRAND_GREEN, borderRadius: 12, paddingVertical: 15, paddingHorizontal: 40, alignItems: "center", width: "100%" },
  primaryBtnText:{ color: "#fff", fontWeight: "600", fontSize: 16 },
  btnDisabled:   { opacity: 0.5 },
  resendRow:     { flexDirection: "row", marginTop: 20 },
  resendLabel:   { color: "#737373", fontSize: 14 },
  resendLink:    { color: BRAND_GREEN, fontWeight: "600", fontSize: 14 },
});
