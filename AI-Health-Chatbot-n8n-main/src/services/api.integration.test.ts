import { afterEach, describe, expect, it, vi } from "vitest";
import { appointmentService, authService, translationService } from "./api";

vi.mock("sonner", () => ({
  toast: {
    error: vi.fn(),
    success: vi.fn(),
    info: vi.fn(),
  },
}));

describe("API service status code integration", () => {
  afterEach(() => {
    vi.unstubAllGlobals();
    vi.restoreAllMocks();
  });

  it("handles 201 Created on signup and surfaces 409 Conflict detail message", async () => {
    const createdUser = { status: "success", user: { id: "u1", email: "new@example.com" } };
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValueOnce({
        ok: true,
        status: 201,
        json: async () => createdUser,
      }),
    );

    await expect(
      authService.signup({ name: "Test", email: "new@example.com", password: "Password@123" }),
    ).resolves.toEqual(createdUser);

    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValueOnce({
        ok: false,
        status: 409,
        json: async () => ({
          status: "error",
          error_code: "CONFLICT",
          detail: "User with this email already exists.",
        }),
      }),
    );

    await expect(
      authService.signup({ name: "Dup", email: "new@example.com", password: "Password@123" }),
    ).rejects.toThrow("User with this email already exists.");
  });

  it("surfaces 401 Unauthorized detail on invalid login", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValueOnce({
        ok: false,
        status: 401,
        json: async () => ({
          status: "error",
          error_code: "UNAUTHORIZED",
          detail: "Invalid credentials.",
        }),
      }),
    );

    await expect(
      authService.login({ email: "bad@example.com", password: "wrong" }),
    ).rejects.toThrow("Invalid credentials.");
  });

  it("accepts 201 Created on booking an appointment", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValueOnce({
        ok: true,
        status: 201,
        json: async () => ({ status: "success", appointment: { id: 10 } }),
      }),
    );

    const res = await appointmentService.bookAppointment("u1", {
      patientName: "Meera",
      specialty: "General Medicine",
      date: "2027-01-20T10:00:00",
      phone: "9999999999",
      symptoms: "Fever",
    });
    expect(res.appointment.id).toBe(10);
  });

  it("falls back gracefully to original text on 503 Service Unavailable translation", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValueOnce({
        ok: false,
        status: 503,
        json: async () => ({
          status: "error",
          error_code: "LLM_NOT_CONFIGURED",
          detail: "GROQ_API_KEY not set — translation service is unavailable.",
        }),
      }),
    );

    const res = await translationService.translate("Drink plenty of fluids", "Hindi");
    expect(res.translated_text).toBe("Drink plenty of fluids");
  });
});
