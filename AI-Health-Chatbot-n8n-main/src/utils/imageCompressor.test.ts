import { describe, expect, it } from "vitest";
import { compressImage } from "./imageCompressor";

describe("imageCompressor", () => {
  it("returns non-image files such as PDFs untouched", async () => {
    const pdf = new File(["%PDF-1.4 fake report"], "lab_report.pdf", { type: "application/pdf" });
    const result = await compressImage(pdf);
    expect(result).toBe(pdf);
    expect(result.name).toBe("lab_report.pdf");
    expect(result.type).toBe("application/pdf");
  });
});
