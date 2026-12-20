import { getStoredIdToken, isDevOwnerEnabled } from "./oidcAuth";

export function authHeaders(): Record<string, string> {
  const token = getStoredIdToken();
  if (token) {
    return { Authorization: `Bearer ${token}` };
  }
  if (isDevOwnerEnabled()) {
    return { "X-Dev-Owner": "true" };
  }
  return {};
}
