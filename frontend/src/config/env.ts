export interface AppEnv {
  mapStyleUrl: string;
  mapAttribution: string;
  overpassUrl: string;
  apiBaseUrl: string;
}

export const env: AppEnv = {
  mapStyleUrl:
    import.meta.env.VITE_MAP_STYLE_URL?.trim() ||
    "https://tiles.openfreemap.org/styles/dark",
  mapAttribution:
    import.meta.env.VITE_MAP_ATTRIBUTION?.trim() ||
    "© OpenStreetMap contributors · Basemap: OpenFreeMap",
  overpassUrl:
    import.meta.env.VITE_OVERPASS_URL?.trim() ||
    "https://overpass-api.de/api/interpreter",
  apiBaseUrl: import.meta.env.VITE_API_BASE_URL?.trim() || "",
};
