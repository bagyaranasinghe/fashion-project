const DEFAULT_BASE_URL = "http://localhost:9002";

const rawBaseUrl =
  (typeof import.meta !== "undefined" && import.meta.env?.VITE_RECOMMENDATIONS_API_URL
    ? String(import.meta.env.VITE_RECOMMENDATIONS_API_URL)
    : undefined) ?? DEFAULT_BASE_URL;

export const RECOMMENDATIONS_API_BASE_URL = rawBaseUrl.replace(/\/+$/, "");
export const RECOMMENDATIONS_DEFAULT_LIMIT = 12;



