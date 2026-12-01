import { useEffect, useRef, useState } from "react";
import * as L from "leaflet";
import type { Pharmacy } from "../types/api.ts";
import "leaflet/dist/leaflet.css";
import "./PharmacyMap.css";

interface PharmacyMapProps {
  center: { lat: number; lon: number } | null;
  radius: number;
  pharmacies: Pharmacy[];
  selectedId: string | null;
  onSelect: (id: string) => void;
}

const EGYPT_CENTER: L.LatLngTuple = [26.8, 30.8];
const distanceFormatter = new Intl.NumberFormat("ar-EG", { maximumFractionDigits: 1 });

function pharmacyIcon(selected: boolean): L.DivIcon {
  return L.divIcon({
    className: `pharmacy-map-marker${selected ? " pharmacy-map-marker--selected" : ""}`,
    html: '<span class="pharmacy-map-pin" aria-hidden="true"><span>+</span></span>',
    iconSize: [34, 40],
    iconAnchor: [17, 40],
    popupAnchor: [0, -38],
  });
}

function pharmacyPopup(pharmacy: Pharmacy): HTMLElement {
  const content = document.createElement("div");
  content.className = "pharmacy-map-popup";
  content.dir = "rtl";

  const title = document.createElement("h3");
  title.textContent = pharmacy.name;
  content.append(title);

  if (pharmacy.name_en && pharmacy.name_en !== pharmacy.name) {
    const englishName = document.createElement("p");
    englishName.className = "pharmacy-map-popup__secondary";
    englishName.dir = "ltr";
    englishName.textContent = pharmacy.name_en;
    content.append(englishName);
  }

  const distance = document.createElement("p");
  distance.textContent = pharmacy.distance_m < 1000
    ? `${distanceFormatter.format(Math.round(pharmacy.distance_m))} م`
    : `${distanceFormatter.format(pharmacy.distance_m / 1000)} كم`;
  content.append(distance);

  if (pharmacy.address) {
    const address = document.createElement("p");
    address.dir = "auto";
    address.textContent = pharmacy.address;
    content.append(address);
  }

  if (pharmacy.is_24_7) {
    const hours = document.createElement("p");
    hours.textContent = "مفتوح 24 ساعة";
    content.append(hours);
  } else if (pharmacy.opening_hours) {
    const hours = document.createElement("p");
    hours.textContent = `المواعيد المسجلة: ${pharmacy.opening_hours}`;
    content.append(hours);
  }

  const directions = document.createElement("a");
  directions.href = `https://www.google.com/maps/dir/?api=1&destination=${pharmacy.lat},${pharmacy.lon}`;
  directions.target = "_blank";
  directions.rel = "noopener noreferrer";
  directions.textContent = "الاتجاهات";
  content.append(directions);

  return content;
}

