"""检测结果汇总测试。"""

from app.services.detection_service import summarize


def test_summarize_empty():
    assert summarize([]) == (0, 0.0, 0.0)


def test_summarize_values():
    detections = [
        {"confidence": 0.5},
        {"confidence": 0.9},
    ]
    count, avg, maximum = summarize(detections)
    assert count == 2
    assert abs(avg - 0.7) < 1e-9
    assert maximum == 0.9
