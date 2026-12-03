import React, { useEffect, useRef } from "react";
import { Animated, Easing, Pressable, StyleSheet, Text, View } from "react-native";
import { useRouter } from "expo-router";
import Svg, { Circle, Path, Rect } from "react-native-svg";
import { useTheme } from "../theme/ThemeContext";
import { FONTS, RADII } from "../theme/tokens";

interface AvatarProps {
  size?: number;
}

/**
 * Friendly Dawai AI Pharmacist Mascot Avatar (telecom-style floating assistant character).
 */
export function DawaiMascotAvatar({ size = 46 }: AvatarProps) {
  return (
    <Svg width={size} height={size} viewBox="0 0 64 64">
      {/* Soft sage background circle */}
      <Circle cx="32" cy="32" r="31" fill="#1E4635" />
      <Circle cx="32" cy="32" r="28" fill="#2A5C45" />

      {/* Top antenna / medical leaf spark */}
      <Path d="M32 7V13" stroke="#A7F3D0" strokeWidth="2.6" strokeLinecap="round" />
      <Circle cx="32" cy="6.5" r="3" fill="#6EE7B7" />

      {/* Character Head / Pharmacist Cap Shell */}
      <Rect x="14" y="14" width="36" height="30" rx="14" fill="#FFFFFF" />

      {/* Tiny green medical cross on forehead */}
      <Rect x="30.6" y="16.5" width="2.8" height="6.4" rx="1" fill="#1E4635" />
      <Rect x="28.8" y="18.3" width="6.4" height="2.8" rx="1" fill="#1E4635" />

      {/* Friendly Face Visor */}
      <Rect x="19" y="24.5" width="26" height="14.5" rx="7.2" fill="#16281E" />

      {/* Expressive Happy Glowing Eyes */}
      <Circle cx="26.5" cy="30.5" r="2.6" fill="#6EE7B7" />
      <Circle cx="37.5" cy="30.5" r="2.6" fill="#6EE7B7" />
      {/* Eye sparkles */}
      <Circle cx="27.3" cy="29.7" r="0.9" fill="#FFFFFF" />
      <Circle cx="38.3" cy="29.7" r="0.9" fill="#FFFFFF" />

      {/* Warm friendly smile */}
      <Path
        d="M28.5 34.8C29.8 36.4 34.2 36.4 35.5 34.8"
        stroke="#A7F3D0"
        strokeWidth="2"
        strokeLinecap="round"
        fill="none"
      />

      {/* Side ear headphones / headset */}
      <Rect x="10.5" y="25" width="4" height="10" rx="2" fill="#8CA893" />
      <Rect x="49.5" y="25" width="4" height="10" rx="2" fill="#8CA893" />

      {/* Pharmacist Coat Shoulders + Collar */}
      <Path
        d="M17 56C17 48.5 23.5 45.5 32 45.5C40.5 45.5 47 48.5 47 56V60H17V56Z"
        fill="#FFFFFF"
      />
      {/* Pine green coat lapel */}
      <Path d="M27 45.8L32 52.5L37 45.8" stroke="#1E4635" strokeWidth="2.4" fill="none" strokeLinejoin="round" />
      <Circle cx="32" cy="54.5" r="2" fill="#2E7D52" />
    </Svg>
  );
}

interface FloatingProps {
  bottomOffset: number;
}

