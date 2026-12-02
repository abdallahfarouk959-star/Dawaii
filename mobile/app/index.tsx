import React, { useEffect, useRef } from "react";
import { Animated, Easing, StyleSheet, Text, View } from "react-native";
import { useRouter } from "expo-router";
import { DawaiLogoMark } from "../src/components/DawaiLogoMark";
import { useAuth } from "../src/context/AuthContext";
import { useTheme } from "../src/theme/ThemeContext";
import { FONTS } from "../src/theme/tokens";

export default function SplashScreen() {
  const router = useRouter();
  const { colors, isDark } = useTheme();
  const { user, isGuest, isLoading } = useAuth();

  const scaleAnim = useRef(new Animated.Value(0.82)).current;
  const opacityAnim = useRef(new Animated.Value(0)).current;
  const glowScale = useRef(new Animated.Value(0.5)).current;
  const glowOpacity = useRef(new Animated.Value(0.55)).current;
  const taglineOpacity = useRef(new Animated.Value(0)).current;

  useEffect(() => {
    Animated.parallel([
      Animated.timing(opacityAnim, {
        toValue: 1,
        duration: 650,
        easing: Easing.out(Easing.cubic),
        useNativeDriver: true,
      }),
      Animated.spring(scaleAnim, {
        toValue: 1,
        friction: 6,
        tension: 48,
        useNativeDriver: true,
      }),
      Animated.timing(glowScale, {
        toValue: 1.5,
        duration: 1400,
        easing: Easing.out(Easing.quad),
        useNativeDriver: true,
      }),
      Animated.timing(glowOpacity, {
        toValue: 0,
        duration: 1400,
        easing: Easing.out(Easing.quad),
        useNativeDriver: true,
      }),
      Animated.sequence([
        Animated.delay(550),
        Animated.timing(taglineOpacity, {
          toValue: 1,
          duration: 500,
          useNativeDriver: true,
        }),
      ]),
    ]).start();
  }, [glowOpacity, glowScale, opacityAnim, scaleAnim, taglineOpacity]);

  useEffect(() => {
    if (isLoading) return;
    const timer = setTimeout(() => {
      if (user || isGuest) {
        router.replace("/(tabs)/home");
      } else {
        router.replace("/(auth)/welcome");
      }
    }, 1850);
    return () => clearTimeout(timer);
  }, [isGuest, isLoading, router, user]);

  return (
    <View style={[styles.container, { backgroundColor: colors.surface }]}>
      <Animated.View
        style={[
          styles.glow,
          {
            backgroundColor: colors.sageAccent,
            opacity: glowOpacity,
            transform: [{ scale: glowScale }],
          },
        ]}
      />
      <Animated.View
        style={[
          styles.center,
          {
            opacity: opacityAnim,
            transform: [{ scale: scaleAnim }],
          },
        ]}
      >
        <DawaiLogoMark size={92} dark={isDark} showWordmark wordmarkSize={42} />
      </Animated.View>

      <Animated.Text
        style={[
          styles.tagline,
          { color: colors.onSurfaceVariant, opacity: taglineOpacity },
        ]}
      >
        دليلك الآمن للدواء والبدائل في مصر
      </Animated.Text>
    </View>
  );
}

const styles = StyleSheet.create({
  container: {
    flex: 1,
    alignItems: "center",
    justifyContent: "center",
    paddingHorizontal: 24,
  },
  glow: {
    position: "absolute",
    width: 240,
    height: 240,
    borderRadius: 120,
  },
  center: {
    alignItems: "center",
    justifyContent: "center",
  },
  tagline: {
    position: "absolute",
    bottom: 56,
    fontFamily: FONTS.arSemiBold,
    fontSize: 15,
    textAlign: "center",
  },
});
