import io
import pytest

from PIL import Image, ImageDraw

from app.services.image_quality_service import ImageQualityService
from app.services.rag_service import rag_service
from app.services.redis_service import RedisVitalsService
from app.services.reminder_service import ReminderService


def _png_bytes(img: Image.Image) -> bytes:
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


@pytest.mark.unit
def test_vitals_partial_fusion_batch_and_tachycardia_alert():
    uid = "ci_vitals_user"
    r1 = RedisVitalsService.cache_live_vital(
        user_id=uid,
        vital_payload={"heart_rate": 78},
        device_name="Noise ColorFit Pro 5",
        source_type="wearable_ble",
    )
    assert r1["vitals"]["heart_rate"] == 78
    assert r1["sensor_status"]["heart_rate"]["supported_on_device"] is True
    assert r1["sensor_status"]["blood_pressure"]["supported_on_device"] is False

    r2 = RedisVitalsService.cache_live_vital(
        user_id=uid,
        vital_payload={"spo2": 97},
        device_name="Noise ColorFit Pro 5",
        source_type="on_demand_spo2",
    )
    assert r2["vitals"]["heart_rate"] == 78
    assert r2["vitals"]["spo2"] == 97

    r3 = RedisVitalsService.cache_live_vital(
        user_id=uid,
        vital_payload={"heart_rate": 134},
        device_name="Noise ColorFit Pro 5",
    )
    assert len(r3["alerts"]) > 0
    assert r3["alerts"][0]["severity"] == "CRITICAL"

    batch_res = RedisVitalsService.ingest_wearable_batch(
        user_id=uid,
        device_name="Noise ColorFit Pro 5",
        batch=[
            {"timestamp": "2026-09-24T14:10:00Z", "heart_rate": 72, "spo2": 98},
            {"timestamp": "2026-09-24T14:20:00Z", "heart_rate": 74, "spo2": 97},
        ],
    )
    assert batch_res["status"] == "success"
    assert batch_res["points_ingested"] == 2
    assert RedisVitalsService.get_live_vitals(uid)["vitals"]["heart_rate"] == 74


@pytest.mark.integration
def test_vitals_api_endpoints(client):
    r_stream = client.post(
        "/api/vitals/live-stream",
        json={"user_id": "ci_api_vitals", "heart_rate": 80, "spo2": 98},
    )
    assert r_stream.status_code == 200
    assert r_stream.json()["vitals"]["heart_rate"] == 80

    r_live = client.get("/api/vitals/live/ci_api_vitals")
    assert r_live.status_code == 200
    assert r_live.json()["vitals"]["spo2"] == 98

    r_manual = client.post(
        "/api/vitals/manual-log",
        json={"user_id": "ci_api_vitals", "vital_name": "blood_pressure", "value": "120/80 mmHg"},
    )
    assert r_manual.status_code == 200
    assert r_manual.json()["status"] == "success"


@pytest.mark.unit
def test_reminder_service_parsing():
    assert ReminderService.check_reminder("What causes headaches?")["is_reminder"] is False

    sound = ReminderService.check_reminder("set notification sound")
    assert sound["is_reminder"] is True
    assert sound["reminder"]["play_immediately"] is True

    sec = ReminderService.check_reminder("remind me to drink water in 30 seconds")
    assert sec["is_reminder"] is True
    assert sec["reminder"]["duration_seconds"] == 30
    assert "Hydration" in sec["reminder"]["title"]

    mins = ReminderService.check_reminder("set nebulisation reminder in 5 minutes")
    assert mins["is_reminder"] is True
    assert mins["reminder"]["duration_seconds"] == 300
    assert "Nebulisation" in mins["reminder"]["title"]

    hrs = ReminderService.check_reminder("tablet alarm after 2 hours")
    assert hrs["is_reminder"] is True
    assert hrs["reminder"]["duration_seconds"] == 7200


@pytest.mark.unit
def test_image_quality_service_clarity_checks():
    ok, _ = ImageQualityService.check_image_clarity(b"not-an-image")
    assert ok is False

    tiny = Image.new("RGB", (60, 60), color=(128, 128, 128))
    ok, msg = ImageQualityService.check_image_clarity(_png_bytes(tiny))
    assert ok is False and "small" in msg.lower()

    dark = Image.new("RGB", (300, 300), color=(5, 5, 5))
    ok, msg = ImageQualityService.check_image_clarity(_png_bytes(dark))
    assert ok is False and "dark" in msg.lower()

    blank = Image.new("RGB", (300, 300), color=(252, 252, 252))
    ok, msg = ImageQualityService.check_image_clarity(_png_bytes(blank))
    assert ok is False and "blank" in msg.lower()

    flat_gray = Image.new("RGB", (300, 300), color=(128, 128, 128))
    ok, msg = ImageQualityService.check_image_clarity(_png_bytes(flat_gray))
    assert ok is False and "blurry" in msg.lower()

    sharp = Image.new("RGB", (300, 300), color=(255, 255, 255))
    draw = ImageDraw.Draw(sharp)
    for x in range(20, 280, 20):
        draw.line([(x, 10), (x, 290)], fill=(0, 0, 0), width=2)
        draw.line([(10, x), (290, x)], fill=(0, 0, 0), width=2)
    ok, msg = ImageQualityService.check_image_clarity(_png_bytes(sharp))
    assert ok is True and msg == ""


@pytest.mark.integration
def test_rag_fallback_and_scheme_routes(client):
    rag_service.initialize_index([
        {
            "title": "Ayushman Bharat PM-JAY",
            "state": "All-India",
            "description": "Cashless ₹5 Lakh family coverage",
        },
        {
            "title": "MJPJAY Maharashtra",
            "state": "Maharashtra",
            "description": "State health coverage",
        },
    ])
    res_all = rag_service.search_schemes(query="Ayushman", state="All-India", top_k=5)
    assert len(res_all) == 1
    assert "Ayushman" in res_all[0]["title"]

    r_schemes = client.get("/api/schemes", params={"query": "Ayushman"})
    assert r_schemes.status_code == 200
    assert r_schemes.json()["total"] >= 1

    r_active = client.post("/api/pmjay/check-status", json={"id_number": "12345678", "id_type": "aadhaar"})
    assert r_active.status_code == 200
    assert r_active.json()["status"] == "Active"

    r_missing = client.post("/api/pmjay/check-status", json={"id_number": "12345679", "id_type": "aadhaar"})
    assert r_missing.status_code == 200
    assert r_missing.json()["status"] == "Not Found"
