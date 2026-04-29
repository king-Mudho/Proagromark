/**
 * app/(auth)/login.tsx (Mobile)
 * Phone-first OTP login with email fallback and biometric unlock.
 */

import React, { useState, useRef, useEffect } from "react";
import {
  View,
  Text,
  TextInput,
  TouchableOpacity,
  StyleSheet,
  KeyboardAvoidingView,
  Platform,
  ScrollView,
  ActivityIndicator,
  Alert,
} from "react-native";
import { router } from "expo-router";
import { useMutation } from "@tanstack/react-query";
import { useSafeAreaInsets } from "react-native-safe-area-context";
import Toast from "react-native-toast-message";
import { useAuthStore, selectIsAuthenticated } from "@/store/auth.store";
import { authService } from "@/services/auth.service";

const BRAND_GREEN = "#16a34a";
const BRAND_DARK  = "#15803d";

// ─── Phone step ──────────────────────────────────────────────────────────────

function PhoneStep({ onOTPSent }: { onOTPSent: (phone: string) => void }) {
  const [phone, setPhone] = useState("+263");

  const mutation = useMutation({
    mutationFn: () => authService.loginPhoneInitiate(phone),
    onSuccess: () => {
      Toast.show({ type: "success", text1: "OTP sent to your phone." });
      onOTPSent(phone);
    },
    onError: (err: any) => {
      Toast.show({ type: "error", text1: err.message || "Could not send OTP." });
    },
  });

  const isValidPhone = /^\+2637[1-9]\d{7}$/.test(phone);

  return (
    <View style={styles.stepContainer}>
      <Text style={styles.stepTitle}>Enter your phone number</Text>
      <Text style={styles.stepSubtitle}>
        We'll send a one-time code to verify it's you.
      </Text>

      <View style={styles.inputWrapper}>
        <TextInput
          value={phone}
          onChangeText={(v) => {
            if (!v.startsWith("+263")) return;
            setPhone(v);
          }}
          keyboardType="phone-pad"
          style={styles.input}
          placeholder="+263771234567"
          placeholderTextColor="#a3a3a3"
          maxLength={13}
          autoFocus
        />
      </View>

      <TouchableOpacity
        style={[styles.primaryBtn, (!isValidPhone || mutation.isPending) && styles.btnDisabled]}
        onPress={() => mutation.mutate()}
        disabled={!isValidPhone || mutation.isPending}
      >
        {mutation.isPending ? (
          <ActivityIndicator color="#fff" size="small" />
        ) : (
          <Text style={styles.primaryBtnText}>Send OTP</Text>
        )}
      </TouchableOpacity>
    </View>
  );
}

// ─── OTP step ─────────────────────────────────────────────────────────────────

function OTPStep({ phone, onBack }: { phone: string; onBack: () => void }) {
  const { setAuth } = useAuthStore();
  const [otp, setOtp] = useState(["", "", "", "", "", ""]);
  const inputs = useRef<(TextInput | null)[]>([]);

  const mutation = useMutation({
    mutationFn: () => authService.loginPhoneComplete(phone, otp.join("")),
    onSuccess: async (res) => {
      const { access, refresh, user } = res.data;
      await setAuth(user, { access, refresh });
      const routes: Record<string, string> = {
        CUSTOMER: "/(tabs)/",
        FARMER:   "/(tabs)/dashboard",
        DRIVER:   "/(tabs)/deliveries",
        ADMIN:    "/(tabs)/",
      };
      router.replace((routes[user.role] || "/(tabs)/") as any);
    },
    onError: (err: any) => {
      Toast.show({ type: "error", text1: err.message || "Invalid OTP." });
      setOtp(["", "", "", "", "", ""]);
      inputs.current[0]?.focus();
    },
  });

  function handleChange(index: number, value: string) {
    if (!/^\d?$/.test(value)) return;
    const next = [...otp];
    next[index] = value;
    setOtp(next);
    if (value && index < 5) {
      inputs.current[index + 1]?.focus();
    }
    // Auto-submit when all filled
    if (value && index === 5 && next.every(Boolean)) {
      mutation.mutate();
    }
  }

  function handleKeyPress(index: number, key: string) {
    if (key === "Backspace" && !otp[index] && index > 0) {
      inputs.current[index - 1]?.focus();
    }
  }

  const maskedPhone = phone.slice(0, 6) + "***" + phone.slice(-4);

  return (
    <View style={styles.stepContainer}>
      <Text style={styles.stepTitle}>Verify your number</Text>
      <Text style={styles.stepSubtitle}>
        Enter the 6-digit code sent to{"\n"}
        <Text style={styles.phoneHighlight}>{maskedPhone}</Text>
      </Text>

      {/* OTP boxes */}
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
        style={[styles.primaryBtn, (otp.join("").length < 6 || mutation.isPending) && styles.btnDisabled]}
        onPress={() => mutation.mutate()}
        disabled={otp.join("").length < 6 || mutation.isPending}
      >
        {mutation.isPending ? (
          <ActivityIndicator color="#fff" size="small" />
        ) : (
          <Text style={styles.primaryBtnText}>Verify & Sign in</Text>
        )}
      </TouchableOpacity>

      <TouchableOpacity style={styles.ghostBtn} onPress={onBack}>
        <Text style={styles.ghostBtnText}>← Change number</Text>
      </TouchableOpacity>
    </View>
  );
}

// ─── Main Login Screen ────────────────────────────────────────────────────────

