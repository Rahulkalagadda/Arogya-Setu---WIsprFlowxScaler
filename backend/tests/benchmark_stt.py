"""
Empirical STT Benchmark for SevaSetu Awaaz (Synthetic non-patient utterances).
Synthesizes identical Marathi, Hindi, Hinglish, and Indian English speech clips
using edge-tts, then compares:
  A) Raw Groq Whisper API (no health prompt, no Urdu-script rescue)
  B) SevaSetu Awaaz Auto-Detect Pipeline (medical/Indic prompt + Urdu rescue)
  C) SevaSetu Awaaz Language-Hinted Pipeline (hint = mr/hi/en)

Measures real WER, CER, script/language detection accuracy, Urdu-script leakage,
and end-to-end latency (ms).
"""

import asyncio
import json
import os
import re
import sys
import time
from pathlib import Path
from typing import Dict, List, Tuple

import edge_tts
from groq import Groq

# Ensure backend root is importable
BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from fastapi.testclient import TestClient

from app.config.settings import get_settings
from app.main import app

_PUNCT_RE = re.compile(r"[^\w\u0900-\u097F\u0600-\u06FF\s]")
_URDU_RE = re.compile(r"[\u0600-\u06FF]")


def _normalize_for_eval(text: str) -> str:
    clean = _PUNCT_RE.sub(" ", (text or "").lower())
    return " ".join(clean.split())


def _levenshtein(seq_a: List[str], seq_b: List[str]) -> int:
    n, m = len(seq_a), len(seq_b)
    if n == 0:
        return m
    if m == 0:
        return n
    prev = list(range(m + 1))
    for i in range(1, n + 1):
        curr = [i] + [0] * m
        for j in range(1, m + 1):
            cost = 0 if seq_a[i - 1] == seq_b[j - 1] else 1
            curr[j] = min(
                prev[j] + 1,
                curr[j - 1] + 1,
                prev[j - 1] + cost,
            )
        prev = curr
    return prev[m]


def compute_wer_cer(ref: str, hyp: str) -> Tuple[float, float]:
    ref_norm = _normalize_for_eval(ref)
    hyp_norm = _normalize_for_eval(hyp)
    ref_words = ref_norm.split()
    hyp_words = hyp_norm.split()
    wer = _levenshtein(ref_words, hyp_words) / max(1, len(ref_words))

    ref_chars = list(ref_norm.replace(" ", ""))
    hyp_chars = list(hyp_norm.replace(" ", ""))
    cer = _levenshtein(ref_chars, hyp_chars) / max(1, len(ref_chars))
    return round(wer, 4), round(cer, 4)


BENCHMARK_CORPUS: List[Dict[str, str]] = [
    {
        "id": "hi_01",
        "expected_lang": "hi",
        "voice": "hi-IN-SwaraNeural",
        "text": "मुझे दो दिन से बुखार और सिरदर्द हो रहा है",
    },
    {
        "id": "hi_02",
        "expected_lang": "hi",
        "voice": "hi-IN-MadhurNeural",
        "text": "मेरी माताजी को कल रात से खांसी और गले में दर्द है",
    },
    {
        "id": "hg_01",
        "expected_lang": "hi",
        "voice": "hi-IN-SwaraNeural",
        "text": "Mujhe kal se high fever aur weakness lag rahi hai",
    },
    {
        "id": "hg_02",
        "expected_lang": "hi",
        "voice": "hi-IN-MadhurNeural",
        "text": "Mere bete ko subah se cough hai aur Dolo tablet di hai",
    },
    {
        "id": "mr_01",
        "expected_lang": "mr",
        "voice": "mr-IN-AarohiNeural",
        "text": "मला कालपासून ताप आणि अंगदुखी होत आहे",
    },
    {
        "id": "mr_02",
        "expected_lang": "mr",
        "voice": "mr-IN-ManoharNeural",
        "text": "माझ्या आईला दोन दिवसांपासून खोकला आणि थकवा जाणवत आहे",
    },
    {
        "id": "en_01",
        "expected_lang": "en",
        "voice": "en-IN-NeerjaExpressiveNeural",
        "text": "I have had a mild fever and body ache since yesterday evening",
    },
    {
        "id": "en_02",
        "expected_lang": "en",
        "voice": "en-IN-PrabhatNeural",
        "text": "My grandfather is seventy years old and has dizziness today",
    },
]


async def synth_mp3(text: str, voice: str) -> bytes:
    comm = edge_tts.Communicate(text, voice)
    chunks = []
    async for chunk in comm.stream():
        if chunk["type"] == "audio":
            chunks.append(chunk["data"])
    return b"".join(chunks)


