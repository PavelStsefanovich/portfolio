/** Frontend runtime configuration derived from Vite environment variables. */
export const APP_CONFIG = {
  apiBaseUrl: (import.meta.env.VITE_API_BASE_URL || "/api").replace(/\/+$/, ""),
  cognitoDomain: import.meta.env.VITE_COGNITO_DOMAIN || "",
  cognitoClientId: import.meta.env.VITE_COGNITO_CLIENT_ID || "",
  siteDomain: "pavel.stsefanovich.com",
} as const;
