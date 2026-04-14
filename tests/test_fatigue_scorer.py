"""
test_fatigue_scorer.py - 疲劳评分器单元测试
"""

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent / 'src'))

from algorithm.fatigue_scorer import FatigueScorer


def test_fatigue_scorer_output_range():
    """测试输出值在 0~1 范围内"""
    scorer = FatigueScorer(
        perclos_window_seconds=5.0,
        fps=30,
        weights={'perclos': 0.4, 'ear': 0.3, 'mar': 0.15, 'pitch': 0.15}
    )

    # 模拟多帧正常睁眼
    for _ in range(30):
        index = scorer.update(ear=0.30, mar=0.1, pitch=0.0)
        assert 0.0 <= index <= 1.0, f"疲劳指数越界: {index}"

    print("✅ test_fatigue_scorer_output_range 通过")


def test_fatigue_scorer_severe():
    """测试重度疲劳场景"""
    scorer = FatigueScorer(
        perclos_window_seconds=5.0,
        fps=30,
        weights={'perclos': 0.4, 'ear': 0.3, 'mar': 0.15, 'pitch': 0.15}
    )

    # 模拟闭眼状态（低EAR）
    for _ in range(30):
        index = scorer.update(ear=0.05, mar=0.8, pitch=40.0)
        assert 0.0 <= index <= 1.0

    # 连续闭眼应该产生高疲劳指数
    # 因为 PERCLOS 窗口被填满闭眼帧
    print(f"连续闭眼后疲劳指数: {index:.3f}")
    assert index > 0.5, "连续闭眼应该产生较高疲劳指数"

    print("✅ test_fatigue_scorer_severe 通过")


def test_fatigue_scorer_normal():
    """测试正常状态"""
    scorer = FatigueScorer(
        perclos_window_seconds=5.0,
        fps=30,
        weights={'perclos': 0.4, 'ear': 0.3, 'mar': 0.15, 'pitch': 0.15}
    )

    # 模拟正常睁眼
    for _ in range(30):
        index = scorer.update(ear=0.30, mar=0.1, pitch=5.0)

    print(f"正常睁眼疲劳指数: {index:.3f}")
    assert index < 0.5, "正常睁眼疲劳指数应低于阈值"

    print("✅ test_fatigue_scorer_normal 通过")


if __name__ == '__main__':
    test_fatigue_scorer_output_range()
    test_fatigue_scorer_severe()
    test_fatigue_scorer_normal()
    print("\n✅ 所有测试通过！")