export function PharmacyMap({ center, radius, pharmacies, selectedId, onSelect }: PharmacyMapProps) {
  const containerRef = useRef<HTMLDivElement | null>(null);
  const mapRef = useRef<L.Map | null>(null);
  const locationLayerRef = useRef<L.LayerGroup | null>(null);
  const pharmaciesLayerRef = useRef<L.LayerGroup | null>(null);
  const markersRef = useRef(new Map<string, L.Marker>());
  const onSelectRef = useRef(onSelect);
  const lastSelectionRef = useRef<string | null>(null);
  const [tileNotice, setTileNotice] = useState<string | null>(null);
  const latitude = center?.lat;
  const longitude = center?.lon;

  useEffect(() => {
    onSelectRef.current = onSelect;
  }, [onSelect]);

  useEffect(() => {
    const container = containerRef.current;
    if (!container) return;

    let active = true;
    let tileTimer: ReturnType<typeof setTimeout> | undefined;
    let tileFailed = false;
    const map = L.map(container, {
      center: EGYPT_CENTER,
      zoom: 6,
      minZoom: 3,
      maxZoom: 19,
      zoomControl: false,
    });
    mapRef.current = map;
    map.attributionControl.setPrefix(false);
    L.control.zoom({ position: "topleft", zoomInTitle: "تكبير الخريطة", zoomOutTitle: "تصغير الخريطة" }).addTo(map);

    const tiles = L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", {
      maxZoom: 19,
      attribution: '&copy; <a href="https://www.openstreetmap.org/copyright" target="_blank" rel="noopener noreferrer">OpenStreetMap</a>',
    });
    tiles.on("loading", () => {
      tileFailed = false;
      clearTimeout(tileTimer);
      tileTimer = setTimeout(() => {
        if (active) setTileNotice("تحميل الخريطة يستغرق وقتاً أطول من المعتاد. يمكنك استخدام قائمة الصيدليات وأزرار الاتجاهات.");
      }, 12_000);
    });
    tiles.on("tileerror", () => {
      tileFailed = true;
      if (active) setTileNotice("تعذر تحميل بعض أجزاء الخريطة. يمكنك استخدام قائمة الصيدليات وأزرار الاتجاهات.");
    });
    tiles.on("load", () => {
      clearTimeout(tileTimer);
      if (active && !tileFailed) setTileNotice(null);
    });
    tiles.addTo(map);

    locationLayerRef.current = L.layerGroup().addTo(map);
    pharmaciesLayerRef.current = L.layerGroup().addTo(map);
    const resizeObserver = typeof ResizeObserver === "undefined" ? null : new ResizeObserver(() => {
      if (active) map.invalidateSize({ pan: false });
    });
    resizeObserver?.observe(container);
    const frame = requestAnimationFrame(() => {
      if (active) map.invalidateSize({ pan: false });
    });

    return () => {
      active = false;
      clearTimeout(tileTimer);
      cancelAnimationFrame(frame);
      resizeObserver?.disconnect();
      tiles.off();
      markersRef.current.forEach((marker) => marker.off());
      markersRef.current.clear();
      map.off();
      map.remove();
      mapRef.current = null;
      locationLayerRef.current = null;
      pharmaciesLayerRef.current = null;
      lastSelectionRef.current = null;
    };
  }, []);

  useEffect(() => {
    const map = mapRef.current;
    const layer = locationLayerRef.current;
    if (!map || !layer) return;

    layer.clearLayers();
    lastSelectionRef.current = null;
    if (latitude === undefined || longitude === undefined) {
      map.setView(EGYPT_CENTER, 6, { animate: false });
      return;
    }

    const position: L.LatLngTuple = [latitude, longitude];
    const circle = L.circle(position, {
      radius,
      color: "var(--color-pine)",
      weight: 1.5,
      fillColor: "var(--color-forest)",
      fillOpacity: 0.07,
      interactive: false,
    }).addTo(layer);
    L.circleMarker(position, {
      radius: 7,
      color: "var(--color-base)",
      weight: 3,
      fillColor: "var(--color-pine)",
      fillOpacity: 1,
    }).bindTooltip("الموقع المحدد", { direction: "top" }).addTo(layer);
    map.fitBounds(circle.getBounds(), { padding: [24, 24], maxZoom: 15, animate: false });
  }, [latitude, longitude, radius]);

  useEffect(() => {
    const layer = pharmaciesLayerRef.current;
    if (!layer) return;

    markersRef.current.forEach((marker) => marker.off());
    layer.clearLayers();
    markersRef.current.clear();
    for (const pharmacy of pharmacies) {
      if (!Number.isFinite(pharmacy.lat) || !Number.isFinite(pharmacy.lon)) continue;
      const marker = L.marker([pharmacy.lat, pharmacy.lon], {
        icon: pharmacyIcon(false),
        title: pharmacy.name,
        keyboard: true,
        riseOnHover: true,
      }).bindPopup(pharmacyPopup(pharmacy), { maxWidth: 280, minWidth: 180, autoPan: false });
      marker.on("click", () => onSelectRef.current(pharmacy.id));
      marker.on("popupopen", () => {
        const closeButton = marker.getPopup()?.getElement()?.querySelector(".leaflet-popup-close-button");
        closeButton?.setAttribute("aria-label", "إغلاق تفاصيل الصيدلية");
        closeButton?.setAttribute("title", "إغلاق تفاصيل الصيدلية");
      });
      marker.addTo(layer);
      markersRef.current.set(pharmacy.id, marker);
    }
  }, [pharmacies]);

  useEffect(() => {
    const map = mapRef.current;
    if (!map) return;

    markersRef.current.forEach((marker, id) => {
      marker.setIcon(pharmacyIcon(id === selectedId));
      marker.setZIndexOffset(id === selectedId ? 1000 : 0);
    });
    if (selectedId === null) {
      map.closePopup();
      lastSelectionRef.current = null;
      return;
    }

    const marker = markersRef.current.get(selectedId);
    if (!marker) return;
    const position = marker.getLatLng();
    const selectionKey = `${selectedId}:${position.lat}:${position.lng}`;
    if (lastSelectionRef.current !== selectionKey) {
      const reducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
      map.flyTo(position, Math.max(map.getZoom(), 15), { duration: 0.7, animate: !reducedMotion });
      lastSelectionRef.current = selectionKey;
    }
    marker.openPopup();
  }, [pharmacies, selectedId]);

  return (
    <div className="pharmacy-map-frame" data-lenis-prevent>
      <div ref={containerRef} className="pharmacy-map-canvas" role="region" aria-label="خريطة الصيدليات القريبة" dir="ltr" />
      {tileNotice && <p className="pharmacy-map-notice" role="status" dir="rtl">{tileNotice}</p>}
    </div>
  );
}
