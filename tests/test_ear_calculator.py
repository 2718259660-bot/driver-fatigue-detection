"""
test_ear_calculator.py - EAR 计算器单元测试
"""

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent / 'src'))

from algorithm.ear_calculator import EARCalculator


def test_ear_calculate():
    """测试 EAR 计算逻辑"""
    calc = EARCalculator(threshold=0.25)

    # 睁眼状态
    ear_open = 0.30
    assert calc.calculate(ear_open) == ear_open

    # 闭眼状态
    ear_closed = 0.10
    assert calc.calculate(ear_closed) == ear_closed

    print("✅ test_ear_calculate 通过")


def test_ear_is_closed():
    """测试闭眼判定"""
    calc = EARCalculator(threshold=0.25)

    assert calc.is_closed(0.15) == True   # 闭眼
    assert calc.is_closed(0.30) == False  # 睁眼

    print("✅ test_ear_is_closed 通过")


def test_ear_open_ratio():
    """测试睁眼比例"""
    calc = EARCalculator(threshold=0.25)

    # 全睁
    ratio = calc.get_open_ratio(0.35)
    assert 0.9 <= ratio <= 1.0

    # 全闭
    ratio = calc.get_open_ratio(0.05)
    assert 0.0 <= ratio <= 0.2

    print("✅ test_ear_open_ratio 通过")


if __name__ == '__main__':
    test_ear_calculate()
    test_ear_is_closed()
    test_ear_open_ratio()
    print("\n✅ 所有测试通过！")
