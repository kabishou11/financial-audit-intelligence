# financial-audit-intelligence

AI-powered financial audit system for voucher element extraction, compliance checking, risk detection and audit recommendation generation based on RAG and LLM agents.

# audit-element-engine

三资监管凭证附件识别服务。

基于 FastAPI + Qwen(ModelScope OpenAI 兼容接口) 多模态模型，实现：

- 单张图片三层识别分类
- 单张图片审计要素提取
- 单张图片问题与建议生成
- 同一凭证单元的整凭证汇总识别与审计
- JSON 与 CSV 导出

当前分类结构为：

1. `Qwen` 多模态模型抽取视觉事实
2. 本地规则召回候选附件类型
3. `Qwen` 仅在候选集内做最终裁决

## 目录约定

- `app/`：核心代码
- `debug_ui/`：本地单图调试展示页
- `凭证附件/`：输入目录，每个子文件夹代表一个完整凭证单元
- `参考规则数据/`：规则与提示词目录
- `outputs/`：处理输出目录

注意：

- `参考规则数据/`
- `凭证附件/`
- `outputs/`
- `.env`

这些内容不应推送到公开仓库。

## 环境准备

项目环境约定：

- 只使用根目录下的 `venv/`
- 依赖通过 `requirements.txt` 安装

```powershell
python -m venv venv
venv\Scripts\python.exe -m pip install -r requirements.txt
```

然后复制 `.env.example` 为 `.env` 并填写模型配置。

## 终端跑批

全量处理全部凭证文件夹：

```powershell
venv\Scripts\python.exe -m app.cli --all
```

只处理指定文件夹：

```powershell
venv\Scripts\python.exe -m app.cli --folder "记67"
```

一次处理多个指定文件夹：

```powershell
venv\Scripts\python.exe -m app.cli --folder "记67" --folder "记68"
```

查看最近任务：

```powershell
venv\Scripts\python.exe -m app.cli --list-tasks
```

续跑指定任务：

```powershell
venv\Scripts\python.exe -m app.cli --task-id <task_id>
```

直接续跑最近任务：

```powershell
venv\Scripts\python.exe -m app.cli --resume-latest
```

## 跑单张图片

当前 CLI 和 API 的处理单位都是“文件夹”，不是“单张图片直传”。

推荐做法：

1. 在 `凭证附件/` 下新建一个临时文件夹
2. 把待测试图片单独放进该文件夹
3. 用 `--folder` 只处理这个文件夹

示例：

```powershell
mkdir 凭证附件\单图测试
copy "F:\tmp\test.jpg" "凭证附件\单图测试\test.jpg"
venv\Scripts\python.exe -m app.cli --folder "单图测试"
```

当前默认支持的图片格式：

- `.jpg`
- `.jpeg`
- `.png`
- `.bmp`
- `.webp`
- `.tif`
- `.tiff`

不支持 `pdf` 直接输入。

## 当前判断链路

当前系统按以下链路执行：

1. 多模态视觉识别
2. 本地规则召回
3. 候选内裁决
4. 审计要素提取
5. 审计问题生成

整凭证场景下，还会额外输出：

- `primary_attachment_type`
- `attachment_type_distribution`
- `evidence_chain`

## 本地调试展示页

如果你需要做单图调试或向领导演示单图识别过程，可单独启动本地调试展示页。

该展示页：

- 放在独立目录 `debug_ui/`
- 不并入主 FastAPI 服务
- 用于展示原图、视觉识别结果、签章补强结果、候选规则、最终分类、审计要素和审计问题

启动命令：

```powershell
venv\Scripts\python.exe -m uvicorn debug_ui.app:app --host 127.0.0.1 --port 8510
```

启动后在浏览器打开 `http://127.0.0.1:8510`，即可上传单张图片进行调试展示。

## 如需 API 服务

```powershell
venv\Scripts\python.exe -m uvicorn app.main:app --host 0.0.0.0 --port 8000
```

主要接口：

- `GET /health`
- `POST /api/v1/process/folder`
- `POST /api/v1/process/all`
- `GET /api/v1/tasks`
- `GET /api/v1/tasks/{task_id}`
- `GET /api/v1/tasks/{task_id}/result`
- `POST /api/v1/tasks/{task_id}/resume`
- `POST /api/v1/tasks/{task_id}/cancel`

## 输出文件

每个任务会在 `outputs/<task_id>/` 下生成：

- `task_state.json`
- `task.log`
- `single_images.json`
- `single_images.csv`
- `folder_summary.json`
- `folder_summary.csv`

## 当前优化点

本轮代码增强包括：

- 签章 / 签名补强层
- 高频附件类型规则召回增强
- 独立的本地调试展示页
- 判断依据摘要输出

## 关键配置

- `VISION_API_KEY` / `VISION_BASE_URL` / `VISION_MODEL`
- `MINIMAX_API_KEY` / `MINIMAX_BASE_URL` / `MINIMAX_MODEL`
- `CLASSIFIER_MODEL_SOURCE` / `CLASSIFIER_MODEL_NAME`
- `EXTRACTOR_MODEL_SOURCE` / `EXTRACTOR_MODEL_NAME`
- `AUDIT_MODEL_SOURCE` / `AUDIT_MODEL_NAME`
- `FOLDER_MODEL_SOURCE` / `FOLDER_MODEL_NAME`
- `RULES_EXCEL_PATH`
- `CLASSIFICATION_PROMPT_PATH`
- `VISUAL_ANALYSIS_PROMPT_PATH`
- `ALLOWED_IMAGE_EXTENSIONS`

## 说明

当前公开仓库仅保留代码、结构说明和运行方式。

不会包含：

- 真实凭证图片
- 真实输出结果
- 本地规则源文件内容
- `.env` 中的密钥和接口地址
