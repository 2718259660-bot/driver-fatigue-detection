"""
YAML 配置文件加载工具
"""

import yaml
from pathlib import Path
from typing import Any, Dict


def load_yaml_config(path: Path) -> Dict[str, Any]:
    """
    加载 YAML 配置文件
    :param path: 配置文件路径
    :return: 配置字典
    """
    path = Path(path)
    if not path.exists():
        raise FileNotFoundError(f"配置文件不存在: {path}")

    with open(path, "r", encoding="utf-8") as f:
        config = yaml.safe_load(f)

    return config if config else {}


def validate_config(config: Dict[str, Any]) -> None:
    """
    验证配置完整性
    :param config: 配置字典
    :raises ValueError: 配置缺少必填字段时抛出
    """
    errors = []

    # 必填顶层字段
    required_fields = {
        'camera': dict,
        'model_path': str,
        'detection': dict,
        'fatigue_thresholds': dict,
        'weights': dict
    }

    for field, expected_type in required_fields.items():
        if field not in config:
            errors.append(f"缺少必填配置项: {field}")
        elif not isinstance(config[field], expected_type):
            errors.append(f"配置项 {field} 类型错误，期望 {expected_type.__name__}")

    # 检测参数验证
    if 'detection' in config:
        det = config['detection']
        if 'confidence_threshold' not in det:
            errors.append("缺少 detection.confidence_threshold")
        if 'nms_threshold' not in det:
            errors.append("缺少 detection.nms_threshold")

    if errors:
        raise ValueError("配置验证失败:\n" + "\n".join(f"  - {e}" for e in errors))
