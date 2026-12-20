import { describe, expect, it } from "vitest";
import {
  canNudgeInGroup,
  haveSameOrder,
  moveCardInGroup,
  nudgeCardInGroup,
} from "../cardOrder";

const SAMPLE = [
  { id: "p1", pinned: true },
  { id: "p2", pinned: true },
  { id: "u1", pinned: false },
  { id: "u2", pinned: false },
  { id: "u3", pinned: false },
];

describe("cardOrder", () => {
  it("moves cards within the same pin group", () => {
    expect(moveCardInGroup(SAMPLE, "p2", "p1").map((x) => x.id)).toEqual([
      "p2",
      "p1",
      "u1",
      "u2",
      "u3",
    ]);
    expect(moveCardInGroup(SAMPLE, "u3", "u1").map((x) => x.id)).toEqual([
      "p1",
      "p2",
      "u3",
      "u1",
      "u2",
    ]);
  });

  it("blocks moving cards across pinned and unpinned boundaries", () => {
    expect(moveCardInGroup(SAMPLE, "u1", "p1").map((x) => x.id)).toEqual(SAMPLE.map((x) => x.id));
    expect(canNudgeInGroup(SAMPLE, "p2", 1)).toBe(false);
    expect(canNudgeInGroup(SAMPLE, "u1", -1)).toBe(false);
    expect(canNudgeInGroup(SAMPLE, "u1", 1)).toBe(true);
  });

  it("nudges cards left/right and detects dirty order", () => {
    const moved = nudgeCardInGroup(SAMPLE, "u2", 1);
    expect(moved.map((x) => x.id)).toEqual(["p1", "p2", "u1", "u3", "u2"]);
    expect(haveSameOrder(SAMPLE, moved)).toBe(false);
    expect(haveSameOrder(SAMPLE, [...SAMPLE])).toBe(true);
  });
});
