# 单图调试展示页

本目录用于本地调试单张图片的识别过程，便于展示：

- 原图
- 视觉识别原始结果
- 签章/签名补强结果
- 候选规则 Top-K
- 最终分类、要素、问题
- 判断依据摘要

## 启动方式

在项目根目录执行：

```powershell
venv\Scripts\python.exe -m uvicorn debug_ui.app:app --host 127.0.0.1 --port 8510
```

然后在浏览器打开：

```text
http://127.0.0.1:8510
```

## 说明

- 该页面仅用于本地调试和汇报展示
- 不并入主 FastAPI 服务
- 上传的临时文件会写入 `debug_ui/.tmp/`
