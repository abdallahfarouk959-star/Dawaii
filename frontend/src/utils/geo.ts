export interface GeoPoint {
  lat: number;
  lng: number;
}

const EARTH_RADIUS_KM = 6371.0088;

export function haversineDistanceKm(from: GeoPoint, to: GeoPoint): number {
  const radians = Math.PI / 180;
  const latitudeDelta = (to.lat - from.lat) * radians;
  const longitudeDelta = (to.lng - from.lng) * radians;
  const fromLatitude = from.lat * radians;
  const toLatitude = to.lat * radians;
  const haversine =
    Math.sin(latitudeDelta / 2) ** 2 +
    Math.cos(fromLatitude) * Math.cos(toLatitude) * Math.sin(longitudeDelta / 2) ** 2;

  return 2 * EARTH_RADIUS_KM * Math.asin(Math.sqrt(Math.min(1, haversine)));
}

export function sortPharmaciesByDistance<T extends GeoPoint>(
  pharmacies: readonly T[],
  reference: GeoPoint,
): Array<T & { distanceKm: number }> {
  return pharmacies
    .map((pharmacy) => ({ ...pharmacy, distanceKm: haversineDistanceKm(reference, pharmacy) }))
    .sort((first, second) => first.distanceKm - second.distanceKm);
}
