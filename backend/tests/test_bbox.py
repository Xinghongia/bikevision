"""坐标转换测试：COCO xyxy -> YOLO 归一化。"""

from ml.scripts.prepare_hf_coco_bicycle import convert_box


def test_convert_center_box():
    result = convert_box([100, 50, 300, 250], width=400, height=500)
    assert result == (0.5, 0.3, 0.5, 0.4)


def test_convert_clips_out_of_bounds():
    result = convert_box([-10, -10, 200, 100], width=100, height=100)
    assert result == (0.5, 0.5, 1.0, 1.0)


def test_convert_rejects_tiny_box():
    assert convert_box([10, 10, 10.5, 10.5], width=100, height=100) is None
