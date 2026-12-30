import { describe, expect, it, vi, beforeEach } from "vitest";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import Landing from "./Landing";

const mockStartConversation = vi.fn();
const mockStopConversation = vi.fn();
const mockSetLanguage = vi.fn();

vi.mock("../contexts/AuthContext", () => ({
  useAuth: () => ({ user: null }),
}));

vi.mock("../contexts/LanguageContext", () => ({
  useLanguage: () => ({
    language: "en",
    setLanguage: mockSetLanguage,
  }),
}));

vi.mock("../hooks/useConversationalVoice", () => ({
  useConversationalVoice: () => ({
    status: "idle",
    transcript: "",
    reply: "",
    messages: [],
    error: null,
    startConversation: mockStartConversation,
    stopConversation: mockStopConversation,
  }),
}));

vi.mock("../components/ConversationalModal", () => ({
  ConversationalModal: ({ isOpen }: { isOpen: boolean }) =>
    isOpen ? <div data-testid="voice-modal">Voice AI Active</div> : null,
}));

describe("Landing page", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    mockStartConversation.mockResolvedValue(undefined);
  });

  it("displays Arogya Setu branding, logo, and dashboard navigation link", () => {
    render(
      <MemoryRouter>
        <Landing />
      </MemoryRouter>,
    );

    expect(screen.getAllByText("Arogya Setu").length).toBeGreaterThanOrEqual(1);
    const logos = screen.getAllByAltText("Arogya Setu") as HTMLImageElement[];
    expect(logos[0].getAttribute("src")).toBe("/app-icon.png");

    const exploreLink = screen.getByRole("link", { name: /Explore Healthcare Access/i });
    expect(exploreLink).toHaveAttribute("href", "/dashboard");
  });

  it("switches the voice transcript preview quote across English, Hindi, and Marathi", async () => {
    const user = userEvent.setup();
    render(
      <MemoryRouter>
        <Landing />
      </MemoryRouter>,
    );

    expect(
      screen.getByText(/I have had a mild fever and body ache since yesterday morning/i),
    ).toBeInTheDocument();

    const hindiButtons = screen.getAllByRole("button", { name: "हिन्दी" });
    await user.click(hindiButtons[0]);
    expect(screen.getByText(/कल सुबह से हल्का बुखार और बदन दर्द है/i)).toBeInTheDocument();
    expect(mockSetLanguage).toHaveBeenCalledWith("hi");

    const marathiButtons = screen.getAllByRole("button", { name: "मराठी" });
    await user.click(marathiButtons[0]);
    expect(screen.getByText(/काल सकाळपासून सौम्य ताप आणि अंगदुखी आहे/i)).toBeInTheDocument();
  });

  it("opens the voice modal and starts conversation on CTA click", async () => {
    const user = userEvent.setup();
    render(
      <MemoryRouter>
        <Landing />
      </MemoryRouter>,
    );

    await user.click(screen.getByRole("button", { name: /Start a Conversation/i }));
    expect(mockStartConversation).toHaveBeenCalledWith("auto", true);
    expect(screen.getByTestId("voice-modal")).toBeInTheDocument();
  });
});
