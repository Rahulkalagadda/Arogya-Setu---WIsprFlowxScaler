import { afterEach, describe, expect, it, vi } from "vitest";
import { bloodService } from "./bloodService";

describe("bloodService", () => {
  afterEach(() => {
    vi.unstubAllGlobals();
    vi.restoreAllMocks();
  });

  it("passes filter query parameters to /blood/banks and returns server data", async () => {
    const payload = [{ id: "bb_1", name: "Test Blood Bank", district: "Pune" }];
    const fetchMock = vi.fn().mockResolvedValue({
      ok: true,
      json: async () => payload,
    });
    vi.stubGlobal("fetch", fetchMock);

    const res = await bloodService.getBloodBanks({
      district: "Pune",
      blood_group: "O-",
      component: "PRBC",
    });

    expect(res).toEqual(payload);
    const calledUrl = String(fetchMock.mock.calls[0][0]);
    expect(calledUrl).toContain("district=Pune");
    expect(calledUrl).toContain("blood_group=O-");
    expect(calledUrl).toContain("component=PRBC");
  });

  it("falls back safely to verified seed blood banks when backend is offline", async () => {
    vi.stubGlobal("fetch", vi.fn().mockRejectedValue(new Error("Network down")));
    const banks = await bloodService.getBloodBanks();
    expect(banks.length).toBeGreaterThanOrEqual(3);
    expect(banks.some((b) => b.name.includes("KEM"))).toBe(true);
  });

  it("computes fallback compatibility, eligibility, SOS list, and stats when offline", async () => {
    vi.stubGlobal("fetch", vi.fn().mockRejectedValue(new Error("Offline")));

    const compat = await bloodService.getBloodCompatibility("O+", "prbc");
    expect(compat.can_donate_to).toContain("O+");

    const elig = await bloodService.getDonorEligibility("Female");
    expect(elig.mandatory_deferral_days).toBe(120);

    const sos = await bloodService.getActiveSOS();
    expect(sos.length).toBeGreaterThanOrEqual(1);

    const stats = await bloodService.getBloodStats();
    expect(stats.national_transfusion_helpline).toBe("1910");
  });

  it("throws when createSOS fails on the server", async () => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue({ ok: false, status: 500 }));
    await expect(
      bloodService.createSOS({
        patient_name: "Test",
        blood_group: "A+",
        component_type: "PRBC",
        units_needed: 1,
        hospital_name: "City Hospital",
        hospital_district: "Mumbai",
        hospital_state: "Maharashtra",
        urgency_level: "STAT",
        attendant_name: "Relative",
        attendant_phone: "9999999999",
      }),
    ).rejects.toThrow("Failed to broadcast Emergency SOS");
  });
});
