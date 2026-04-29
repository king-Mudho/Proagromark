/**
 * app/(auth)/register.tsx (Mobile)
 * Full registration with role selection and phone verification flow.
 */

import React, { useState } from "react";
import {
  View,
  Text,
  TextInput,
  TouchableOpacity,
  StyleSheet,
  ScrollView,
  KeyboardAvoidingView,
  Platform,
  ActivityIndicator,
} from "react-native";
import { router } from "expo-router";
import { useMutation } from "@tanstack/react-query";
import { useSafeAreaInsets } from "react-native-safe-area-context";
import Toast from "react-native-toast-message";
import { authService } from "@/services/auth.service";

const BRAND_GREEN = "#16a34a";

const ROLES = [
  { value: "CUSTOMER", label: "Customer", emoji: "🛒", desc: "Buy fresh produce" },
  { value: "FARMER",   label: "Farmer",   emoji: "🌾", desc: "Sell your harvest" },
  { value: "DRIVER",   label: "Driver",   emoji: "🚚", desc: "Deliver orders" },
] as const;

type Role = "CUSTOMER" | "FARMER" | "DRIVER";

interface FormState {
  first_name: string;
  last_name:  string;
  email:      string;
  phone:      string;
  password:   string;
  confirm:    string;
  role:       Role;
}

interface FormErrors {
  first_name?: string;
  last_name?:  string;
  email?:      string;
  phone?:      string;
  password?:   string;
  confirm?:    string;
}

function validate(form: FormState): FormErrors {
  const errors: FormErrors = {};
  if (!form.first_name.trim()) errors.first_name = "First name is required";
  if (!form.last_name.trim())  errors.last_name  = "Last name is required";
  if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(form.email)) errors.email = "Enter a valid email";
  if (!/^\+2637[1-9]\d{7}$/.test(form.phone)) errors.phone = "Enter a valid Zimbabwean number (+263...)";
  if (form.password.length < 8) errors.password = "At least 8 characters";
  else if (!/[A-Z]/.test(form.password)) errors.password = "Must contain an uppercase letter";
  else if (!/\d/.test(form.password))    errors.password = "Must contain a number";
  if (form.password !== form.confirm)   errors.confirm  = "Passwords do not match";
  return errors;
}

export default function RegisterScreen() {
  const insets = useSafeAreaInsets();
  const [form, setForm] = useState<FormState>({
    first_name: "", last_name: "", email: "",
    phone: "+263", password: "", confirm: "", role: "CUSTOMER",
  });
  const [errors, setErrors] = useState<FormErrors>({});
  const [showPass, setShowPass] = useState(false);

  const set = (key: keyof FormState) => (val: string) =>
    setForm((f) => ({ ...f, [key]: val }));

  const mutation = useMutation({
    mutationFn: () =>
      authService.register({
        first_name:       form.first_name.trim(),
        last_name:        form.last_name.trim(),
        email:            form.email.toLowerCase().trim(),
        phone:            form.phone,
        password:         form.password,
        confirm_password: form.confirm,
        role:             form.role,
      }),
    onSuccess: () => {
      Toast.show({ type: "success", text1: "Account created!", text2: "Please verify your phone." });
      router.replace({
        pathname: "/(auth)/verify-phone",
        params: { phone: form.phone },
      } as any);
    },
    onError: (err: any) => {
      Toast.show({ type: "error", text1: err.message || "Registration failed." });
    },
  });

  function handleSubmit() {
    const errs = validate(form);
    setErrors(errs);
    if (Object.keys(errs).length === 0) mutation.mutate();
  }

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
        <TouchableOpacity onPress={() => router.back()} style={styles.backBtn}>
          <Text style={styles.backText}>← Back</Text>
        </TouchableOpacity>

        <Text style={styles.title}>Create account</Text>
        <Text style={styles.subtitle}>Join Zimbabwe's agricultural marketplace</Text>

        {/* Role selector */}
        <Text style={styles.sectionLabel}>I am a…</Text>
        <View style={styles.roleRow}>
          {ROLES.map(({ value, label, emoji, desc }) => (
            <TouchableOpacity
              key={value}
              style={[styles.roleCard, form.role === value && styles.roleCardActive]}
              onPress={() => setForm((f) => ({ ...f, role: value }))}
            >
              <Text style={styles.roleEmoji}>{emoji}</Text>
              <Text style={[styles.roleLabel, form.role === value && styles.roleLabelActive]}>{label}</Text>
              <Text style={styles.roleDesc}>{desc}</Text>
              {form.role === value && <View style={styles.roleDot} />}
            </TouchableOpacity>
          ))}
        </View>

        {/* Form fields */}
        <View style={styles.row}>
          <View style={styles.half}>
            <Text style={styles.label}>First name</Text>
            <TextInput
              value={form.first_name}
              onChangeText={set("first_name")}
              style={[styles.input, errors.first_name && styles.inputError]}
              placeholder="Tendai"
              placeholderTextColor="#a3a3a3"
            />
            {errors.first_name && <Text style={styles.errorText}>{errors.first_name}</Text>}
          </View>
          <View style={styles.half}>
            <Text style={styles.label}>Last name</Text>
            <TextInput
              value={form.last_name}
              onChangeText={set("last_name")}
              style={[styles.input, errors.last_name && styles.inputError]}
              placeholder="Moyo"
              placeholderTextColor="#a3a3a3"
            />
            {errors.last_name && <Text style={styles.errorText}>{errors.last_name}</Text>}
          </View>
        </View>

        <Text style={styles.label}>Email address</Text>
        <TextInput
          value={form.email}
          onChangeText={set("email")}
          style={[styles.input, errors.email && styles.inputError]}
          placeholder="you@example.com"
          placeholderTextColor="#a3a3a3"
          keyboardType="email-address"
          autoCapitalize="none"
        />
        {errors.email && <Text style={styles.errorText}>{errors.email}</Text>}

        <Text style={styles.label}>Phone number</Text>
        <TextInput
          value={form.phone}
          onChangeText={(v) => { if (v.startsWith("+263")) set("phone")(v); }}
          style={[styles.input, errors.phone && styles.inputError]}
          placeholder="+263771234567"
          placeholderTextColor="#a3a3a3"
          keyboardType="phone-pad"
          maxLength={13}
        />
        {errors.phone && <Text style={styles.errorText}>{errors.phone}</Text>}

        <Text style={styles.label}>Password</Text>
        <View style={styles.passwordRow}>
          <TextInput
            value={form.password}
            onChangeText={set("password")}
            style={[styles.input, styles.passwordInput, errors.password && styles.inputError]}
            placeholder="Min 8 chars, 1 uppercase, 1 number"
            placeholderTextColor="#a3a3a3"
            secureTextEntry={!showPass}
          />
          <TouchableOpacity style={styles.eyeBtn} onPress={() => setShowPass(!showPass)}>
            <Text style={styles.eyeText}>{showPass ? "🙈" : "👁"}</Text>
          </TouchableOpacity>
        </View>
        {errors.password && <Text style={styles.errorText}>{errors.password}</Text>}

        <Text style={styles.label}>Confirm password</Text>
        <TextInput
          value={form.confirm}
          onChangeText={set("confirm")}
          style={[styles.input, errors.confirm && styles.inputError]}
          placeholder="Repeat your password"
          placeholderTextColor="#a3a3a3"
          secureTextEntry={!showPass}
        />
        {errors.confirm && <Text style={styles.errorText}>{errors.confirm}</Text>}

        <TouchableOpacity
          style={[styles.submitBtn, mutation.isPending && styles.btnDisabled]}
          onPress={handleSubmit}
          disabled={mutation.isPending}
        >
          {mutation.isPending ? (
            <ActivityIndicator color="#fff" size="small" />
          ) : (
            <Text style={styles.submitText}>Create account</Text>
          )}
        </TouchableOpacity>

        <View style={styles.footer}>
          <Text style={styles.footerText}>Already have an account? </Text>
          <TouchableOpacity onPress={() => router.replace("/(auth)/login" as any)}>
            <Text style={styles.footerLink}>Sign in</Text>
          </TouchableOpacity>
        </View>
      </ScrollView>
    </KeyboardAvoidingView>
  );
}

