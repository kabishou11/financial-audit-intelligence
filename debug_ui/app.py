from __future__ import annotations

import base64
import json
import shutil
import tempfile
from pathlib import Path

from fastapi import FastAPI, File, UploadFile
from fastapi.responses import HTMLResponse

from app.debug_runner import run_single_image_debug

app = FastAPI(title="附件识别单图调试页")
TMP_ROOT = Path(__file__).resolve().parent / ".tmp"
TMP_ROOT.mkdir(parents=True, exist_ok=True)


def _page_html(result: dict | None = None, error: str = "", image_data_url: str = "") -> str:
    result_json = json.dumps(result, ensure_ascii=False, indent=2) if result else ""
    summary = ""
    classification = ""
    candidate_rows = ""
    issues_html = ""

    if result:
        visual = result.get("visual_analysis", {})
        raw_outputs = result.get("raw_outputs", {})
        summary = visual.get("evidence_summary") or "暂无判断依据摘要。"
        classification = json.dumps(
            {
                "attachment_type": result.get("attachment_type"),
                "attachment_description": result.get("attachment_description"),
                "classification_basis": result.get("classification_basis"),
            },
            ensure_ascii=False,
            indent=2,
        )
        for item in raw_outputs.get("candidate_rules", []):
            candidate_rows += (
                "<tr>"
                f"<td>{item.get('attachment_type', '')}</td>"
                f"<td>{item.get('score', '')}</td>"
                f"<td>{item.get('alias_hits', '')}</td>"
                f"<td>{item.get('field_anchor_hits', '')}</td>"
                f"<td>{item.get('seal_signature_hits', '')}</td>"
                "</tr>"
            )
        if not candidate_rows:
            candidate_rows = "<tr><td colspan='5'>暂无候选规则</td></tr>"

        issues = result.get("issues", [])
        if issues:
            issues_html = "".join(
                f"<li><pre>{json.dumps(item, ensure_ascii=False, indent=2)}</pre></li>"
                for item in issues
            )
        else:
            issues_html = "<li>当前图片未命中审计问题。</li>"

    return f"""
<!doctype html>
<html lang="zh-CN">
<head>
  <meta charset="utf-8" />
  <title>附件识别单图调试页</title>
  <style>
    body {{ font-family: "Microsoft YaHei", sans-serif; margin: 24px; background: #f7f8fb; color: #1f2937; }}
    h1, h2 {{ margin: 0 0 12px; }}
    .card {{ background: #fff; border: 1px solid #e5e7eb; border-radius: 12px; padding: 16px; margin-bottom: 16px; }}
    .grid {{ display: grid; grid-template-columns: 1fr 1fr; gap: 16px; }}
    pre {{ white-space: pre-wrap; word-break: break-word; background: #111827; color: #f9fafb; padding: 12px; border-radius: 8px; overflow-x: auto; }}
    table {{ width: 100%; border-collapse: collapse; }}
    th, td {{ border: 1px solid #d1d5db; padding: 8px; text-align: left; font-size: 14px; }}
    th {{ background: #f3f4f6; }}
    .error {{ color: #b91c1c; font-weight: 700; }}
    .muted {{ color: #6b7280; }}
    button {{ background: #111827; color: white; padding: 10px 18px; border: none; border-radius: 8px; cursor: pointer; }}
  </style>
</head>
<body>
  <div class="card">
    <h1>附件识别单图调试页</h1>
    <p class="muted">用于本地调试和汇报展示，不并入主 FastAPI 服务。</p>
    <form action="/analyze" method="post" enctype="multipart/form-data">
      <input type="file" name="image" accept=".jpg,.jpeg,.png,.bmp,.webp,.tif,.tiff" required />
      <button type="submit">开始分析</button>
    </form>
    <p class="error">{error}</p>
  </div>

  <div class="grid">
    <div class="card">
      <h2>原图预览</h2>
      {"<img src='" + image_data_url + "' style='max-width:100%; border-radius:8px; border:1px solid #d1d5db;' />" if image_data_url else "<p class='muted'>暂无图片预览。</p>"}
    </div>
    <div class="card">
      <h2>最终分类</h2>
      <pre>{classification}</pre>
    </div>
  </div>

  <div class="grid">
    <div class="card">
      <h2>判断依据摘要</h2>
      <pre>{summary}</pre>
    </div>
    <div class="card">
      <h2>补强结果</h2>
      <pre>{json.dumps((result or {}).get("visual_analysis", {}).get("signatures_and_seals", {}), ensure_ascii=False, indent=2) if result else ""}</pre>
    </div>
  </div>

  <div class="card">
    <h2>候选规则 Top-K</h2>
    <table>
      <thead>
        <tr>
          <th>附件类型</th>
          <th>总分</th>
          <th>别名命中</th>
          <th>字段锚点命中</th>
          <th>签章线索命中</th>
        </tr>
      </thead>
      <tbody>{candidate_rows}</tbody>
    </table>
  </div>

  <div class="grid">
    <div class="card">
      <h2>审计问题</h2>
      <ul>{issues_html}</ul>
    </div>
    <div class="card">
      <h2>完整输出</h2>
      <pre>{result_json}</pre>
    </div>
  </div>
</body>
</html>
"""


@app.get("/", response_class=HTMLResponse)
def home() -> HTMLResponse:
    return HTMLResponse(_page_html())


@app.post("/analyze", response_class=HTMLResponse)
async def analyze(image: UploadFile = File(...)) -> HTMLResponse:
    suffix = Path(image.filename or "uploaded.png").suffix or ".png"
    temp_dir = Path(tempfile.mkdtemp(prefix="audit_debug_", dir=str(TMP_ROOT)))
    temp_path = temp_dir / f"uploaded{suffix}"
    try:
        image_bytes = await image.read()
        temp_path.write_bytes(image_bytes)
        result = run_single_image_debug(temp_path)
        mime = "image/png"
        if suffix.lower() in {".jpg", ".jpeg"}:
            mime = "image/jpeg"
        elif suffix.lower() == ".webp":
            mime = "image/webp"
        elif suffix.lower() == ".bmp":
            mime = "image/bmp"
        image_data_url = f"data:{mime};base64,{base64.b64encode(image_bytes).decode('utf-8')}"
        return HTMLResponse(_page_html(result=result, image_data_url=image_data_url))
    except Exception as exc:  # noqa: BLE001
        return HTMLResponse(_page_html(error=str(exc)), status_code=500)
    finally:
        shutil.rmtree(temp_dir, ignore_errors=True)
