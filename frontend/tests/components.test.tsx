import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { Badge, Progress, StatusPill } from "@/components/ui";

describe("StatusPill", () => {
  it("renders a human readable verdict label", () => {
    render(<StatusPill status="partially_supported" />);
    expect(screen.getByText("Partially supported")).toBeTruthy();
  });

  it("labels a running agent as running", () => {
    render(<StatusPill status="running" />);
    expect(screen.getByText("Running")).toBeTruthy();
  });
});

describe("Badge", () => {
  it("renders arbitrary content", () => {
    render(<Badge tone="positive">Verified</Badge>);
    expect(screen.getByText("Verified")).toBeTruthy();
  });
});

describe("Progress", () => {
  it("clamps the width to a valid percentage", () => {
    const { container } = render(<Progress value={140} />);
    const bar = container.querySelector("div > div") as HTMLElement;
    expect(bar.style.width).toBe("100%");
  });

  it("never renders a negative width", () => {
    const { container } = render(<Progress value={-20} />);
    const bar = container.querySelector("div > div") as HTMLElement;
    expect(bar.style.width).toBe("0%");
  });
});
