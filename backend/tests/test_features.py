"""新增能力的单元测试：IoU 跟踪器、API Key / 限流中间件。"""

from fastapi.testclient import TestClient

from app.core.config import settings
from app.main import _RATE_WINDOW, app
from app.services.video_jobs import IoUTracker


def test_tracker_assigns_ids_and_counts_crossing():
    tracker = IoUTracker(line_y=0.5)
    outs = []
    # 同一辆自行车从上往下移动，中心点逐帧 +8px，最终越过 y=50% 计数线
    for top in range(0, 44, 8):
        outs.append(tracker.update([{"bbox": [0, top, 20, top + 20], "confidence": 0.9}], 100))
    assert all(out[0]["track_id"] == 1 for out in outs)
    assert tracker.unique_tracks == 1
    assert tracker.crossings == 1


def test_tracker_creates_new_track_for_far_object():
    tracker = IoUTracker(line_y=0.5)
    first = tracker.update([{"bbox": [0, 0, 20, 20], "confidence": 0.9}], 100)
    second = tracker.update([{"bbox": [300, 300, 320, 320], "confidence": 0.9}], 100)
    assert first[0]["track_id"] == 1
    assert second[0]["track_id"] == 2
    assert tracker.unique_tracks == 2


def test_api_key_required_when_enabled(monkeypatch):
    monkeypatch.setattr(settings, "api_key", "secret-key")
    client = TestClient(app)
    assert client.get("/api/health").status_code == 200
    assert client.get("/api/models/evaluation").status_code == 401
    ok = client.get("/api/models/evaluation", headers={"X-API-Key": "secret-key"})
    assert ok.status_code == 200


def test_rate_limit_returns_429(monkeypatch):
    monkeypatch.setattr(settings, "upload_rate_limit", 2)
    _RATE_WINDOW.clear()
    client = TestClient(app, raise_server_exceptions=False)
    # 不进入生命周期、没有检测器也能命中限流：前两次放行（可能 500），第三次一定 429
    client.post("/api/detect/frame", files={"file": ("f.jpg", b"x", "image/jpeg")})
    client.post("/api/detect/frame", files={"file": ("f.jpg", b"x", "image/jpeg")})
    third = client.post("/api/detect/frame", files={"file": ("f.jpg", b"x", "image/jpeg")})
    assert third.status_code == 429
    _RATE_WINDOW.clear()
