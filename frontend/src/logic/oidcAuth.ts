import type { APP_CONFIG } from "../config/env";

const ID_TOKEN_STORAGE_KEY = "portfolio_oidc_id_token";
const PKCE_VERIFIER_STORAGE_KEY = "portfolio_oidc_pkce_verifier";
const OAUTH_STATE_STORAGE_KEY = "portfolio_oidc_state";
const DEV_OWNER_STORAGE_KEY = "portfolio_dev_owner_mode";

export type OidcConfig = Pick<typeof APP_CONFIG, "cognitoDomain" | "cognitoClientId">;

function resolveSessionStorage(storage?: Storage): Storage | null {
  if (storage) return storage;
  if (typeof window !== "undefined" && window.sessionStorage) {
    return window.sessionStorage;
  }
  return null;
}

function resolveOrigin(origin?: string): string {
  if (origin) return origin.replace(/\/+$/, "");
  if (typeof window !== "undefined") {
    return window.location.origin.replace(/\/+$/, "");
  }
  throw new Error("Origin is required outside a browser context.");
}

export function isOidcConfigured(config: OidcConfig): boolean {
  return Boolean(config.cognitoDomain.trim() && config.cognitoClientId.trim());
}

export function isOwnerRoutePath(pathname: string): boolean {
  const normalized = pathname.trim().replace(/\/+$/, "") || "/";
  return normalized === "/owner" || normalized === "/admin";
}

export function normalizeCognitoOrigin(cognitoDomain: string): string {
  const trimmed = cognitoDomain.trim().replace(/\/+$/, "");
  if (!trimmed) {
    throw new Error("Cognito domain is not configured.");
  }
  if (trimmed.startsWith("https://") || trimmed.startsWith("http://")) {
    return trimmed;
  }
  return `https://${trimmed}`;
}

export function base64UrlEncode(bytes: Uint8Array): string {
  let binary = "";
  for (let i = 0; i < bytes.length; i += 1) {
    binary += String.fromCharCode(bytes[i]);
  }
  return btoa(binary).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/g, "");
}

export function generateCodeVerifier(byteLength = 48): string {
  const bytes = new Uint8Array(byteLength);
  crypto.getRandomValues(bytes);
  return base64UrlEncode(bytes);
}

export async function computeCodeChallenge(verifier: string): Promise<string> {
  const digest = await crypto.subtle.digest("SHA-256", new TextEncoder().encode(verifier));
  return base64UrlEncode(new Uint8Array(digest));
}

export function buildAuthorizeUrl(params: {
  cognitoDomain: string;
  clientId: string;
  redirectUri: string;
  codeChallenge: string;
  state: string;
}): string {
  const origin = normalizeCognitoOrigin(params.cognitoDomain);
  const query = new URLSearchParams({
    response_type: "code",
    client_id: params.clientId.trim(),
    redirect_uri: params.redirectUri,
    scope: "openid email profile",
    code_challenge_method: "S256",
    code_challenge: params.codeChallenge,
    state: params.state,
  });
  return `${origin}/oauth2/authorize?${query.toString()}`;
}

export function buildLogoutUrl(params: {
  cognitoDomain: string;
  clientId: string;
  logoutUri: string;
}): string {
  const origin = normalizeCognitoOrigin(params.cognitoDomain);
  const query = new URLSearchParams({
    client_id: params.clientId.trim(),
    logout_uri: params.logoutUri,
  });
  return `${origin}/logout?${query.toString()}`;
}

export function parseJwtExp(token: string): number | null {
  const parts = token.split(".");
  if (parts.length !== 3 || !parts[1]) {
    return null;
  }
  try {
    const normalized = parts[1].replace(/-/g, "+").replace(/_/g, "/");
    const padded = normalized.padEnd(normalized.length + ((4 - (normalized.length % 4)) % 4), "=");
    const payload = JSON.parse(atob(padded)) as { exp?: unknown };
    return typeof payload.exp === "number" && Number.isFinite(payload.exp) ? payload.exp : null;
  } catch {
    return null;
  }
}

export function isTokenExpired(
  token: string,
  nowSeconds = Math.floor(Date.now() / 1000),
  skewSeconds = 60
): boolean {
  const exp = parseJwtExp(token);
  if (exp === null) return true;
  return exp <= nowSeconds + skewSeconds;
}

export function clearStoredSession(storage?: Storage): void {
  const store = resolveSessionStorage(storage);
  if (!store) return;
  store.removeItem(ID_TOKEN_STORAGE_KEY);
  store.removeItem(PKCE_VERIFIER_STORAGE_KEY);
  store.removeItem(OAUTH_STATE_STORAGE_KEY);
  store.removeItem(DEV_OWNER_STORAGE_KEY);
}

