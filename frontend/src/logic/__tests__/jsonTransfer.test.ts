import { describe, expect, it } from "vitest";
import { parsePortfolioConfigPayload } from "../jsonTransfer";

describe("parsePortfolioConfigPayload", () => {
  it("parses a full aggregated portfolio config object", () => {
    const parsed = parsePortfolioConfigPayload(
      JSON.stringify({
        version: 1,
        kind: "portfolio-config",
        profile: { name: "Pavel" },
        craft: [
          { tag: "AI", tone: "sky", summary: "a" },
          { tag: "IaC", tone: "indigo", summary: "b" },
          { tag: "Sec", tone: "emerald", summary: "c" },
          { tag: "Ops", tone: "amber", summary: "d" },
        ],
        repos: [{ name: "portfolio" }],
        notes: [{ url: "https://a.test" }, { url: "https://b.test" }],
      })
    );
    expect(parsed.summary).toBe("profile, 4 craft items, 1 repo, 2 notes");
    expect(parsed.payload.repos).toHaveLength(1);
    expect(parsed.payload.notes).toHaveLength(2);
  });

  it("allows partial section updates", () => {
    const parsed = parsePortfolioConfigPayload('{"notes":[{"url":"https://a.test"}]}');
    expect(parsed.summary).toBe("1 note");
    expect(parsed.payload.profile).toBeUndefined();
  });

  it("rejects invalid JSON, arrays, empty objects, and bad craft length", () => {
    expect(() => parsePortfolioConfigPayload("   ")).toThrow(/Paste JSON/i);
    expect(() => parsePortfolioConfigPayload("{bad")).toThrow(/Invalid JSON/i);
    expect(() => parsePortfolioConfigPayload("[]")).toThrow(/object/i);
    expect(() => parsePortfolioConfigPayload("{}")).toThrow(/at least one section/i);
    expect(() => parsePortfolioConfigPayload('{"craft":[{}]}')).toThrow(/exactly 4/i);
  });
});
