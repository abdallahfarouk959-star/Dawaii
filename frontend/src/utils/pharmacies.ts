import type { Pharmacy } from "../types/api.ts";

export interface MapPharmacy extends Pharmacy {
  lng: number;
  distanceKm: number;
  hasDelivery?: boolean;
}

/** Adapt backend-ranked results to the map's display fields without merging or reranking. */
export function toMapPharmacies(pharmacies: readonly Pharmacy[]): MapPharmacy[] {
  return pharmacies.map((pharmacy) => ({
    ...pharmacy,
    lng: pharmacy.lon,
    distanceKm: pharmacy.distance_m / 1000,
    hasDelivery: pharmacy.has_delivery ?? undefined,
  }));
}