const styles = StyleSheet.create({
  container:       { padding: 20 },
  backBtn:         { marginBottom: 16 },
  backText:        { color: "#737373", fontSize: 14 },
  title:           { fontSize: 26, fontWeight: "700", color: "#171717", marginBottom: 4 },
  subtitle:        { fontSize: 14, color: "#737373", marginBottom: 24 },
  sectionLabel:    { fontSize: 13, fontWeight: "600", color: "#525252", marginBottom: 10 },
  roleRow:         { flexDirection: "row", gap: 10, marginBottom: 24 },
  roleCard: {
    flex: 1, backgroundColor: "#fff", borderRadius: 14, padding: 12,
    borderWidth: 2, borderColor: "#e5e5e5", alignItems: "center", position: "relative",
  },
  roleCardActive:  { borderColor: BRAND_GREEN, backgroundColor: "#f0fdf4" },
  roleEmoji:       { fontSize: 22, marginBottom: 6 },
  roleLabel:       { fontSize: 13, fontWeight: "600", color: "#525252" },
  roleLabelActive: { color: BRAND_GREEN },
  roleDesc:        { fontSize: 10, color: "#a3a3a3", textAlign: "center", marginTop: 2 },
  roleDot: {
    position: "absolute", top: 8, right: 8,
    width: 8, height: 8, borderRadius: 4, backgroundColor: BRAND_GREEN,
  },
  row:             { flexDirection: "row", gap: 12, marginBottom: 0 },
  half:            { flex: 1 },
  label:           { fontSize: 13, fontWeight: "500", color: "#404040", marginBottom: 6, marginTop: 14 },
  input: {
    borderWidth: 1.5, borderColor: "#e5e5e5", borderRadius: 12,
    paddingHorizontal: 14, paddingVertical: 13, fontSize: 15,
    color: "#171717", backgroundColor: "#fff",
  },
  inputError:      { borderColor: "#ef4444" },
  errorText:       { color: "#ef4444", fontSize: 11, marginTop: 4 },
  passwordRow:     { position: "relative" },
  passwordInput:   { paddingRight: 44 },
  eyeBtn: {
    position: "absolute", right: 12, top: 14,
  },
  eyeText:         { fontSize: 18 },
  submitBtn: {
    backgroundColor: BRAND_GREEN, borderRadius: 12,
    paddingVertical: 15, alignItems: "center", marginTop: 24,
  },
  submitText:      { color: "#fff", fontWeight: "600", fontSize: 16 },
  btnDisabled:     { opacity: 0.5 },
  footer:          { flexDirection: "row", justifyContent: "center", marginTop: 20 },
  footerText:      { color: "#737373", fontSize: 14 },
  footerLink:      { color: BRAND_GREEN, fontWeight: "600", fontSize: 14 },
});
