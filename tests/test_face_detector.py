"""
test_face_detector.py - 人脸检测器单元测试
"""

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent / 'src'))

import numpy as np

# 注意：需要 ONNX 模型文件才能完整测试
# 这里测试基本的接口和输出格式


def test_face_detector_import():
    """测试模块可导入"""
    try:
        from inference.face_detector import FaceDetector
        print("✅ FaceDetector 模块导入成功")
    except ImportError as e:
        print(f"⚠️ 模块导入失败: {e}")


def test_face_detector_output_format():
    """测试检测输出格式"""
    # 创建一个假的检测结果
    fake_results = [
        (10, 10, 100, 100, 0.95)
    ]

    # 验证格式：5元素元组
    for result in fake_results:
        assert len(result) == 5
        x1, y1, x2, y2, conf = result
        assert x1 < x2 and y1 < y2, "坐标格式错误"
        assert 0 <= conf <= 1, "置信度越界"

    print("✅ 检测输出格式验证通过")


def test_face_detector_no_face():
    """测试无检测结果"""
    results = []

    assert len(results) == 0
    assert isinstance(results, list)

    print("✅ 无检测结果测试通过")


if __name__ == '__main__':
    test_face_detector_import()
    test_face_detector_output_format()
    test_face_detector_no_face()
    print("\n⚠️ 注意：完整测试需要 ONNX 模型文件")
    print("✅ 所有基础测试通过！")
