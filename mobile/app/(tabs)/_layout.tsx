import React from "react";
import { View } from "react-native";
import { Tabs } from "expo-router";
import { Home, MapPin, Pill, Search, User } from "lucide-react-native";
import { useSafeAreaInsets } from "react-native-safe-area-context";
import { AskDawaiFloatingMascot } from "../../src/components/AskDawaiFloatingMascot";
import { useTheme } from "../../src/theme/ThemeContext";
import { FONTS } from "../../src/theme/tokens";

export default function TabsLayout() {
  const { colors } = useTheme();
  const insets = useSafeAreaInsets();
  const bottomPad = Math.max(insets.bottom, 10);
  const tabBarHeight = 58 + bottomPad;

  return (
    <View style={{ flex: 1 }}>
      <Tabs
        screenOptions={{
          headerShown: false,
          tabBarActiveTintColor: colors.primary,
          tabBarInactiveTintColor: colors.onSurfaceVariant,
          tabBarStyle: {
            backgroundColor: colors.card,
            borderTopColor: colors.outline,
            borderTopWidth: 1,
            height: tabBarHeight,
            paddingTop: 6,
            paddingBottom: bottomPad,
          },
          tabBarLabelStyle: {
            fontFamily: FONTS.arBold,
            fontSize: 11,
          },
        }}
      >
        <Tabs.Screen
          name="home"
          options={{
            title: "الرئيسية",
            tabBarIcon: ({ color, size }) => <Home size={size - 2} color={color} />,
          }}
        />
        <Tabs.Screen
          name="search"
          options={{
            title: "البحث",
            tabBarIcon: ({ color, size }) => <Search size={size - 2} color={color} />,
          }}
        />
        <Tabs.Screen
          name="medications"
          options={{
            title: "أدويتي",
            tabBarIcon: ({ color, size }) => <Pill size={size - 2} color={color} />,
          }}
        />
        <Tabs.Screen
          name="pharmacies"
          options={{
            title: "الصيدليات",
            tabBarIcon: ({ color, size }) => <MapPin size={size - 2} color={color} />,
          }}
        />
        <Tabs.Screen
          name="profile"
          options={{
            title: "حسابي",
            tabBarIcon: ({ color, size }) => <User size={size - 2} color={color} />,
          }}
        />
      </Tabs>
      <AskDawaiFloatingMascot bottomOffset={tabBarHeight + 14} />
    </View>
  );
}
