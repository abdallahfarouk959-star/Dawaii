import React, { createContext, useContext, useEffect, useMemo, useState } from "react";
import type { Session, User } from "@supabase/supabase-js";
import * as AuthSession from "expo-auth-session";
import * as SecureStore from "expo-secure-store";
import * as WebBrowser from "expo-web-browser";
import { Platform } from "react-native";
import { isSupabaseConfigured, supabase } from "../services/supabase";

WebBrowser.maybeCompleteAuthSession();

const GOOGLE_TOKEN_KEY = "dawai_google_provider_token";

interface AuthContextValue {
  user: User | null;
  session: Session | null;
  isGuest: boolean;
  isLoading: boolean;
  isSupabaseReady: boolean;
  googleProviderToken: string | null;
  displayName: string;
  signInWithEmail: (email: string, password: string) => Promise<{ error?: string }>;
  signUpWithEmail: (
    fullName: string,
    email: string,
    password: string
  ) => Promise<{ error?: string }>;
  signInWithGoogle: () => Promise<{ error?: string }>;
  continueAsGuest: () => void;
  signOut: () => Promise<void>;
}

const AuthContext = createContext<AuthContextValue>({
  user: null,
  session: null,
  isGuest: false,
  isLoading: true,
  isSupabaseReady: false,
  googleProviderToken: null,
  displayName: "زائر",
  signInWithEmail: async () => ({}),
  signUpWithEmail: async () => ({}),
  signInWithGoogle: async () => ({}),
  continueAsGuest: () => {},
  signOut: async () => {},
});

