import React, { useMemo, useState } from "react";
import {
  ActivityIndicator,
  FlatList,
  Linking,
  Pressable,
  ScrollView,
  StyleSheet,
  Text,
  TextInput,
  View,
} from "react-native";
import * as Location from "expo-location";
import { useQuery } from "@tanstack/react-query";
import { SafeAreaView } from "react-native-safe-area-context";
import { WebView } from "react-native-webview";
import {
  Clock,
  LocateFixed,
  Map as MapIcon,
  MapPin,
  Navigation,
  Phone,
  Search,
  Truck,
} from "lucide-react-native";
import { dawaiApi } from "../../src/api/dawaiClient";
import type { Pharmacy } from "../../src/api/types";
import { useTheme } from "../../src/theme/ThemeContext";
import { FONTS, RADII, SPACING } from "../../src/theme/tokens";
import { formatDistanceAr } from "../../src/utils/drugDisplay";

const QUICK_CITIES = [
  { name: "أسوان", lat: 24.0889, lon: 32.8998 },
  { name: "وسط البلد", lat: 30.0444, lon: 31.2357 },
  { name: "المعادي", lat: 29.9602, lon: 31.2569 },
  { name: "مدينة نصر", lat: 30.0511, lon: 31.3656 },
  { name: "الإسكندرية", lat: 31.2001, lon: 29.9187 },
];

