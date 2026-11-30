/**
 * Global single-channel spoken-audio coordinator.
 * Ensures at most ONE HTMLAudioElement or SpeechSynthesis utterance plays
 * across the entire application at any instant — preventing overlapping / double voices.
 */

let activeAudioEl: HTMLAudioElement | null = null;
let activeBlobUrl: string | null = null;

export function stopAllSpokenAudio(): void {
  if (activeAudioEl) {
    try {
      activeAudioEl.onplaying = null;
      activeAudioEl.onended = null;
      activeAudioEl.onerror = null;
      activeAudioEl.pause();
      activeAudioEl.src = '';
    } catch {}
    activeAudioEl = null;
  }

  if (activeBlobUrl) {
    try {
      URL.revokeObjectURL(activeBlobUrl);
    } catch {}
    activeBlobUrl = null;
  }

  if (typeof window !== 'undefined' && window.speechSynthesis) {
    try {
      window.speechSynthesis.cancel();
    } catch {}
  }
}

export function setActiveAudioElement(audio: HTMLAudioElement, blobUrl?: string | null): void {
  stopAllSpokenAudio();
  activeAudioEl = audio;
  activeBlobUrl = blobUrl || null;
}

export function clearActiveAudioElement(audio: HTMLAudioElement): void {
  if (activeAudioEl === audio) {
    activeAudioEl = null;
  }
  if (activeBlobUrl) {
    try {
      URL.revokeObjectURL(activeBlobUrl);
    } catch {}
    activeBlobUrl = null;
  }
}
