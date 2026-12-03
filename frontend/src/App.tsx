import { Component, lazy, Suspense, useLayoutEffect, useState, type ReactNode } from "react";
import { BrowserRouter, Route, Routes, useLocation } from "react-router-dom";
import { LandingPage } from "./pages/LandingPage.tsx";
import { CapsuleCursor } from "./components/reactbits/CapsuleCursor";
import { ChatProvider } from "./context/ChatContext.tsx";
import { ChatWidget } from "./components/ChatWidget.tsx";
import { Footer } from "./components/Footer.tsx";
import { IntroSplash } from "./components/IntroSplash.tsx";
import { ThemeProvider } from "./context/ThemeContext.tsx";
import { PatientProvider } from "./context/PatientContext.tsx";
import { ProtectedPatientRoute } from "./components/ProtectedPatientRoute.tsx";

const SearchPage = lazy(() => import("./pages/SearchPage.tsx"));
const DrugDetailsPage = lazy(() => import("./pages/DrugDetailsPage.tsx"));
const CategoriesPage = lazy(() => import("./pages/CategoriesPage.tsx"));
const NearbyPharmaciesPage = lazy(() => import("./pages/NearbyPharmaciesPage.tsx"));
const ScanRxPage = lazy(() => import("./pages/ScanRxPage.tsx"));
const ChatPage = lazy(() => import("./pages/ChatPage.tsx"));
const AboutPage = lazy(() => import("./pages/AboutPage.tsx"));
const NotFoundPage = lazy(() => import("./pages/NotFoundPage.tsx"));
const AuthPage = lazy(() => import("./pages/AuthPage.tsx"));
const ProfilePage = lazy(() => import("./pages/ProfilePage.tsx"));
const MedicationsPage = lazy(() => import("./pages/MedicationsPage.tsx"));

function ScrollToTop() {
  const { pathname, hash } = useLocation();

  useLayoutEffect(() => {
    if (hash) {
      let id = hash.slice(1);
      try {
        id = decodeURIComponent(id);
      } catch {
        return;
      }
      let frame = 0;
      const deadline = performance.now() + 2000;
      const scroll = () => {
        const target = document.getElementById(id);
        if (target) {
          window.scrollTo({ top: Math.max(0, window.scrollY + target.getBoundingClientRect().top - 80), behavior: "instant" });
        } else if (performance.now() < deadline) {
          frame = requestAnimationFrame(scroll);
        }
      };
      frame = requestAnimationFrame(scroll);
      return () => cancelAnimationFrame(frame);
    }

    window.scrollTo({ top: 0, left: 0, behavior: "instant" });
  }, [pathname, hash]);

  return null;
}

function PageLoader() {
  return (
    <div className="flex min-h-[60vh] items-center justify-center bg-base" dir="rtl" role="status" aria-live="polite">
      <p className="text-sm text-forest/85">جارٍ التحميل…</p>
    </div>
  );
}

class RouteErrorBoundary extends Component<{ children: ReactNode }, { hasError: boolean }> {
  state = { hasError: false };

  static getDerivedStateFromError() {
    return { hasError: true };
  }

  render() {
    if (this.state.hasError) {
      return (
        <main className="mx-auto min-h-[60vh] max-w-3xl px-6 py-16 text-pine" dir="rtl" role="alert">
          <h1 className="text-2xl font-bold">تعذر تحميل الصفحة</h1>
          <p className="text-sm leading-7">تحقق من اتصالك بالإنترنت ثم أعد تحميل الصفحة للمحاولة مرة أخرى.</p>
          <button type="button" onClick={() => window.location.reload()} className="min-h-11 rounded-xl bg-pine px-5 py-3 text-sm text-base">إعادة تحميل الصفحة</button>
          <a href="/" className="ms-4 inline-flex min-h-11 items-center text-sm underline">الصفحة الرئيسية</a>
        </main>
      );
    }
    return this.props.children;
  }
}

function RecoverableRoutes({ children }: { children: ReactNode }) {
  const { pathname } = useLocation();
  return <RouteErrorBoundary key={pathname}>{children}</RouteErrorBoundary>;
}

export default function App() {
  const [appVisible, setAppVisible] = useState(false);

  return (
    <ThemeProvider>
      <IntroSplash onExitStart={() => setAppVisible(true)} />
      <div
        className={`transition-opacity duration-[400ms] ${appVisible ? "visible opacity-100" : "invisible opacity-0"}`}
        aria-hidden={!appVisible}
      >
        <BrowserRouter>
          <PatientProvider>
            <ScrollToTop />
            <ChatProvider>
              <CapsuleCursor />
              <RecoverableRoutes>
                <Suspense fallback={<PageLoader />}>
                  <Routes>
                    <Route path="/" element={<LandingPage />} />
                    <Route path="/search" element={<SearchPage />} />
                    <Route path="/categories" element={<CategoriesPage />} />
                    <Route path="/pharmacies" element={<NearbyPharmaciesPage />} />
                    <Route path="/drugs/:drug_id" element={<DrugDetailsPage />} />
                    <Route path="/scan-rx" element={<ScanRxPage />} />
                    <Route path="/chat" element={<ChatPage />} />
                    <Route path="/about" element={<AboutPage />} />
                    <Route path="/auth" element={<AuthPage />} />
                    <Route path="/profile" element={<ProtectedPatientRoute><ProfilePage /></ProtectedPatientRoute>} />
                    <Route path="/medications" element={<ProtectedPatientRoute><MedicationsPage /></ProtectedPatientRoute>} />
                    <Route path="*" element={<NotFoundPage />} />
                  </Routes>
                </Suspense>
              </RecoverableRoutes>
              <Footer />
              <ChatWidget />
            </ChatProvider>
          </PatientProvider>
        </BrowserRouter>
      </div>
    </ThemeProvider>
  );
}
