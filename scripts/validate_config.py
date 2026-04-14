"""
validate_config.py
验证配置文件和运行环境
"""

import sys
from pathlib import Path

# 添加 src 目录到路径
sys.path.insert(0, str(Path(__file__).parent.parent / 'src'))

from utils.config_loader import load_yaml_config, validate_config


def check_python_deps():
    """检查 Python 依赖"""
    print("=" * 50)
    print("检查 Python 依赖...")
    print("=" * 50)

    deps = [
        ('opencv-python', 'cv2'),
        ('numpy', 'numpy'),
        ('onnxruntime', 'onnxruntime'),
        ('pygame', 'pygame'),
        ('pyyaml', 'yaml'),
        ('loguru', 'loguru'),
        ('websocket-client', 'websocket'),
    ]

    all_ok = True
    for package, module in deps:
        try:
            __import__(module)
            print(f"  ✅ {package}")
        except ImportError:
            print(f"  ❌ {package} - 未安装，运行: pip install {package}")
            all_ok = False

    return all_ok


def check_camera():
    """检查摄像头"""
    print("\n" + "=" * 50)
    print("检查摄像头...")
    print("=" * 50)

    try:
        import cv2
        cap = cv2.VideoCapture(0)
        if cap.isOpened():
            print("  ✅ 摄像头 0 可用")
            # 读取一帧
            ret, frame = cap.read()
            if ret:
                h, w = frame.shape[:2]
                print(f"  ✅ 摄像头读取正常，分辨率: {w}x{h}")
            cap.release()
            return True
        else:
            print("  ⚠️ 摄像头 0 无法打开（可能被其他程序占用）")
            return False
    except Exception as e:
        print(f"  ❌ 摄像头检查失败: {e}")
        return False


def check_config():
    """检查配置文件"""
    print("\n" + "=" * 50)
    print("检查配置文件...")
    print("=" * 50)

    script_dir = Path(__file__).parent
    project_root = script_dir.parent

    configs = {
        'detection': project_root / 'config' / 'detection_config.yaml',
        'alert': project_root / 'config' / 'alert_config.yaml',
        'ui': project_root / 'config' / 'ui_config.yaml',
    }

    all_ok = True
    for name, path in configs.items():
        if path.exists():
            print(f"  ✅ {name}: {path}")
            try:
                config = load_yaml_config(path)
                print(f"     配置项数: {len(config)}")
            except Exception as e:
                print(f"     ❌ 配置加载失败: {e}")
                all_ok = False
        else:
            print(f"  ❌ {name}: {path} - 文件不存在")
            all_ok = False

    # 验证主配置
    det_config_path = project_root / 'config' / 'detection_config.yaml'
    if det_config_path.exists():
        try:
            config = load_yaml_config(det_config_path)
            validate_config(config)
            print("  ✅ 配置验证通过")
        except ValueError as e:
            print(f"  ❌ 配置验证失败:\n{e}")
            all_ok = False

    return all_ok


def check_model():
    """检查模型文件"""
    print("\n" + "=" * 50)
    print("检查模型文件...")
    print("=" * 50)

    script_dir = Path(__file__).parent
    project_root = script_dir.parent
    models_dir = project_root / 'models'

    model_path = models_dir / 'yolov8n-face.onnx'

    if model_path.exists():
        size_mb = model_path.stat().st_size / 1024 / 1024
        print(f"  ✅ 模型已存在: {model_path} ({size_mb:.1f} MB)")
        return True
    else:
        print(f"  ⚠️ 模型文件不存在: {model_path}")
        print(f"     请运行: python scripts/download_models.py")
        return False


def main():
    print("\n" + "=" * 50)
    print("司机疲劳驾驶检测系统 - 环境验证")
    print("=" * 50 + "\n")

    deps_ok = check_python_deps()
    cam_ok = check_camera()
    config_ok = check_config()
    model_ok = check_model()

    print("\n" + "=" * 50)
    print("验证结果汇总")
    print("=" * 50)
    print(f"  Python 依赖: {'✅' if deps_ok else '⚠️ 部分缺失'}")
    print(f"  摄像头:      {'✅' if cam_ok else '⚠️ 不可用'}")
    print(f"  配置文件:    {'✅' if config_ok else '❌ 有错误'}")
    print(f"  ONNX 模型:  {'✅' if model_ok else '⚠️ 需下载'}")
    print("=" * 50)

    if deps_ok and config_ok:
        print("\n🚀 可以运行: python src/main.py")
    else:
        print("\n⚠️ 请先解决上述问题后再运行")


if __name__ == '__main__':
    main()
