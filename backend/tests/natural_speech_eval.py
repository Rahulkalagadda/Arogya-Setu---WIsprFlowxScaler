"""
Reproducible Natural-Speech Evaluation Framework for SevaSetu Awaaz.

Evaluates locally stored, explicitly consented, non-patient recordings across:
- Marathi regional accents
- Hindi regional accents
- Hinglish (with separate script-aware Devanagari vs Roman WER)
- Marathish (Marathi-English code-switching)
- Indian English
- Short vs long utterances, natural pauses, speaking speeds, and background noise

Safety & Privacy Guarantees:
1. Requires every manifest entry to set consent_confirmed=True and contains_patient_data=False.
2. Refuses external STT provider uploads unless BOTH --allow-external-upload is explicitly
   passed AND authorized_for_external_stt=True on each clip. Defaults strictly to local STT / dry validation.
3. Measures WER, CER, script-aware Hinglish WER, language detection accuracy, mean/median/p95 latency,
   and failure rate consistently across providers.
"""

import argparse
from collections import defaultdict
import json
from pathlib import Path
import re
import statistics
import sys
import time
from typing import Any, Dict, List, Optional, Tuple

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.services.transliteration_service import devanagari_to_hinglish

_PUNCT_RE = re.compile(r"[^\w\u0900-\u097F\u0600-\u06FF\s]")

_SPOKEN_NUM_MAP = {
    "zero": "0",
    "one": "1",
    "two": "2",
    "three": "3",
    "four": "4",
    "five": "5",
    "six": "6",
    "seven": "7",
    "eight": "8",
    "nine": "9",
    "ten": "10",
    "twenty": "20",
    "thirty": "30",
    "forty": "40",
    "fifty": "50",
    "sixty": "60",
    "seventy": "70",
    "eighty": "80",
    "ninety": "90",
}


def normalize_eval_text(text: str, normalize_numbers: bool = True) -> str:
    clean = _PUNCT_RE.sub(" ", (text or "").lower())
    tokens = clean.split()
    if normalize_numbers:
        tokens = [_SPOKEN_NUM_MAP.get(t, t) for t in tokens]
    return " ".join(tokens)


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
            curr[j] = min(prev[j] + 1, curr[j - 1] + 1, prev[j - 1] + cost)
        prev = curr
    return prev[m]


def compute_metrics(ref: str, hyp: str) -> Tuple[float, float]:
    ref_norm = normalize_eval_text(ref)
    hyp_norm = normalize_eval_text(hyp)
    ref_words = ref_norm.split()
    hyp_words = hyp_norm.split()
    wer = _levenshtein(ref_words, hyp_words) / max(1, len(ref_words))

    ref_chars = list(ref_norm.replace(" ", ""))
    hyp_chars = list(hyp_norm.replace(" ", ""))
    cer = _levenshtein(ref_chars, hyp_chars) / max(1, len(ref_chars))
    return round(wer, 4), round(cer, 4)


def compute_script_aware_hinglish_wer(ref_roman: str, hyp: str) -> float:
    """Compare Romanized Hinglish references cleanly even when ASR emits Devanagari."""
    hyp_roman = devanagari_to_hinglish(hyp or "")
    wer, _ = compute_metrics(ref_roman, hyp_roman)
    return wer


def validate_manifest_entry(item: Dict[str, Any], base_dir: Path, allow_external: bool) -> None:
    clip_id = item.get("id", "<unknown>")
    if not item.get("consent_confirmed", False):
        raise PermissionError(f"Clip {clip_id}: explicit consent_confirmed=true is mandatory.")
    if item.get("contains_patient_data", True):
        raise PermissionError(f"Clip {clip_id}: real patient data is strictly prohibited.")
    if allow_external and not item.get("authorized_for_external_stt", False):
        raise PermissionError(
            f"Clip {clip_id}: external STT upload blocked unless authorized_for_external_stt=true."
        )
    audio_path = (base_dir / item["file_path"]).resolve()
    if not audio_path.exists():
        raise FileNotFoundError(f"Clip {clip_id}: local audio file not found at {audio_path}")


def _aggregate_rows(rows: List[Dict[str, Any]]) -> Dict[str, Any]:
    total = len(rows)
    ok_rows = [r for r in rows if not r.get("failed")]
    failed_count = total - len(ok_rows)
    latencies = [r["latency_ms"] for r in ok_rows]
    hg_scores = [r["hinglish_script_aware_wer"] for r in ok_rows if r.get("hinglish_script_aware_wer") is not None]
    lang_matches = [r["lang_correct"] for r in ok_rows if r.get("lang_correct") is not None]

    sorted_lats = sorted(latencies)
    p95_idx = min(len(sorted_lats) - 1, int(0.95 * len(sorted_lats))) if sorted_lats else 0

    return {
        "clips": total,
        "succeeded": len(ok_rows),
        "failed": failed_count,
        "failure_rate": round(failed_count / max(1, total), 4),
        "avg_wer": round(sum(r["wer"] for r in ok_rows) / max(1, len(ok_rows)), 4) if ok_rows else None,
        "avg_cer": round(sum(r["cer"] for r in ok_rows) / max(1, len(ok_rows)), 4) if ok_rows else None,
        "avg_hinglish_script_aware_wer": round(sum(hg_scores) / len(hg_scores), 4) if hg_scores else None,
        "lang_detection_accuracy": round(sum(1 for x in lang_matches if x) / len(lang_matches), 4) if lang_matches else None,
        "mean_latency_ms": round(statistics.mean(latencies), 1) if latencies else None,
        "median_latency_ms": round(statistics.median(latencies), 1) if latencies else None,
        "p95_latency_ms": round(sorted_lats[p95_idx], 1) if sorted_lats else None,
    }


