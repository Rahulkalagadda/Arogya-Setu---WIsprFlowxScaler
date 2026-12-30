import { afterEach, describe, expect, it, vi } from "vitest";
import {
  clearActiveAudioElement,
  setActiveAudioElement,
  stopAllSpokenAudio,
} from "./audioPlaybackManager";

function createMockAudio() {
  return {
    pause: vi.fn(),
    src: "blob:initial",
    onplaying: null as (() => void) | null,
    onended: null as (() => void) | null,
    onerror: null as (() => void) | null,
  } as unknown as HTMLAudioElement;
}

describe("audioPlaybackManager", () => {
  afterEach(() => {
    stopAllSpokenAudio();
    vi.restoreAllMocks();
  });

  it("enforces single-channel playback by stopping the previous audio element", () => {
    const revokeSpy = vi.fn();
    Object.defineProperty(URL, "revokeObjectURL", { writable: true, value: revokeSpy });
    const cancelSpy = vi.spyOn(window.speechSynthesis, "cancel");

    const first = createMockAudio();
    const second = createMockAudio();

    setActiveAudioElement(first, "blob:first");
    setActiveAudioElement(second, "blob:second");

    expect(first.pause).toHaveBeenCalledTimes(1);
    expect(first.src).toBe("");
    expect(revokeSpy).toHaveBeenCalledWith("blob:first");
    expect(cancelSpy).toHaveBeenCalled();

    clearActiveAudioElement(second);
    expect(revokeSpy).toHaveBeenCalledWith("blob:second");
  });

  it("cancels active audio cleanly when stopAllSpokenAudio is called", () => {
    const audio = createMockAudio();
    setActiveAudioElement(audio, null);
    stopAllSpokenAudio();
    expect(audio.pause).toHaveBeenCalledTimes(1);
  });
});
