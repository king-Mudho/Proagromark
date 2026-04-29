/**
 * app/(tabs)/kyc.tsx (Mobile - Farmer)
 * KYC document upload screen.
 */

import React, { useState } from "react";
import {
  View, Text, TouchableOpacity, StyleSheet,
  ScrollView, ActivityIndicator, Platform, Alert,
} from "react-native";
import * as ImagePicker from "expo-image-picker";
import * as DocumentPicker from "expo-document-picker";
import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { useSafeAreaInsets } from "react-native-safe-area-context";
import Toast from "react-native-toast-message";
import { farmerService } from "@/services/farmer.service";

const BRAND_GREEN = "#16a34a";

const ID_TYPES = [
  { value: "NATIONAL_ID",     label: "National ID"       },
  { value: "PASSPORT",        label: "Passport"          },
  { value: "DRIVERS_LICENSE", label: "Driver's License"  },
];

interface PickedFile {
  name: string;
  uri:  string;
  type: string;
  size: number;
}

export default function KYCScreen() {
  const insets = useSafeAreaInsets();
  const queryClient = useQueryClient();
  const [idType,  setIdType]  = useState("NATIONAL_ID");
  const [idFile,  setIdFile]  = useState<PickedFile | null>(null);
  const [bizFile, setBizFile] = useState<PickedFile | null>(null);

  const { data: kycData } = useQuery({
    queryKey: ["farmer", "kyc-status"],
    queryFn:  () => farmerService.getKYCStatus(),
  });

  const kycStatus = (kycData as any)?.data?.kyc_status ?? "NOT_SUBMITTED";
  const reason    = (kycData as any)?.data?.kyc_rejection_reason;

  const submitMutation = useMutation({
    mutationFn: async () => {
      if (!idFile) throw new Error("Please select your ID document.");
      const form = new FormData();
      form.append("id_document_type", idType);
      form.append("id_document", {
        uri:  idFile.uri,
        name: idFile.name,
        type: idFile.type,
      } as any);
      if (bizFile) {
        form.append("business_registration", {
          uri:  bizFile.uri,
          name: bizFile.name,
          type: bizFile.type,
        } as any);
      }
      return farmerService.submitKYC(form as any);
    },
    onSuccess: () => {
      Toast.show({ type: "success", text1: "KYC submitted!", text2: "We'll notify you once reviewed." });
      queryClient.invalidateQueries({ queryKey: ["farmer"] });
      setIdFile(null);
      setBizFile(null);
    },
    onError: (err: any) => {
      Toast.show({ type: "error", text1: err.message || "Submission failed." });
    },
  });

  async function pickDocument(setter: (f: PickedFile) => void) {
    Alert.alert("Select Source", "Choose how to upload your document", [
      {
        text: "Camera",
        onPress: async () => {
          const { status } = await ImagePicker.requestCameraPermissionsAsync();
          if (status !== "granted") { Toast.show({ type: "error", text1: "Camera permission required." }); return; }
          const result = await ImagePicker.launchCameraAsync({ quality: 0.8, mediaTypes: ImagePicker.MediaTypeOptions.Images });
          if (!result.canceled) {
            const asset = result.assets[0];
            setter({ uri: asset.uri, name: "document.jpg", type: "image/jpeg", size: 0 });
          }
        },
      },
      {
        text: "Gallery",
        onPress: async () => {
          const result = await ImagePicker.launchImageLibraryAsync({ quality: 0.8, mediaTypes: ImagePicker.MediaTypeOptions.Images });
          if (!result.canceled) {
            const asset = result.assets[0];
            setter({ uri: asset.uri, name: asset.fileName || "document.jpg", type: "image/jpeg", size: 0 });
          }
        },
      },
      {
        text: "Files (PDF)",
        onPress: async () => {
          const result = await DocumentPicker.getDocumentAsync({ type: ["application/pdf"] });
          if (!result.canceled) {
            const asset = result.assets[0];
            setter({ uri: asset.uri, name: asset.name, type: "application/pdf", size: asset.size || 0 });
          }
        },
      },
      { text: "Cancel", style: "cancel" },
    ]);
  }

  const canSubmit = kycStatus === "NOT_SUBMITTED" || kycStatus === "REJECTED";

  return (
    <ScrollView
      style={styles.container}
      contentContainerStyle={{ paddingTop: insets.top + 16, paddingBottom: 40 }}
      showsVerticalScrollIndicator={false}
    >
      <Text style={styles.title}>Identity Verification</Text>
      <Text style={styles.subtitle}>
        Upload your documents to start selling on Proagromark.
      </Text>

      {/* Status banner */}
      {kycStatus !== "NOT_SUBMITTED" && (
        <View style={[styles.banner, {
          backgroundColor: {
            APPROVED: "#f0fdf4", PENDING: "#fefce8", REJECTED: "#fee2e2"
          }[kycStatus] ?? "#eff6ff",
        }]}>
          <Text style={styles.bannerTitle}>
            {{ APPROVED: "✅ Verified", PENDING: "⏳ Under Review", REJECTED: "❌ Rejected" }[kycStatus] ?? "📋 Action Required"}
          </Text>
          {kycStatus === "REJECTED" && reason && (
            <Text style={styles.bannerBody}>{reason}</Text>
          )}
        </View>
      )}

      {canSubmit && (
        <View style={styles.form}>
          {/* ID Type selector */}
          <Text style={styles.label}>Document Type</Text>
          <View style={styles.typeRow}>
            {ID_TYPES.map(({ value, label }) => (
              <TouchableOpacity
                key={value}
                style={[styles.typeBtn, idType === value && styles.typeBtnActive]}
                onPress={() => setIdType(value)}
              >
                <Text style={[styles.typeBtnText, idType === value && styles.typeBtnTextActive]}>
                  {label}
                </Text>
              </TouchableOpacity>
            ))}
          </View>

          {/* ID Document */}
          <Text style={styles.label}>ID Document *</Text>
          <TouchableOpacity
            style={[styles.uploadBtn, idFile && styles.uploadBtnFilled]}
            onPress={() => pickDocument(setIdFile)}
          >
            {idFile ? (
              <>
                <Text style={styles.fileEmoji}>📄</Text>
                <View style={styles.fileInfo}>
                  <Text style={styles.fileName} numberOfLines={1}>{idFile.name}</Text>
                  <Text style={styles.fileSize}>Tap to change</Text>
                </View>
              </>
            ) : (
              <>
                <Text style={styles.uploadEmoji}>📤</Text>
                <Text style={styles.uploadText}>Tap to upload ID Document</Text>
                <Text style={styles.uploadHint}>PDF, JPEG or PNG</Text>
              </>
            )}
          </TouchableOpacity>

          {/* Business Registration */}
          <Text style={styles.label}>Business Registration <Text style={styles.optional}>(optional)</Text></Text>
          <TouchableOpacity
            style={[styles.uploadBtn, bizFile && styles.uploadBtnFilled]}
            onPress={() => pickDocument(setBizFile)}
          >
            {bizFile ? (
              <>
                <Text style={styles.fileEmoji}>📄</Text>
                <View style={styles.fileInfo}>
                  <Text style={styles.fileName} numberOfLines={1}>{bizFile.name}</Text>
                  <Text style={styles.fileSize}>Tap to change</Text>
                </View>
              </>
            ) : (
              <>
                <Text style={styles.uploadEmoji}>📤</Text>
                <Text style={styles.uploadText}>Tap to upload Business Reg.</Text>
                <Text style={styles.uploadHint}>PDF, JPEG or PNG</Text>
              </>
            )}
          </TouchableOpacity>

          <TouchableOpacity
            style={[styles.submitBtn, (!idFile || submitMutation.isPending) && styles.btnDisabled]}
            onPress={() => submitMutation.mutate()}
            disabled={!idFile || submitMutation.isPending}
          >
            {submitMutation.isPending
              ? <ActivityIndicator color="#fff" />
              : <Text style={styles.submitText}>Submit for Verification</Text>
            }
          </TouchableOpacity>
        </View>
      )}
    </ScrollView>
  );
}

