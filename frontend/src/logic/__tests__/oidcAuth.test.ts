import { describe, expect, it } from "vitest";
import {
  buildAuthorizeUrl,
  buildLogoutUrl,
  isOidcConfigured,
  isOwnerRoutePath,
  isTokenExpired,
} from "../oidcAuth";

function fakeJwt(expSeconds: number): string {
  const header = btoa(JSON.stringify({ alg: "RS256" }));
  const payload = btoa(JSON.stringify({ sub: "owner-1", exp: expSeconds }));
  return `${header}.${payload}.sig`;
}

describe("oidcAuth", () => {
  it("detects configured OIDC domain and client ID", () => {
    expect(isOidcConfigured({ cognitoDomain: "", cognitoClientId: "" })).toBe(false);
    expect(
      isOidcConfigured({
        cognitoDomain: "auth.example.com",
        cognitoClientId: "abc123",
      })
    ).toBe(true);
  });

  it("builds Cognito authorize and logout URLs", () => {
    const authUrl = buildAuthorizeUrl({
      cognitoDomain: "stsefanovich-portfolio-prod.auth.us-east-1.amazoncognito.com",
      clientId: "client-id",
      redirectUri: "https://pavel.stsefanovich.com/callback",
      codeChallenge: "challenge-xyz",
      state: "state-123",
    });
    expect(authUrl).toContain("https://stsefanovich-portfolio-prod.auth.us-east-1.amazoncognito.com/oauth2/authorize?");
    expect(authUrl).toContain("code_challenge_method=S256");

    const logoutUrl = buildLogoutUrl({
      cognitoDomain: "stsefanovich-portfolio-prod.auth.us-east-1.amazoncognito.com",
      clientId: "client-id",
      logoutUri: "https://pavel.stsefanovich.com",
    });
    expect(logoutUrl).toContain("/logout?");
  });

  it("evaluates JWT expiration with clock skew", () => {
    const future = fakeJwt(2_000_000_000);
    const expired = fakeJwt(1_000_000_000);
    expect(isTokenExpired(future, 1_900_000_000)).toBe(false);
    expect(isTokenExpired(expired, 1_900_000_000)).toBe(true);
  });

  it("matches dedicated /owner and /admin paths", () => {
    expect(isOwnerRoutePath("/owner")).toBe(true);
    expect(isOwnerRoutePath("/owner/")).toBe(true);
    expect(isOwnerRoutePath("/admin")).toBe(true);
    expect(isOwnerRoutePath("/admin/")).toBe(true);
    expect(isOwnerRoutePath("/")).toBe(false);
    expect(isOwnerRoutePath("/callback")).toBe(false);
  });
});
