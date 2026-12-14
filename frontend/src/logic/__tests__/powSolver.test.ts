import { describe, expect, it } from "vitest";
import { buildPowInput, sha256HexSync } from "../powHash";
import { solvePowChallenge } from "../powSolver";

describe("powSolver", () => {
  it("computes deterministic SHA-256 hex matching canonical backend format", () => {
    const input = buildPowInput("testsalt01234567", 1700000000, 1700000300, 2, 42);
    expect(input).toBe("testsalt01234567:1700000000:1700000300:2:42");
    const digest = sha256HexSync(input);
    expect(digest).toMatch(/^[0-9a-f]{64}$/);
  });

  it("solves a challenge with leading zeros matching difficulty", async () => {
    const challenge = {
      salt: "0123456789abcdef0123456789abcdef",
      issued_at: 1700000000,
      expires_at: 1700000300,
      difficulty: 2,
      signature: "a".repeat(64),
    };

    const solution = await solvePowChallenge(challenge);
    expect(solution.nonce).toBeGreaterThanOrEqual(0);
    const digest = sha256HexSync(
      buildPowInput(
        solution.salt,
        solution.issued_at,
        solution.expires_at,
        solution.difficulty,
        solution.nonce
      )
    );
    expect(digest.startsWith("00")).toBe(true);
  });
});
