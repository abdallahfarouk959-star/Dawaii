import { lazy, Suspense, useCallback, useEffect, useState } from "react";
import { BrowserRouter, Route, Routes } from "react-router-dom";
import { LandingPage } from "./pages/LandingPage.tsx";
import { CapsuleCursor } from "./components/reactbits/CapsuleCursor";

const SearchPage = lazy(() => import("./pages/SearchPage.tsx"));
const DrugDetailsPage = lazy(() => import("./pages/DrugDetailsPage.tsx"));
const ScanRxPage = lazy(() => import("./pages/ScanRxPage.tsx"));

function readPharmacistPreference(): boolean {
  try {
    return window.localStorage.getItem("dawai-pharmacist-view") === "true";
  } catch {
    return false;
  }
}

function PageLoader() {
  return (
    <div className="flex min-h-[60vh] items-center justify-center bg-base" dir="rtl">
      <p className="text-sm text-forest/85">جارٍ التحميل…</p>
    </div>
  );
}

export default function App() {
  const [pharmacistMode, setPharmacistMode] = useState(false);

  useEffect(() => setPharmacistMode(readPharmacistPreference()), []);

  const updatePharmacistMode = useCallback((enabled: boolean) => {
    setPharmacistMode(enabled);
    try {
      window.localStorage.setItem("dawai-pharmacist-view", String(enabled));
    } catch {
      /* storage optional */
    }
  }, []);

  return (
    <BrowserRouter>
      <CapsuleCursor />
      <Suspense fallback={<PageLoader />}>
        <Routes>
          <Route
            path="/"
            element={
              <LandingPage
                pharmacistMode={pharmacistMode}
                onPharmacistModeChange={updatePharmacistMode}
              />
            }
          />
          <Route
            path="/search"
            element={
              <SearchPage
                pharmacistMode={pharmacistMode}
                onPharmacistModeChange={updatePharmacistMode}
              />
            }
          />
          <Route
            path="/drugs/:product_id"
            element={
              <DrugDetailsPage
                pharmacistMode={pharmacistMode}
                onPharmacistModeChange={updatePharmacistMode}
              />
            }
          />
          <Route
            path="/scan-rx"
            element={
              <ScanRxPage
                pharmacistMode={pharmacistMode}
                onPharmacistModeChange={updatePharmacistMode}
              />
            }
          />
        </Routes>
      </Suspense>
    </BrowserRouter>
  );
}