export function getStoredIdToken(storage?: Storage): string | null {
  const store = resolveSessionStorage(storage);
  if (!store) return null;
  const token = store.getItem(ID_TOKEN_STORAGE_KEY);
  if (!token) return null;
  if (isTokenExpired(token)) {
    clearStoredSession(store);
    return null;
  }
  return token;
}

export function isDevOwnerEnabled(storage?: Storage): boolean {
  if (!import.meta.env.DEV) return false;
  const store = resolveSessionStorage(storage);
  return store?.getItem(DEV_OWNER_STORAGE_KEY) === "true";
}

export function setDevOwnerEnabled(enabled: boolean, storage?: Storage): void {
  const store = resolveSessionStorage(storage);
  if (!store) return;
  if (enabled && import.meta.env.DEV) {
    store.setItem(DEV_OWNER_STORAGE_KEY, "true");
  } else {
    store.removeItem(DEV_OWNER_STORAGE_KEY);
  }
}

export async function startOwnerLogin(
  config: OidcConfig,
  origin?: string,
  storage?: Storage
): Promise<void> {
  if (!isOidcConfigured(config)) {
    throw new Error("Cognito OIDC configuration is missing.");
  }
  const store = resolveSessionStorage(storage);
  if (!store) {
    throw new Error("Session storage is unavailable.");
  }
  const resolvedOrigin = resolveOrigin(origin);
  const verifier = generateCodeVerifier();
  const state = generateCodeVerifier(24);
  const challenge = await computeCodeChallenge(verifier);

  store.setItem(PKCE_VERIFIER_STORAGE_KEY, verifier);
  store.setItem(OAUTH_STATE_STORAGE_KEY, state);

  const authorizeUrl = buildAuthorizeUrl({
    cognitoDomain: config.cognitoDomain,
    clientId: config.cognitoClientId,
    redirectUri: `${resolvedOrigin}/callback`,
    codeChallenge: challenge,
    state,
  });
  window.location.assign(authorizeUrl);
}

export async function handleAuthCallback(
  search: string,
  config: OidcConfig,
  origin?: string,
  storage?: Storage,
  fetchImpl: typeof fetch = fetch
): Promise<{ idToken: string }> {
  if (!isOidcConfigured(config)) {
    throw new Error("Cognito OIDC configuration is missing.");
  }
  const store = resolveSessionStorage(storage);
  if (!store) {
    throw new Error("Session storage is unavailable.");
  }

  const params = new URLSearchParams(search.startsWith("?") ? search : `?${search}`);
  const oauthError = params.get("error");
  if (oauthError) {
    store.removeItem(PKCE_VERIFIER_STORAGE_KEY);
    store.removeItem(OAUTH_STATE_STORAGE_KEY);
    throw new Error(params.get("error_description") || oauthError);
  }

  const code = params.get("code");
  const returnedState = params.get("state");
  const expectedState = store.getItem(OAUTH_STATE_STORAGE_KEY);
  const verifier = store.getItem(PKCE_VERIFIER_STORAGE_KEY);

  if (!expectedState || !returnedState || returnedState !== expectedState) {
    clearStoredSession(store);
    throw new Error("Invalid OAuth state. Please sign in again.");
  }
  if (!code || !verifier) {
    clearStoredSession(store);
    throw new Error("Missing authorization code or PKCE verifier.");
  }

  const cognitoOrigin = normalizeCognitoOrigin(config.cognitoDomain);
  const resolvedOrigin = resolveOrigin(origin);
  const body = new URLSearchParams({
    grant_type: "authorization_code",
    client_id: config.cognitoClientId.trim(),
    code,
    redirect_uri: `${resolvedOrigin}/callback`,
    code_verifier: verifier,
  });

  const response = await fetchImpl(`${cognitoOrigin}/oauth2/token`, {
    method: "POST",
    headers: { "Content-Type": "application/x-www-form-urlencoded" },
    body: body.toString(),
  });

  const payload = (await response.json().catch(() => ({}))) as {
    id_token?: string;
    error_description?: string;
    error?: string;
  };
  if (!response.ok || !payload.id_token) {
    clearStoredSession(store);
    throw new Error(
      payload.error_description || payload.error || `Token exchange failed (${response.status}).`
    );
  }

  store.removeItem(PKCE_VERIFIER_STORAGE_KEY);
  store.removeItem(OAUTH_STATE_STORAGE_KEY);
  store.setItem(ID_TOKEN_STORAGE_KEY, payload.id_token);
  return { idToken: payload.id_token };
}

export function signOutOwner(config: OidcConfig, origin?: string, storage?: Storage): void {
  clearStoredSession(storage);
  if (!isOidcConfigured(config)) return;
  const logoutUrl = buildLogoutUrl({
    cognitoDomain: config.cognitoDomain,
    clientId: config.cognitoClientId,
    logoutUri: resolveOrigin(origin),
  });
  window.location.assign(logoutUrl);
}