async function saveGoogleToken(token: string | null) {
  if (Platform.OS === "web") return;
  try {
    if (token) {
      await SecureStore.setItemAsync(GOOGLE_TOKEN_KEY, token);
    } else {
      await SecureStore.deleteItemAsync(GOOGLE_TOKEN_KEY);
    }
  } catch {
    // ignore
  }
}

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [session, setSession] = useState<Session | null>(null);
  const [isGuest, setIsGuest] = useState(false);
  const [isLoading, setIsLoading] = useState(true);
  const [googleProviderToken, setGoogleProviderToken] = useState<string | null>(null);

  useEffect(() => {
    let mounted = true;
    async function bootstrap() {
      if (Platform.OS !== "web") {
        try {
          const savedToken = await SecureStore.getItemAsync(GOOGLE_TOKEN_KEY);
          if (mounted && savedToken) setGoogleProviderToken(savedToken);
        } catch {
          // ignore
        }
      }

      if (!supabase) {
        if (mounted) setIsLoading(false);
        return;
      }

      const { data } = await supabase.auth.getSession();
      if (mounted) {
        setSession(data.session ?? null);
        if (data.session?.provider_token) {
          setGoogleProviderToken(data.session.provider_token);
          await saveGoogleToken(data.session.provider_token);
        }
        setIsLoading(false);
      }
    }

    bootstrap();

    if (!supabase) return;
    const { data: sub } = supabase.auth.onAuthStateChange((_event, nextSession) => {
      setSession(nextSession);
      if (nextSession?.provider_token) {
        setGoogleProviderToken(nextSession.provider_token);
        saveGoogleToken(nextSession.provider_token);
      }
      if (nextSession) {
        setIsGuest(false);
      }
    });

    return () => {
      mounted = false;
      sub.subscription.unsubscribe();
    };
  }, []);

  const signInWithEmail = async (email: string, password: string) => {
    if (!supabase) {
      return {
        error:
          "اربط مشروع Supabase أولاً في ملف mobile/.env (أو اضغط تصفح كزائر لتجربة التطبيق الآن).",
      };
    }
    const { error } = await supabase.auth.signInWithPassword({
      email: email.trim(),
      password,
    });
    if (error) return { error: error.message };
    setIsGuest(false);
    return {};
  };

  const signUpWithEmail = async (fullName: string, email: string, password: string) => {
    if (!supabase) {
      return {
        error: "اربط مشروع Supabase أولاً في ملف mobile/.env لإنشاء حساب حقيقي.",
      };
    }
    const { error } = await supabase.auth.signUp({
      email: email.trim(),
      password,
      options: { data: { full_name: fullName.trim() } },
    });
    if (error) return { error: error.message };
    setIsGuest(false);
    return {};
  };

  const signInWithGoogle = async () => {
    if (!supabase) {
      return {
        error:
          "اربط Supabase و Google OAuth في mobile/.env لتفعيل تسجيل الدخول بجوجل وتقويم جوجل، أو جرّب التطبيق الآن كزائر.",
      };
    }
    try {
      const redirectTo = AuthSession.makeRedirectUri({ scheme: "dawai", path: "auth/callback" });
      const { data, error } = await supabase.auth.signInWithOAuth({
        provider: "google",
        options: {
          redirectTo,
          skipBrowserRedirect: true,
          scopes: "https://www.googleapis.com/auth/calendar.events",
          queryParams: { access_type: "offline", prompt: "consent" },
        },
      });
      if (error || !data.url) {
        return { error: error?.message ?? "تعذر بدء تسجيل الدخول بجوجل." };
      }

      const result = await WebBrowser.openAuthSessionAsync(data.url, redirectTo);
      if (result.type === "success" && result.url) {
        const [withoutHash, hashPart = ""] = result.url.split("#");
        const queryPart = withoutHash.split("?")[1] ?? "";
        const hashParams = new URLSearchParams(hashPart);
        const queryParams = new URLSearchParams(queryPart);

        const providerToken =
          hashParams.get("provider_token") ?? queryParams.get("provider_token");
        if (providerToken) {
          setGoogleProviderToken(providerToken);
          await saveGoogleToken(providerToken);
        }

        // PKCE flow (?code=...)
        const code = queryParams.get("code") ?? hashParams.get("code");
        if (code) {
          const { data: exchanged, error: codeErr } =
            await supabase.auth.exchangeCodeForSession(code);
          if (codeErr) return { error: codeErr.message };
          if (exchanged.session?.provider_token) {
            setGoogleProviderToken(exchanged.session.provider_token);
            await saveGoogleToken(exchanged.session.provider_token);
          }
          setIsGuest(false);
          return {};
        }

        // Implicit flow (#access_token=...&refresh_token=...)
        const accessToken =
          hashParams.get("access_token") ?? queryParams.get("access_token");
        const refreshToken =
          hashParams.get("refresh_token") ?? queryParams.get("refresh_token");
        if (accessToken && refreshToken) {
          const { error: setErr } = await supabase.auth.setSession({
            access_token: accessToken,
            refresh_token: refreshToken,
          });
          if (setErr) return { error: setErr.message };
          setIsGuest(false);
          return {};
        }

        const oauthErr =
          queryParams.get("error_description") ??
          hashParams.get("error_description") ??
          queryParams.get("error") ??
          hashParams.get("error");
        if (oauthErr) return { error: oauthErr };
      }
      return { error: "تم إلغاء تسجيل الدخول بجوجل." };
    } catch {
      return { error: "حدث خطأ أثناء الاتصال بجوجل." };
    }
  };

  const continueAsGuest = () => {
    setIsGuest(true);
  };

  const signOut = async () => {
    if (supabase) {
      await supabase.auth.signOut();
    }
    setSession(null);
    setIsGuest(false);
    setGoogleProviderToken(null);
    await saveGoogleToken(null);
  };

  const displayName = useMemo(() => {
    const meta = session?.user?.user_metadata as { full_name?: string; name?: string } | undefined;
    if (meta?.full_name) return meta.full_name;
    if (meta?.name) return meta.name;
    if (session?.user?.email) return session.user.email.split("@")[0];
    return "زائر";
  }, [session]);

  const value = useMemo<AuthContextValue>(
    () => ({
      user: session?.user ?? null,
      session,
      isGuest,
      isLoading,
      isSupabaseReady: isSupabaseConfigured,
      googleProviderToken,
      displayName,
      signInWithEmail,
      signUpWithEmail,
      signInWithGoogle,
      continueAsGuest,
      signOut,
    }),
    [session, isGuest, isLoading, googleProviderToken, displayName]
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthContextValue {
  return useContext(AuthContext);
}
