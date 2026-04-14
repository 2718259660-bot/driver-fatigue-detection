# models 目录

此目录存放 ONNX 模型文件。

## 下载模型

运行以下命令下载预训练模型：

```bash
python scripts/download_models.py
```

## 需要的模型文件

- `yolov8n-face.onnx` — YOLOv8n 人脸检测 ONNX 模型（约 6MB）

## 手动下载

如果自动下载失败，请手动从以下地址下载：

1. 访问 https://huggingface.co/onnx-models/yolov8n-face
2. 下载 `yolov8n.onnx`
3. 重命名为 `yolov8n-face.onnx` 并放入此目录
