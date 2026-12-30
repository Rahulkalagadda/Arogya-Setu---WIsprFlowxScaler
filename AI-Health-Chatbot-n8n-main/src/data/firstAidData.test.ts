import { describe, expect, it } from "vitest";
import { EMERGENCY_CONTACTS, FIRST_AID_PROTOCOLS } from "./firstAidData";

describe("offline first-aid protocols", () => {
  it("provides unique IDs and required multilingual guidance for every protocol", () => {
    expect(FIRST_AID_PROTOCOLS.length).toBeGreaterThanOrEqual(5);
    const ids = new Set<string>();

    for (const protocol of FIRST_AID_PROTOCOLS) {
      expect(ids.has(protocol.id)).toBe(false);
      ids.add(protocol.id);

      for (const lang of ["en", "hi", "te", "or"]) {
        expect(protocol.title[lang]?.trim().length).toBeGreaterThan(0);
        expect(protocol.immediate_dos[lang]?.length).toBeGreaterThan(0);
        expect(protocol.strict_donts[lang]?.length).toBeGreaterThan(0);
      }

      expect(["CRITICAL", "HIGH", "MODERATE"]).toContain(protocol.severity);
      expect(/^\d{3,4}$/.test(protocol.helpline)).toBe(true);
    }
  });

  it("includes national emergency helplines 108, 104, 1910, and 112", () => {
    const numbers = EMERGENCY_CONTACTS.map((c) => c.number);
    expect(numbers).toEqual(expect.arrayContaining(["108", "104", "1910", "112"]));
  });
});