export default function NearbyPharmaciesScreen() {
  const { colors } = useTheme();
  const [coords, setCoords] = useState({ lat: 24.0889, lon: 32.8998, label: "أسوان" });
  const [only24, setOnly24] = useState(false);
  const [onlyDelivery, setOnlyDelivery] = useState(false);
  const [showMap, setShowMap] = useState(false);
  const [areaQuery, setAreaQuery] = useState("");
  const [locating, setLocating] = useState(false);

  const { data, isLoading, error } = useQuery({
    queryKey: ["nearby-pharmacies", coords.lat, coords.lon, only24, onlyDelivery],
    queryFn: () =>
      dawaiApi.getNearbyPharmacies({
        lat: coords.lat,
        lon: coords.lon,
        radius: 3000,
        limit: 30,
        only_24_hours: only24,
        only_delivery: onlyDelivery,
      }),
  });

  const handleUseGps = async () => {
    setLocating(true);
    try {
      const { status } = await Location.requestForegroundPermissionsAsync();
      if (status !== "granted") {
        setLocating(false);
        return;
      }
      const pos = await Location.getCurrentPositionAsync({});
      setCoords({
        lat: pos.coords.latitude,
        lon: pos.coords.longitude,
        label: "موقعي الحالي",
      });
    } catch {
      // ignore
    } finally {
      setLocating(false);
    }
  };

  const handleAreaSearch = async () => {
    if (areaQuery.trim().length < 2) return;
    try {
      const areas = await dawaiApi.searchPharmacyAreas(areaQuery.trim());
      if (areas.length > 0) {
        setCoords({
          lat: areas[0].lat,
          lon: areas[0].lon,
          label: areas[0].display_name.split("،")[0],
        });
      }
    } catch {
      // ignore
    }
  };

  const mapHtml = useMemo(() => {
    const markers = (data?.items ?? [])
      .slice(0, 25)
      .map(
        (p) =>
          `L.marker([${p.lat},${p.lon}]).addTo(map).bindPopup(${JSON.stringify(
            `<b>${p.name}</b><br/>${formatDistanceAr(p.distance_m)}`
          )});`
      )
      .join("\n");
    return `<!DOCTYPE html><html><head><meta name="viewport" content="width=device-width,initial-scale=1"/>
<link rel="stylesheet" href="https://unpkg.com/leaflet@1.9.4/dist/leaflet.css"/>
<script src="https://unpkg.com/leaflet@1.9.4/dist/leaflet.js"></script>
<style>html,body,#map{height:100%;margin:0;padding:0}</style></head>
<body><div id="map"></div><script>
const map=L.map('map').setView([${coords.lat},${coords.lon}],14);
L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png',{attribution:'© OSM'}).addTo(map);
L.circleMarker([${coords.lat},${coords.lon}],{radius:8,color:'#2F4D3C',fillColor:'#8CA893',fillOpacity:0.9}).addTo(map);
${markers}
</script></body></html>`;
  }, [coords.lat, coords.lon, data?.items]);

  const renderPharmacy = ({ item }: { item: Pharmacy }) => (
    <View style={[styles.card, { backgroundColor: colors.card, borderColor: colors.outline }]}>
      <View style={styles.cardTop}>
        <View style={{ flex: 1 }}>
          <Text style={[styles.pName, { color: colors.onSurface }]}>{item.name}</Text>
          {item.address ? (
            <Text style={[styles.pAddr, { color: colors.onSurfaceVariant }]} numberOfLines={2}>
              {item.address}
            </Text>
          ) : null}
        </View>
        <View style={[styles.distBadge, { backgroundColor: colors.surfaceLow }]}>
          <Text style={[styles.distText, { color: colors.primary }]}>
            {formatDistanceAr(item.distance_m)}
          </Text>
        </View>
      </View>

      <View style={styles.tagsRow}>
        {item.is_24_7 ? (
          <View style={[styles.tag, { backgroundColor: colors.emeraldTint }]}>
            <Clock size={12} color={colors.emerald} />
            <Text style={[styles.tagText, { color: colors.emerald }]}>مفتوح 24/7</Text>
          </View>
        ) : item.opening_hours ? (
          <View style={[styles.tag, { backgroundColor: colors.surfaceLow }]}>
            <Clock size={12} color={colors.onSurfaceVariant} />
            <Text style={[styles.tagText, { color: colors.onSurfaceVariant }]}>
              {item.opening_hours}
            </Text>
          </View>
        ) : null}
        {item.has_delivery ? (
          <View style={[styles.tag, { backgroundColor: colors.surfaceLow }]}>
            <Truck size={12} color={colors.primary} />
            <Text style={[styles.tagText, { color: colors.primary }]}>خدمة توصيل</Text>
          </View>
        ) : null}
      </View>

      <View style={styles.cardActions}>
        <Pressable
          onPress={() => Linking.openURL(item.navigation_url)}
          style={[styles.navBtn, { backgroundColor: colors.primary, flex: 1 }]}
        >
          <Navigation size={15} color={colors.onPrimary} />
          <Text style={[styles.navBtnText, { color: colors.onPrimary }]}>الاتجاهات</Text>
        </Pressable>
        {item.phone ? (
          <Pressable
            onPress={() => Linking.openURL(`tel:${item.phone}`)}
            style={[
              styles.callBtn,
              { backgroundColor: colors.surfaceLow, borderColor: colors.outline },
            ]}
          >
            <Phone size={15} color={colors.primary} />
            <Text style={[styles.callBtnText, { color: colors.primary }]}>اتصال</Text>
          </Pressable>
        ) : null}
      </View>
    </View>
  );

  return (
    <SafeAreaView style={[styles.safe, { backgroundColor: colors.surface }]} edges={["top"]}>
      <View style={styles.top}>
        <View style={styles.headerRow}>
          <View>
            <Text style={[styles.title, { color: colors.onSurface }]}>أقرب صيدلية</Text>
            <Text style={[styles.sub, { color: colors.onSurfaceVariant }]}>
              المنطقة: {coords.label} ({data?.total ?? 0} صيدلية)
            </Text>
          </View>
          <View style={{ flexDirection: "row", gap: 8 }}>
            <Pressable
              onPress={handleUseGps}
              style={[styles.iconBtn, { backgroundColor: colors.card, borderColor: colors.outline }]}
            >
              {locating ? (
                <ActivityIndicator size="small" color={colors.primary} />
              ) : (
                <LocateFixed size={19} color={colors.primary} />
              )}
            </Pressable>
            <Pressable
              onPress={() => setShowMap((v) => !v)}
              style={[
                styles.iconBtn,
                {
                  backgroundColor: showMap ? colors.primary : colors.card,
                  borderColor: colors.outline,
                },
              ]}
            >
              <MapIcon size={19} color={showMap ? colors.onPrimary : colors.primary} />
            </Pressable>
          </View>
        </View>

        <View
          style={[
            styles.searchBar,
            { backgroundColor: colors.card, borderColor: colors.outline },
          ]}
        >
          <Search size={18} color={colors.onSurfaceVariant} />
          <TextInput
            value={areaQuery}
            onChangeText={setAreaQuery}
            onSubmitEditing={handleAreaSearch}
            placeholder="ابحث بالمنطقة (المعادي، أسوان، الزمالك...)"
            placeholderTextColor={colors.onSurfaceVariant}
            returnKeyType="search"
            style={[styles.input, { color: colors.onSurface }]}
          />
        </View>

        <ScrollView
          horizontal
          showsHorizontalScrollIndicator={false}
          contentContainerStyle={styles.chipsRow}
        >
          <Pressable
            onPress={() => setOnly24((v) => !v)}
            style={[
              styles.chip,
              {
                backgroundColor: only24 ? colors.primary : colors.card,
                borderColor: only24 ? colors.primary : colors.outline,
              },
            ]}
          >
            <Text style={[styles.chipText, { color: only24 ? colors.onPrimary : colors.onSurface }]}>
              مفتوح 24 ساعة
            </Text>
          </Pressable>
          <Pressable
            onPress={() => setOnlyDelivery((v) => !v)}
            style={[
              styles.chip,
              {
                backgroundColor: onlyDelivery ? colors.primary : colors.card,
                borderColor: onlyDelivery ? colors.primary : colors.outline,
              },
            ]}
          >
            <Text
              style={[
                styles.chipText,
                { color: onlyDelivery ? colors.onPrimary : colors.onSurface },
              ]}
            >
              خدمة توصيل
            </Text>
          </Pressable>
          {QUICK_CITIES.map((c) => (
            <Pressable
              key={c.name}
              onPress={() => setCoords({ lat: c.lat, lon: c.lon, label: c.name })}
              style={[
                styles.chip,
                {
                  backgroundColor: coords.label === c.name ? colors.surfaceLow : colors.card,
                  borderColor: coords.label === c.name ? colors.primary : colors.outline,
                },
              ]}
            >
              <Text style={[styles.chipText, { color: colors.primary }]}>{c.name}</Text>
            </Pressable>
          ))}
        </ScrollView>
      </View>

      {showMap ? (
        <View style={styles.mapWrap}>
          <WebView source={{ html: mapHtml }} style={{ flex: 1 }} />
        </View>
      ) : null}

      {isLoading ? (
        <View style={styles.center}>
          <ActivityIndicator size="large" color={colors.primary} />
          <Text style={[styles.sub, { color: colors.onSurfaceVariant }]}>
            جاري تحميل الصيدليات القريبة...
          </Text>
        </View>
      ) : error ? (
        <View style={styles.center}>
          <MapPin size={36} color={colors.amber} />
          <Text style={[styles.sub, { color: colors.onSurfaceVariant, textAlign: "center" }]}>
            تعذر تحميل الصيدليات مؤقتاً — جرّب منطقة أسوان أو حاول مجدداً.
          </Text>
        </View>
      ) : (
        <FlatList
          data={data?.items ?? []}
          keyExtractor={(item) => item.id}
          renderItem={renderPharmacy}
          contentContainerStyle={styles.list}
          ItemSeparatorComponent={() => <View style={{ height: SPACING.md }} />}
        />
      )}
    </SafeAreaView>
  );
}

