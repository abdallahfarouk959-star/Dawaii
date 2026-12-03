import React, { useEffect } from "react";
import { I18nManager } from "react-native";
import { StatusBar } from "expo-status-bar";
import { Stack } from "expo-router";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import {
  Cairo_400Regular,
  Cairo_600SemiBold,
  Cairo_700Bold,
  Cairo_800ExtraBold,
  useFonts as useCairoFonts,
} from "@expo-google-fonts/cairo";
import {
  Inter_400Regular,
  Inter_600SemiBold,
  Inter_700Bold,
  useFonts as useInterFonts,
} from "@expo-google-fonts/inter";
import { SafeAreaProvider } from "react-native-safe-area-context";
import { dawaiApi } from "../src/api/dawaiClient";
import { AuthProvider } from "../src/context/AuthContext";
import { MedicationsProvider } from "../src/context/MedicationsContext";
import { ThemeProvider, useTheme } from "../src/theme/ThemeContext";

if (!I18nManager.isRTL) {
  I18nManager.allowRTL(true);
  I18nManager.forceRTL(true);
}

const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      staleTime: 1000 * 60 * 10,
      gcTime: 1000 * 60 * 30,
      retry: 1,
      refetchOnWindowFocus: false,
      refetchOnReconnect: false,
    },
  },
});

function RootNavigator() {
  const { colors, isDark } = useTheme();
  return (
    <>
      <StatusBar style={isDark ? "light" : "dark"} />
      <Stack
        screenOptions={{
          headerShown: false,
          contentStyle: { backgroundColor: colors.surface },
          animation: "slide_from_left",
          animationDuration: 180,
        }}
      >
        <Stack.Screen name="index" />
        <Stack.Screen name="(auth)/welcome" />
        <Stack.Screen name="(tabs)" />
        <Stack.Screen name="drugs/[id]" />
        <Stack.Screen name="drugs/[id]/alternatives" />
        <Stack.Screen name="categories/index" />
        <Stack.Screen name="categories/[slug]" />
        <Stack.Screen name="scan-barcode" options={{ presentation: "fullScreenModal" }} />
        <Stack.Screen name="scan-rx" />
        <Stack.Screen name="chat" />
        <Stack.Screen name="privacy-security" />
        <Stack.Screen name="interactions" />
        <Stack.Screen name="add-medication" options={{ presentation: "modal" }} />
      </Stack>
    </>
  );
}

export default function RootLayout() {
  const [cairoLoaded] = useCairoFonts({
    Cairo_400Regular,
    Cairo_600SemiBold,
    Cairo_700Bold,
    Cairo_800ExtraBold,
  });
  const [interLoaded] = useInterFonts({
    Inter_400Regular,
    Inter_600SemiBold,
    Inter_700Bold,
  });

  useEffect(() => {
    I18nManager.allowRTL(true);
    I18nManager.forceRTL(true);
    // Warm the 16 drug categories in cache immediately on startup so Home & Categories open instantly
    void queryClient.prefetchQuery({
      queryKey: ["categories"],
      queryFn: () => dawaiApi.getCategories(),
    });
  }, []);

  if (!cairoLoaded || !interLoaded) {
    return null;
  }

  return (
    <SafeAreaProvider>
      <QueryClientProvider client={queryClient}>
        <ThemeProvider>
          <AuthProvider>
            <MedicationsProvider>
              <RootNavigator />
            </MedicationsProvider>
          </AuthProvider>
        </ThemeProvider>
      </QueryClientProvider>
    </SafeAreaProvider>
  );
}
