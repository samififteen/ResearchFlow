import { describe, expect, it } from "vitest";

import { hostOf, percent, statusTone, truncate, clockDuration, formatDate } from "@/lib/utils";

describe("presentation helpers", () => {
  it("maps statuses to semantic tones", () => {
    expect(statusTone("completed")).toBe("positive");
    expect(statusTone("verified")).toBe("positive");
    expect(statusTone("running")).toBe("accent");
    expect(statusTone("partially_supported")).toBe("warning");
    expect(statusTone("failed")).toBe("danger");
    expect(statusTone("something-else")).toBe("neutral");
  });

  it("truncates long text with an ellipsis", () => {
    expect(truncate("abcdefghij", 5)).toBe("abcde…");
    expect(truncate("short", 10)).toBe("short");
  });

  it("computes safe percentages", () => {
    expect(percent(1, 4)).toBe(25);
    expect(percent(1, 0)).toBe(0);
  });

  it("strips www from hosts", () => {
    expect(hostOf("https://www.nature.com/articles/x")).toBe("nature.com");
    expect(hostOf("not a url")).toBe("not a url");
  });

  it("formats elapsed time", () => {
    expect(clockDuration(null)).toBe("—");
    expect(clockDuration("2024-01-01T00:00:00Z", "2024-01-01T00:00:45Z")).toBe("45s");
    expect(clockDuration("2024-01-01T00:00:00Z", "2024-01-01T00:02:10Z")).toBe("2m 10s");
  });

  it("handles missing dates", () => {
    expect(formatDate(null)).toBe("—");
    expect(formatDate("not-a-date")).toBe("—");
  });
});