def run_benchmark():
    settings = get_settings()
    if not settings.GROQ_API_KEY:
        raise RuntimeError("GROQ_API_KEY missing; cannot run live Groq Whisper benchmark.")

    raw_client = Groq(api_key=settings.GROQ_API_KEY)
    client = TestClient(app)

    modes = {
        "raw_groq_baseline": [],
        "awaaz_auto_detect": [],
        "awaaz_hint_locked": [],
    }

    for item in BENCHMARK_CORPUS:
        audio_bytes = asyncio.run(synth_mp3(item["text"], item["voice"]))

        # A) Raw Groq Whisper Baseline (no medical prompt, no Urdu->Hindi rescue)
        t0 = time.perf_counter()
        raw_res = raw_client.audio.transcriptions.create(
            file=(f"{item['id']}.mp3", audio_bytes, "audio/mpeg"),
            model="whisper-large-v3",
            response_format="verbose_json",
        )
        lat_raw = round((time.perf_counter() - t0) * 1000.0, 1)
        raw_text = (getattr(raw_res, "text", "") or "").strip()
        raw_lang_raw = (getattr(raw_res, "language", "") or "").lower()
        wer_a, cer_a = compute_wer_cer(item["text"], raw_text)
        modes["raw_groq_baseline"].append({
            "id": item["id"],
            "expected_lang": item["expected_lang"],
            "raw_whisper_lang": raw_lang_raw,
            "urdu_leaked": bool(_URDU_RE.search(raw_text)),
            "wer": wer_a,
            "cer": cer_a,
            "latency_ms": lat_raw,
            "transcript": raw_text,
        })

        # B) SevaSetu Awaaz Auto-Detect Pipeline (/api/voice/transcribe)
        t1 = time.perf_counter()
        resp_auto = client.post(
            "/api/voice/transcribe",
            files={"file": (f"{item['id']}.mp3", audio_bytes, "audio/mpeg")},
            data={"language": "auto"},
        )
        lat_auto = round((time.perf_counter() - t1) * 1000.0, 1)
        meta_auto = resp_auto.json()
        auto_text = meta_auto.get("text", "")
        wer_b, cer_b = compute_wer_cer(item["text"], auto_text)
        modes["awaaz_auto_detect"].append({
            "id": item["id"],
            "expected_lang": item["expected_lang"],
            "detected_lang": meta_auto.get("detected_language"),
            "lang_correct": meta_auto.get("detected_language") == item["expected_lang"],
            "urdu_leaked": bool(_URDU_RE.search(auto_text)),
            "wer": wer_b,
            "cer": cer_b,
            "latency_ms": lat_auto,
            "transcript": auto_text,
        })

        # C) SevaSetu Awaaz Explicit Language Hint Pipeline (/api/voice/transcribe)
        t2 = time.perf_counter()
        resp_hint = client.post(
            "/api/voice/transcribe",
            files={"file": (f"{item['id']}.mp3", audio_bytes, "audio/mpeg")},
            data={"language": item["expected_lang"]},
        )
        lat_hint = round((time.perf_counter() - t2) * 1000.0, 1)
        meta_hint = resp_hint.json()
        hint_text = meta_hint.get("text", "")
        wer_c, cer_c = compute_wer_cer(item["text"], hint_text)
        modes["awaaz_hint_locked"].append({
            "id": item["id"],
            "expected_lang": item["expected_lang"],
            "detected_lang": meta_hint.get("detected_language"),
            "lang_correct": meta_hint.get("detected_language") == item["expected_lang"],
            "urdu_leaked": bool(_URDU_RE.search(hint_text)),
            "wer": wer_c,
            "cer": cer_c,
            "latency_ms": lat_hint,
            "transcript": hint_text,
        })

    summary = {}
    for mode_name, rows in modes.items():
        avg_wer = round(sum(r["wer"] for r in rows) / len(rows), 4)
        avg_cer = round(sum(r["cer"] for r in rows) / len(rows), 4)
        avg_lat = round(sum(r["latency_ms"] for r in rows) / len(rows), 1)
        urdu_leaks = sum(1 for r in rows if r["urdu_leaked"])
        lang_acc = None
        if "lang_correct" in rows[0]:
            lang_acc = round(sum(1 for r in rows if r["lang_correct"]) / len(rows), 4)
        summary[mode_name] = {
            "clips": len(rows),
            "avg_wer": avg_wer,
            "avg_cer": avg_cer,
            "avg_latency_ms": avg_lat,
            "urdu_leaks": urdu_leaks,
            "lang_accuracy": lang_acc,
        }

    out = {"summary": summary, "details": modes}
    out_path = BACKEND_DIR / "tests" / "benchmark_results.json"
    out_path.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    run_benchmark()