export const AskDawaiFloatingMascot = React.memo(function AskDawaiFloatingMascot({
  bottomOffset,
}: FloatingProps) {
  const router = useRouter();
  const { isDark } = useTheme();

  const floatAnim = useRef(new Animated.Value(0)).current;
  const pulseScale = useRef(new Animated.Value(1)).current;
  const pulseOpacity = useRef(new Animated.Value(0.45)).current;

  useEffect(() => {
    const floatLoop = Animated.loop(
      Animated.sequence([
        Animated.timing(floatAnim, {
          toValue: -4,
          duration: 1600,
          easing: Easing.inOut(Easing.sin),
          useNativeDriver: true,
        }),
        Animated.timing(floatAnim, {
          toValue: 0,
          duration: 1600,
          easing: Easing.inOut(Easing.sin),
          useNativeDriver: true,
        }),
      ])
    );

    const pulseLoop = Animated.loop(
      Animated.parallel([
        Animated.sequence([
          Animated.timing(pulseScale, {
            toValue: 1.24,
            duration: 1800,
            easing: Easing.out(Easing.quad),
            useNativeDriver: true,
          }),
          Animated.timing(pulseScale, {
            toValue: 1,
            duration: 0,
            useNativeDriver: true,
          }),
        ]),
        Animated.sequence([
          Animated.timing(pulseOpacity, {
            toValue: 0,
            duration: 1800,
            easing: Easing.out(Easing.quad),
            useNativeDriver: true,
          }),
          Animated.timing(pulseOpacity, {
            toValue: 0.45,
            duration: 0,
            useNativeDriver: true,
          }),
        ]),
      ])
    );

    floatLoop.start();
    pulseLoop.start();
    return () => {
      floatLoop.stop();
      pulseLoop.stop();
    };
  }, [floatAnim, pulseOpacity, pulseScale]);

  return (
    <Animated.View
      pointerEvents="box-none"
      style={[
        styles.wrapper,
        {
          bottom: bottomOffset,
          transform: [{ translateY: floatAnim }],
        },
      ]}
    >
      <Pressable
        onPress={() => router.push("/chat")}
        accessibilityRole="button"
        accessibilityLabel="اسأل دوائي - المساعد الذكي"
        style={({ pressed }) => [
          styles.pill,
          {
            backgroundColor: isDark ? "#234636" : "#1E4635",
            borderColor: isDark ? "#6EE7B7" : "#8CA893",
            opacity: pressed ? 0.92 : 1,
            transform: [{ scale: pressed ? 0.96 : 1 }],
          },
        ]}
      >
        <View style={styles.avatarContainer}>
          <Animated.View
            style={[
              styles.pulseRing,
              {
                opacity: pulseOpacity,
                transform: [{ scale: pulseScale }],
              },
            ]}
          />
          <DawaiMascotAvatar size={46} />
          <View style={styles.onlineDot} />
        </View>

        <View style={styles.labelCol}>
          <Text
            style={styles.labelTitle}
            numberOfLines={1}
            textBreakStrategy="simple"
          >
            {"اسأل\u00A0دوائي"}
          </Text>
          <Text
            style={styles.labelSub}
            numberOfLines={1}
            textBreakStrategy="simple"
          >
            {"مساعدك\u00A0الذكي"}
          </Text>
        </View>
      </Pressable>
    </Animated.View>
  );
});

const styles = StyleSheet.create({
  wrapper: {
    position: "absolute",
    end: 16,
    zIndex: 50,
  },
  pill: {
    flexDirection: "row",
    alignItems: "center",
    gap: 10,
    paddingVertical: 6,
    paddingStart: 6,
    paddingEnd: 16,
    borderRadius: RADII.full,
    borderWidth: 1.5,
    shadowColor: "#0D1F16",
    shadowOffset: { width: 0, height: 6 },
    shadowOpacity: 0.28,
    shadowRadius: 12,
    elevation: 10,
  },
  avatarContainer: {
    width: 46,
    height: 46,
    alignItems: "center",
    justifyContent: "center",
  },
  pulseRing: {
    position: "absolute",
    width: 46,
    height: 46,
    borderRadius: 23,
    backgroundColor: "#6EE7B7",
  },
  onlineDot: {
    position: "absolute",
    bottom: 1,
    end: 1,
    width: 12,
    height: 12,
    borderRadius: 6,
    backgroundColor: "#22C55E",
    borderWidth: 2,
    borderColor: "#1E4635",
  },
  labelCol: {
    alignItems: "flex-start",
    justifyContent: "center",
  },
  labelTitle: {
    fontFamily: FONTS.arExtraBold,
    fontSize: 13.5,
    lineHeight: 19,
    color: "#FFFFFF",
    includeFontPadding: false,
  },
  labelSub: {
    fontFamily: FONTS.arRegular,
    fontSize: 10.5,
    lineHeight: 15,
    color: "#C6E7D4",
    includeFontPadding: false,
  },
});
