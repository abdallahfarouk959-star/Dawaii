import { lazy, Suspense, useLayoutEffect } from "react";
import { BrowserRouter, Route, Routes, useLocation } from "react-router-dom";
import { LandingPage } from "./pages/LandingPage.tsx";
import { CapsuleCursor } from "./components/reactbits/CapsuleCursor";
import { ChatProvider } from "./context/ChatContext.tsx";
import { ChatWidget } from "./components/ChatWidget.tsx";

const SearchPage = lazy(() => import("./pages/SearchPage.tsx"));
const DrugDetailsPage = lazy(() => import("./pages/DrugDetailsPage.tsx"));
const CategoriesPage = lazy(() => import("./pages/CategoriesPage.tsx"));
const NearbyPharmaciesPage = lazy(() => import("./pages/NearbyPharmaciesPage.tsx"));
const ScanRxPage = lazy(() => import("./pages/ScanRxPage.tsx"));
const ChatPage = lazy(() => import("./pages/ChatPage.tsx"));
const AboutPage = lazy(() => import("./pages/AboutPage.tsx"));

function ScrollToTop() {
  const { pathname, hash } = useLocation();

  useLayoutEffect(() => {
    if (hash) return;

    window.scrollTo({ top: 0, left: 0, behavior: "instant" });
  }, [pathname, hash]);

  return null;
}

function PageLoader() {
  return (
    <div className="flex min-h-[60vh] items-center justify-center bg-base" dir="rtl">
      <p className="text-sm text-forest/85">جارٍ التحميل…</p>
    </div>
  );
}

export default function App() {
  return (
    <BrowserRouter>
      <ScrollToTop />
      <ChatProvider>
        <CapsuleCursor />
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
          </Routes>
        </Suspense>
        <ChatWidget />
      </ChatProvider>
    </BrowserRouter>
  );
}
