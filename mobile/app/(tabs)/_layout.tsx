import React from "react";
import { StyleSheet, View } from "react-native";
import { Tabs } from "expo-router";
import { Home, MapPin, Pill, Search, User } from "lucide-react-native";
import type { LucideIcon } from "lucide-react-native";
import { useSafeAreaInsets } from "react-native-safe-area-context";
import { AskDawaiFloatingMascot } from "../../src/components/AskDawaiFloatingMascot";
import { useTheme } from "../../src/theme/ThemeContext";
import { FONTS, RADII } from "../../src/theme/tokens";

function TabPillIcon({
  icon: Icon,
  focused,
  isDark,
}: {
  icon: LucideIcon;
  focused: boolean;
  isDark: boolean;
}) {
  const activeBg = isDark ? "#2E6A4C" : "#1E4635";
  const activeIconColor = "#FFFFFF";
  const inactiveIconColor = isDark ? "#789082" : "#8A968F";

  return (
    <View
      style={[
        styles.pillWrap,
        focused && { backgroundColor: activeBg },
      ]}
    >
      <Icon
        size={20}
        color={focused ? activeIconColor : inactiveIconColor}
        strokeWidth={focused ? 2.4 : 1.9}
      />
    </View>
  );
}

export default function TabsLayout() {
  const { colors, isDark } = useTheme();
  const insets = useSafeAreaInsets();
  const bottomPad = Math.max(insets.bottom, 10);
  const tabBarHeight = 66 + bottomPad;

  return (
    <View style={{ flex: 1 }}>
      <Tabs
        screenOptions={{
          headerShown: false,
          animation: "none",
          tabBarActiveTintColor: isDark ? "#6EE7B7" : "#1E4635",
          tabBarInactiveTintColor: isDark ? "#789082" : "#8A968F",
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
            marginTop: 2,
          },
        }}
      >
        <Tabs.Screen
          name="home"
          options={{
            title: "الرئيسية",
            lazy: false,
            tabBarIcon: ({ focused }) => (
              <TabPillIcon icon={Home} focused={focused} isDark={isDark} />
            ),
          }}
        />
        <Tabs.Screen
          name="search"
          options={{
            title: "البحث",
            lazy: false,
            tabBarIcon: ({ focused }) => (
              <TabPillIcon icon={Search} focused={focused} isDark={isDark} />
            ),
          }}
        />
        <Tabs.Screen
          name="medications"
          options={{
            title: "أدويتي",
            lazy: false,
            tabBarIcon: ({ focused }) => (
              <TabPillIcon icon={Pill} focused={focused} isDark={isDark} />
            ),
          }}
        />
        <Tabs.Screen
          name="pharmacies"
          options={{
            title: "الصيدليات",
            lazy: true,
            tabBarIcon: ({ focused }) => (
              <TabPillIcon icon={MapPin} focused={focused} isDark={isDark} />
            ),
          }}
        />
        <Tabs.Screen
          name="profile"
          options={{
            title: "حسابي",
            lazy: false,
            tabBarIcon: ({ focused }) => (
              <TabPillIcon icon={User} focused={focused} isDark={isDark} />
            ),
          }}
        />
      </Tabs>
      <AskDawaiFloatingMascot bottomOffset={tabBarHeight + 14} />
    </View>
  );
}

const styles = StyleSheet.create({
  pillWrap: {
    width: 48,
    height: 30,
    borderRadius: RADII.full,
    alignItems: "center",
    justifyContent: "center",
  },
});