export default function LoginScreen() {
  const insets = useSafeAreaInsets();
  const { authenticateWithBiometric, biometricAvailable, biometricEnabled, isAuthenticated } = useAuthStore();
  const [step, setStep]   = useState<"phone" | "otp">("phone");
  const [phone, setPhone] = useState("");

  // Biometric prompt on mount if applicable
  useEffect(() => {
    if (biometricAvailable && biometricEnabled && !isAuthenticated) {
      handleBiometric();
    }
  }, []);

  async function handleBiometric() {
    const success = await authenticateWithBiometric();
    if (success) {
      router.replace("/(tabs)/" as any);
    }
  }

  return (
    <KeyboardAvoidingView
      style={{ flex: 1 }}
      behavior={Platform.OS === "ios" ? "padding" : "height"}
    >
      <ScrollView
        contentContainerStyle={[styles.container, { paddingTop: insets.top + 20, paddingBottom: insets.bottom + 20 }]}
        keyboardShouldPersistTaps="handled"
        showsVerticalScrollIndicator={false}
      >
        {/* Logo */}
        <View style={styles.logoRow}>
          <View style={styles.logoMark}>
            <Text style={styles.logoIcon}>🌿</Text>
          </View>
          <Text style={styles.logoText}>Proagromark</Text>
        </View>

        <View style={styles.card}>
          {step === "phone" && (
            <PhoneStep onOTPSent={(p) => { setPhone(p); setStep("otp"); }} />
          )}
          {step === "otp" && (
            <OTPStep phone={phone} onBack={() => { setStep("phone"); }} />
          )}
        </View>

        {biometricAvailable && biometricEnabled && (
          <TouchableOpacity style={styles.biometricBtn} onPress={handleBiometric}>
            <Text style={styles.biometricText}>🔐 Unlock with biometrics</Text>
          </TouchableOpacity>
        )}

        <View style={styles.footer}>
          <Text style={styles.footerText}>Don't have an account? </Text>
          <TouchableOpacity onPress={() => router.push("/(auth)/register" as any)}>
            <Text style={styles.footerLink}>Sign up</Text>
          </TouchableOpacity>
        </View>
      </ScrollView>
    </KeyboardAvoidingView>
  );
}

// ─── Styles ───────────────────────────────────────────────────────────────────

const styles = StyleSheet.create({
  container: {
    flexGrow: 1,
    backgroundColor: "#fafafa",
    paddingHorizontal: 20,
  },
  logoRow: {
    flexDirection: "row",
    alignItems: "center",
    gap: 10,
    marginBottom: 32,
  },
  logoMark: {
    width: 40,
    height: 40,
    borderRadius: 12,
    backgroundColor: BRAND_GREEN,
    alignItems: "center",
    justifyContent: "center",
  },
  logoIcon: { fontSize: 20 },
  logoText: {
    fontFamily: Platform.OS === "ios" ? "System" : "Roboto",
    fontSize: 20,
    fontWeight: "700",
    color: "#171717",
  },
  card: {
    backgroundColor: "#fff",
    borderRadius: 20,
    padding: 24,
    shadowColor: "#000",
    shadowOffset: { width: 0, height: 2 },
    shadowOpacity: 0.06,
    shadowRadius: 12,
    elevation: 3,
    marginBottom: 16,
  },
  stepContainer: { gap: 20 },
  stepTitle: {
    fontSize: 22,
    fontWeight: "700",
    color: "#171717",
  },
  stepSubtitle: {
    fontSize: 14,
    color: "#737373",
    lineHeight: 22,
  },
  phoneHighlight: {
    color: BRAND_GREEN,
    fontWeight: "600",
  },
  inputWrapper: {
    borderWidth: 1.5,
    borderColor: "#e5e5e5",
    borderRadius: 12,
    backgroundColor: "#fff",
  },
  input: {
    paddingHorizontal: 16,
    paddingVertical: 14,
    fontSize: 16,
    color: "#171717",
  },
  otpRow: {
    flexDirection: "row",
    justifyContent: "space-between",
    gap: 8,
  },
  otpBox: {
    flex: 1,
    height: 56,
    borderWidth: 2,
    borderColor: "#e5e5e5",
    borderRadius: 12,
    textAlign: "center",
    fontSize: 22,
    fontWeight: "700",
    color: "#171717",
    backgroundColor: "#fff",
  },
  otpBoxFilled: {
    borderColor: BRAND_GREEN,
    backgroundColor: "#f0fdf4",
  },
  primaryBtn: {
    backgroundColor: BRAND_GREEN,
    borderRadius: 12,
    paddingVertical: 15,
    alignItems: "center",
  },
  primaryBtnText: {
    color: "#fff",
    fontWeight: "600",
    fontSize: 15,
  },
  btnDisabled: {
    opacity: 0.5,
  },
  ghostBtn: {
    alignItems: "center",
    paddingVertical: 8,
  },
  ghostBtnText: {
    color: "#737373",
    fontSize: 14,
  },
  biometricBtn: {
    alignItems: "center",
    paddingVertical: 12,
    marginBottom: 8,
  },
  biometricText: {
    color: BRAND_GREEN,
    fontSize: 14,
    fontWeight: "500",
  },
  footer: {
    flexDirection: "row",
    justifyContent: "center",
    marginTop: 8,
  },
  footerText: { color: "#737373", fontSize: 14 },
  footerLink: { color: BRAND_GREEN, fontWeight: "600", fontSize: 14 },
});