const styles = StyleSheet.create({
  safe: { flex: 1 },
  top: { paddingHorizontal: SPACING.xxl, paddingTop: SPACING.md, gap: SPACING.sm },
  headerRow: { flexDirection: "row", alignItems: "center", justifyContent: "space-between" },
  title: { fontFamily: FONTS.arExtraBold, fontSize: 22, textAlign: "left" },
  sub: { fontFamily: FONTS.arRegular, fontSize: 12, textAlign: "left" },
  iconBtn: {
    width: 42,
    height: 42,
    borderRadius: 21,
    borderWidth: 1,
    alignItems: "center",
    justifyContent: "center",
  },
  searchBar: {
    flexDirection: "row",
    alignItems: "center",
    gap: SPACING.sm,
    borderWidth: 1,
    borderRadius: RADII.full,
    paddingHorizontal: SPACING.md,
    minHeight: 48,
  },
  input: { flex: 1, fontFamily: FONTS.arRegular, fontSize: 14, textAlign: "right" },
  chipsRow: { gap: SPACING.sm, paddingVertical: 4 },
  chip: {
    borderWidth: 1,
    borderRadius: RADII.full,
    paddingHorizontal: 13,
    paddingVertical: 7,
  },
  chipText: { fontFamily: FONTS.arSemiBold, fontSize: 12 },
  mapWrap: {
    height: 210,
    marginHorizontal: SPACING.xxl,
    marginVertical: SPACING.sm,
    borderRadius: RADII.card,
    overflow: "hidden",
  },
  center: { flex: 1, alignItems: "center", justifyContent: "center", padding: 32, gap: 10 },
  list: { paddingHorizontal: SPACING.xxl, paddingTop: SPACING.sm, paddingBottom: 32 },
  card: {
    borderWidth: 1,
    borderRadius: RADII.card,
    padding: SPACING.lg,
    gap: SPACING.sm,
  },
  cardTop: { flexDirection: "row", alignItems: "flex-start", gap: SPACING.sm },
  pName: { fontFamily: FONTS.arBold, fontSize: 16, textAlign: "left" },
  pAddr: { fontFamily: FONTS.arRegular, fontSize: 12, lineHeight: 19, textAlign: "left" },
  distBadge: { paddingHorizontal: 10, paddingVertical: 4, borderRadius: RADII.full },
  distText: { fontFamily: FONTS.arBold, fontSize: 12 },
  tagsRow: { flexDirection: "row", flexWrap: "wrap", gap: 6 },
  tag: {
    flexDirection: "row",
    alignItems: "center",
    gap: 4,
    paddingHorizontal: 9,
    paddingVertical: 4,
    borderRadius: RADII.full,
  },
  tagText: { fontFamily: FONTS.arSemiBold, fontSize: 11 },
  cardActions: { flexDirection: "row", gap: SPACING.sm, marginTop: 4 },
  navBtn: {
    flexDirection: "row",
    alignItems: "center",
    justifyContent: "center",
    gap: 6,
    minHeight: 42,
    borderRadius: RADII.input,
  },
  navBtnText: { fontFamily: FONTS.arBold, fontSize: 13 },
  callBtn: {
    flexDirection: "row",
    alignItems: "center",
    justifyContent: "center",
    gap: 6,
    paddingHorizontal: 16,
    minHeight: 42,
    borderRadius: RADII.input,
    borderWidth: 1,
  },
  callBtnText: { fontFamily: FONTS.arBold, fontSize: 13 },
});
