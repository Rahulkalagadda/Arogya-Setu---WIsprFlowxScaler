import { describe, expect, it } from "vitest";
import { cn } from "./utils";

describe("cn utility", () => {
  it("merges conditional class names and ignores falsy values", () => {
    const isHidden = false;
    expect(cn("px-4", "py-2", isHidden && "hidden", undefined, null, "text-sm")).toBe(
      "px-4 py-2 text-sm",
    );
  });

  it("resolves conflicting Tailwind utilities keeping the latest value", () => {
    expect(cn("p-2 bg-red-500", "p-4 bg-[#146C63]")).toBe("p-4 bg-[#146C63]");
  });
});