def run_evaluation(
    manifest_path: Path,
    provider: str = "local_vexyl",
    allow_external_upload: bool = False,
    dry_run: bool = False,
    output_path: Optional[Path] = None,
) -> Dict[str, Any]:
    entries = json.loads(manifest_path.read_text(encoding="utf-8"))
    base_dir = manifest_path.parent

    if provider == "groq_awaaz" and not allow_external_upload and not dry_run:
        raise PermissionError(
            "Refusing external Groq STT upload without explicit --allow-external-upload confirmation."
        )

    client = None
    if not dry_run:
        from fastapi.testclient import TestClient
        from app.main import app

        client = TestClient(app)

    results: List[Dict[str, Any]] = []
    for item in entries:
        validate_manifest_entry(item, base_dir, allow_external=(provider == "groq_awaaz" and not dry_run))
        clip_id = item["id"]
        expected_lang = item.get("language_hint", "auto")
        if dry_run:
            # Validates consent flags, local file existence, and normalization math without network STT
            hyp = item["reference_text"]
            det_lang = expected_lang if expected_lang != "auto" else "hi"
            wer, cer = compute_metrics(item["reference_text"], hyp)
            hg_wer = (
                compute_script_aware_hinglish_wer(item["reference_text_hinglish"], hyp)
                if item.get("reference_text_hinglish")
                else None
            )
            results.append({
                "id": clip_id,
                "style": item.get("style"),
                "noise_condition": item.get("noise_condition"),
                "speaking_speed": item.get("speaking_speed"),
                "utterance_length": item.get("utterance_length"),
                "has_natural_pauses": bool(item.get("has_natural_pauses")),
                "failed": False,
                "wer": wer,
                "cer": cer,
                "hinglish_script_aware_wer": hg_wer,
                "lang_correct": True if expected_lang != "auto" else None,
                "latency_ms": 0.0,
                "detected_language": det_lang,
                "transcript": hyp,
            })
            continue

        audio_path = (base_dir / item["file_path"]).resolve()
        audio_bytes = audio_path.read_bytes()
        mime = "audio/wav" if audio_path.suffix.lower() == ".wav" else "audio/mpeg"
        t0 = time.perf_counter()
        try:
            resp = client.post(
                "/api/voice/transcribe",
                files={"file": (audio_path.name, audio_bytes, mime)},
                data={"language": expected_lang},
            )
            lat_ms = round((time.perf_counter() - t0) * 1000.0, 1)
            if resp.status_code != 200:
                raise RuntimeError(f"HTTP {resp.status_code}")
            payload = resp.json()
            hyp = payload.get("original_text") or payload.get("text") or ""
            det_lang = payload.get("detected_language")
            wer, cer = compute_metrics(item["reference_text"], hyp)
            hg_wer = (
                compute_script_aware_hinglish_wer(item["reference_text_hinglish"], hyp)
                if item.get("reference_text_hinglish")
                else None
            )
            results.append({
                "id": clip_id,
                "style": item.get("style"),
                "noise_condition": item.get("noise_condition"),
                "speaking_speed": item.get("speaking_speed"),
                "utterance_length": item.get("utterance_length"),
                "has_natural_pauses": bool(item.get("has_natural_pauses")),
                "failed": False,
                "wer": wer,
                "cer": cer,
                "hinglish_script_aware_wer": hg_wer,
                "lang_correct": (det_lang == expected_lang) if expected_lang in ("hi", "mr", "en") else None,
                "latency_ms": lat_ms,
                "detected_language": det_lang,
                "transcript": hyp,
            })
        except Exception as err:
            lat_ms = round((time.perf_counter() - t0) * 1000.0, 1)
            results.append({
                "id": clip_id,
                "style": item.get("style"),
                "noise_condition": item.get("noise_condition"),
                "speaking_speed": item.get("speaking_speed"),
                "utterance_length": item.get("utterance_length"),
                "has_natural_pauses": bool(item.get("has_natural_pauses")),
                "failed": True,
                "error": str(err),
                "latency_ms": lat_ms,
            })

    by_style: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
    by_noise: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
    for row in results:
        if row.get("style"):
            by_style[str(row["style"])].append(row)
        if row.get("noise_condition"):
            by_noise[str(row["noise_condition"])].append(row)

    report = {
        "provider": provider,
        "dry_run": dry_run,
        "overall": _aggregate_rows(results),
        "by_style": {k: _aggregate_rows(v) for k, v in by_style.items()},
        "by_noise": {k: _aggregate_rows(v) for k, v in by_noise.items()},
        "details": results,
    }
    if output_path:
        output_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description="SevaSetu Awaaz Natural-Speech Evaluation Runner")
    parser.add_argument("--manifest", type=Path, required=True, help="Path to consented natural-speech JSON manifest")
    parser.add_argument("--provider", choices=["local_vexyl", "groq_awaaz"], default="local_vexyl")
    parser.add_argument(
        "--allow-external-upload",
        action="store_true",
        help="Explicit authorization required before uploading consented non-patient clips to external STT",
    )
    parser.add_argument("--dry-run", action="store_true", help="Validate consent & file structure without running STT")
    parser.add_argument("--output", type=Path, default=BACKEND_DIR / "tests" / "natural_speech_results.json")
    args = parser.parse_args()

    report = run_evaluation(
        manifest_path=args.manifest,
        provider=args.provider,
        allow_external_upload=args.allow_external_upload,
        dry_run=args.dry_run,
        output_path=args.output,
    )
    print(json.dumps(report["overall"], ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
