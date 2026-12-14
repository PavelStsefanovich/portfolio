import { describe, expect, it } from "vitest";
import { topicRequiresCompany, validateContactDraft, type ContactFormDraft } from "../contactApi";

function baseDraft(overrides: Partial<ContactFormDraft> = {}): ContactFormDraft {
  return {
    name: "Alex Rivera",
    email: "visitor@example.com",
    topic: "recruiting",
    company: "Acme Cloud Corp",
    message: "Hi Pavel, reaching out regarding a Staff Platform Engineering opportunity.",
    website_url: "",
    ...overrides,
  };
}

describe("contactValidation", () => {
  it("accepts a complete valid recruiting submission", () => {
    expect(validateContactDraft(baseDraft())).toBeNull();
  });

  it("requires company for recruiting and consulting topics", () => {
    expect(topicRequiresCompany("recruiting")).toBe(true);
    expect(topicRequiresCompany("consulting")).toBe(true);
    expect(topicRequiresCompany("open_source")).toBe(false);
    expect(topicRequiresCompany("general")).toBe(false);

    expect(validateContactDraft(baseDraft({ topic: "consulting", company: "   " }))).toContain(
      "company"
    );
    expect(validateContactDraft(baseDraft({ topic: "open_source", company: "" }))).toBeNull();
  });

  it("enforces email validity and minimum message length", () => {
    expect(validateContactDraft(baseDraft({ email: "invalid-email" }))).toContain("valid email");
    expect(validateContactDraft(baseDraft({ message: "Too short" }))).toContain("20 characters");
  });
});
