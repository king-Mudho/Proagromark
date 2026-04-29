/**
 * app/(tabs)/_layout.tsx
 * Role-based bottom tab navigation.
 * Single app, three role UIs: CUSTOMER | FARMER | DRIVER
 */

import { Tabs, Redirect } from "expo-router";
import { View, Text, StyleSheet, Platform } from "react-native";
import { useSafeAreaInsets } from "react-native-safe-area-context";
import {
  Home,
  ShoppingCart,
  Package,
  Truck,
  User,
  BarChart3,
  MessageCircle,
  Bell,
  MapPin,
} from "lucide-react-native";
import { useAuthStore, selectUserRole, selectIsAuthenticated } from "@/store/auth.store";

const BRAND_GREEN = "#16a34a";
const INACTIVE_COLOR = "#a3a3a3";
const TAB_BG = "#ffffff";

function TabIcon({ icon: Icon, focused, label }: {
  icon: React.ElementType;
  focused: boolean;
  label: string;
}) {
  return (
    <View style={styles.tabItem}>
      <Icon
        size={22}
        color={focused ? BRAND_GREEN : INACTIVE_COLOR}
        strokeWidth={focused ? 2.5 : 1.8}
      />
      <Text style={[styles.tabLabel, focused && styles.tabLabelActive]}>
        {label}
      </Text>
    </View>
  );
}

export default function TabsLayout() {
  const isAuthenticated = useAuthStore(selectIsAuthenticated);
  const role = useAuthStore(selectUserRole);

  if (!isAuthenticated) {
    return <Redirect href="/(auth)/login" />;
  }

  const insets = useSafeAreaInsets();

  // ─── CUSTOMER TABS ────────────────────────────────────────────────────────
  if (role === "CUSTOMER") {
    return (
      <Tabs screenOptions={screenOptions(insets.bottom)}>
        <Tabs.Screen
          name="index"
          options={{ tabBarIcon: (p) => <TabIcon {...p} icon={Home} label="Home" /> }}
        />
        <Tabs.Screen
          name="shop"
          options={{ tabBarIcon: (p) => <TabIcon {...p} icon={ShoppingCart} label="Shop" /> }}
        />
        <Tabs.Screen
          name="orders"
          options={{ tabBarIcon: (p) => <TabIcon {...p} icon={Package} label="Orders" /> }}
        />
        <Tabs.Screen
          name="advisory"
          options={{ tabBarIcon: (p) => <TabIcon {...p} icon={MessageCircle} label="Advisor" /> }}
        />
        <Tabs.Screen
          name="profile"
          options={{ tabBarIcon: (p) => <TabIcon {...p} icon={User} label="Profile" /> }}
        />
        {/* Hide farmer/driver tabs for customer */}
        <Tabs.Screen name="dashboard" options={{ href: null }} />
        <Tabs.Screen name="deliveries" options={{ href: null }} />
      </Tabs>
    );
  }

  // ─── FARMER TABS ──────────────────────────────────────────────────────────
  if (role === "FARMER") {
    return (
      <Tabs screenOptions={screenOptions(insets.bottom)}>
        <Tabs.Screen
          name="dashboard"
          options={{ tabBarIcon: (p) => <TabIcon {...p} icon={BarChart3} label="Dashboard" /> }}
        />
        <Tabs.Screen
          name="products"
          options={{ tabBarIcon: (p) => <TabIcon {...p} icon={Package} label="Products" /> }}
        />
        <Tabs.Screen
          name="orders"
          options={{ tabBarIcon: (p) => <TabIcon {...p} icon={ShoppingCart} label="Orders" /> }}
        />
        <Tabs.Screen
          name="advisory"
          options={{ tabBarIcon: (p) => <TabIcon {...p} icon={MessageCircle} label="Advisor" /> }}
        />
        <Tabs.Screen
          name="profile"
          options={{ tabBarIcon: (p) => <TabIcon {...p} icon={User} label="Profile" /> }}
        />
        {/* Hide customer/driver tabs */}
        <Tabs.Screen name="index" options={{ href: null }} />
        <Tabs.Screen name="shop" options={{ href: null }} />
        <Tabs.Screen name="deliveries" options={{ href: null }} />
      </Tabs>
    );
  }

  // ─── DRIVER TABS ──────────────────────────────────────────────────────────
  if (role === "DRIVER") {
    return (
      <Tabs screenOptions={screenOptions(insets.bottom)}>
        <Tabs.Screen
          name="deliveries"
          options={{ tabBarIcon: (p) => <TabIcon {...p} icon={Truck} label="Deliveries" /> }}
        />
        <Tabs.Screen
          name="map"
          options={{ tabBarIcon: (p) => <TabIcon {...p} icon={MapPin} label="Map" /> }}
        />
        <Tabs.Screen
          name="earnings"
          options={{ tabBarIcon: (p) => <TabIcon {...p} icon={BarChart3} label="Earnings" /> }}
        />
        <Tabs.Screen
          name="profile"
          options={{ tabBarIcon: (p) => <TabIcon {...p} icon={User} label="Profile" /> }}
        />
        {/* Hide others */}
        <Tabs.Screen name="index" options={{ href: null }} />
        <Tabs.Screen name="shop" options={{ href: null }} />
        <Tabs.Screen name="orders" options={{ href: null }} />
        <Tabs.Screen name="dashboard" options={{ href: null }} />
        <Tabs.Screen name="products" options={{ href: null }} />
        <Tabs.Screen name="advisory" options={{ href: null }} />
      </Tabs>
    );
  }

  return <Redirect href="/(auth)/login" />;
}

function screenOptions(bottomInset: number) {
  return {
    headerShown: false,
    tabBarStyle: {
      backgroundColor: TAB_BG,
      borderTopWidth: 1,
      borderTopColor: "#f5f5f5",
      height: 56 + bottomInset,
      paddingBottom: bottomInset,
      paddingTop: 6,
      elevation: 8,
      shadowColor: "#000",
      shadowOffset: { width: 0, height: -2 },
      shadowOpacity: 0.06,
      shadowRadius: 8,
    },
    tabBarShowLabel: false,
    tabBarActiveTintColor: BRAND_GREEN,
    tabBarInactiveTintColor: INACTIVE_COLOR,
  };
}

const styles = StyleSheet.create({
  tabItem: {
    alignItems: "center",
    justifyContent: "center",
    gap: 3,
  },
  tabLabel: {
    fontSize: 10,
    fontWeight: "500",
    color: INACTIVE_COLOR,
    fontFamily: Platform.OS === "ios" ? "System" : "Roboto",
  },
  tabLabelActive: {
    color: BRAND_GREEN,
    fontWeight: "600",
  },
});
