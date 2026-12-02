// Exact design tokens from Stitch dawai_design_system.md

export const SEMANTIC_COLORS = {
  sageAccent: "#8CA893",
  emerald: "#2E7D52",
  onEmerald: "#FFFFFF",
  emeraldTint: "#EAF1E9",
  amber: "#C97A16",
  onAmber: "#2C1600",
  amberTint: "#FFEEE1",
  coral: "#C93B3B",
  onCoral: "#FFFFFF",
  coralTint: "#FFEDEB",
} as const;

export const LIGHT_PALETTE = {
  ...SEMANTIC_COLORS,
  primary: "#2F4D3C",
  onPrimary: "#FFFFFF",
  secondary: "#3F624F",
  onSecondary: "#FFFFFF",
  surface: "#F6F7F6",
  surfaceLow: "#EAF1E9",
  card: "#FFFFFF",
  onSurface: "#16281E",
  onSurfaceVariant: "#4A6657",
  outline: "#DCE5DD",
  isDark: false,
} as const;

export const DARK_PALETTE = {
  ...SEMANTIC_COLORS,
  emeraldTint: "#1D3B2C",
  amberTint: "#3B2814",
  coralTint: "#3D1D1E",
  primary: "#8CA893",
  onPrimary: "#0D1F16",
  secondary: "#3F624F",
  onSecondary: "#FFFFFF",
  surface: "#1A2E23",
  surfaceLow: "#1F3529",
  card: "#223A2D",
  onSurface: "#F6F7F6",
  onSurfaceVariant: "#B6CCBD",
  outline: "#384B3F",
  isDark: true,
} as const;

export type AppPalette = typeof LIGHT_PALETTE | typeof DARK_PALETTE;

export const SPACING = {
  xs: 4,
  sm: 8,
  md: 12,
  lg: 16,
  xl: 20,
  xxl: 24,
  xxxl: 32,
  xxxxl: 48,
} as const;

export const RADII = {
  sm: 8,
  md: 12,
  input: 14,
  lg: 16,
  card: 20,
  full: 9999,
} as const;

export const FONTS = {
  arRegular: "Cairo_400Regular",
  arSemiBold: "Cairo_600SemiBold",
  arBold: "Cairo_700Bold",
  arExtraBold: "Cairo_800ExtraBold",
  enRegular: "Inter_400Regular",
  enSemiBold: "Inter_600SemiBold",
  enBold: "Inter_700Bold",
} as const;