const styles = StyleSheet.create({
  container:        { flex: 1, backgroundColor: "#fafafa", paddingHorizontal: 20 },
  title:            { fontSize: 24, fontWeight: "700", color: "#171717", marginBottom: 6 },
  subtitle:         { fontSize: 14, color: "#737373", marginBottom: 20, lineHeight: 22 },
  banner:           { borderRadius: 14, padding: 14, marginBottom: 20 },
  bannerTitle:      { fontSize: 14, fontWeight: "700", color: "#171717" },
  bannerBody:       { fontSize: 13, color: "#525252", marginTop: 4 },
  form:             { gap: 8 },
  label:            { fontSize: 13, fontWeight: "600", color: "#404040", marginTop: 12, marginBottom: 8 },
  optional:         { fontWeight: "400", color: "#a3a3a3" },
  typeRow:          { flexDirection: "row", gap: 8 },
  typeBtn:          { flex: 1, paddingVertical: 10, borderRadius: 10, borderWidth: 1.5, borderColor: "#e5e5e5", alignItems: "center", backgroundColor: "#fff" },
  typeBtnActive:    { borderColor: BRAND_GREEN, backgroundColor: "#f0fdf4" },
  typeBtnText:      { fontSize: 12, fontWeight: "500", color: "#525252" },
  typeBtnTextActive: { color: BRAND_GREEN, fontWeight: "600" },
  uploadBtn:        { borderWidth: 2, borderColor: "#e5e5e5", borderStyle: "dashed", borderRadius: 14, padding: 20, alignItems: "center", backgroundColor: "#fff" },
  uploadBtnFilled:  { borderColor: BRAND_GREEN, borderStyle: "solid", backgroundColor: "#f0fdf4" },
  uploadEmoji:      { fontSize: 28, marginBottom: 8 },
  uploadText:       { fontSize: 14, fontWeight: "500", color: "#525252" },
  uploadHint:       { fontSize: 12, color: "#a3a3a3", marginTop: 4 },
  fileEmoji:        { fontSize: 24 },
  fileInfo:         { flex: 1, marginLeft: 10 },
  fileName:         { fontSize: 13, fontWeight: "600", color: "#171717" },
  fileSize:         { fontSize: 11, color: "#a3a3a3", marginTop: 2 },
  submitBtn:        { backgroundColor: BRAND_GREEN, borderRadius: 14, paddingVertical: 16, alignItems: "center", marginTop: 24 },
  submitText:       { color: "#fff", fontWeight: "600", fontSize: 16 },
  btnDisabled:      { opacity: 0.5 },
});
