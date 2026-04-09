from __future__ import annotations

from pathlib import Path
from typing import Any

from app.config import get_settings
from app.pipeline import VoucherAttachmentPipeline


def run_single_image_debug(image_path: str | Path) -> dict[str, Any]:
    path = Path(image_path).resolve()
    if not path.exists() or not path.is_file():
        raise FileNotFoundError(f"未找到图片文件: {path}")

    pipeline = VoucherAttachmentPipeline(get_settings())
    record = pipeline.process_single_image(path.parent, path)
    return {
        "source_file": record.source_file,
        "attachment_type": record.attachment_type,
        "attachment_description": record.attachment_description,
        "classification_basis": record.classification_basis,
        "selected_audit_elements": record.selected_audit_elements,
        "issues": [item.model_dump(mode="json") for item in record.issues],
        "visual_analysis": record.visual_analysis,
        "raw_outputs": record.raw_outputs,
    }
