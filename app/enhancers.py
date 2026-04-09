from __future__ import annotations

import re
from pathlib import Path
from typing import Any

from PIL import Image

try:
    from rapidocr_onnxruntime import RapidOCR
except Exception:  # noqa: BLE001
    RapidOCR = None


SIGNATURE_ROLE_KEYWORDS = [
    "签字",
    "签名",
    "审批人",
    "批准人",
    "审核人",
    "复核人",
    "经办人",
    "负责人",
    "法定代表人",
    "负责人签字",
]

SEAL_KEYWORDS = [
    "公章",
    "财务专用章",
    "合同专用章",
    "发票专用章",
    "业务章",
    "印章",
    "盖章",
]


class VisualEvidenceEnhancer:
    def __init__(self) -> None:
        self._ocr_engine = None
        if RapidOCR is not None:
            try:
                self._ocr_engine = RapidOCR()
            except Exception:  # noqa: BLE001
                self._ocr_engine = None

    def enhance_signatures_and_seals(
        self,
        image_path: Path,
        visual_raw: dict[str, Any],
        normalized_signatures: dict[str, Any],
    ) -> tuple[dict[str, Any], list[dict[str, Any]], float, dict[str, Any]]:
        signatures = self._normalize_signatures(normalized_signatures)
        trace: list[dict[str, Any]] = []

        if signatures.get("has_official_seal"):
            trace.append({"source": "multimodal", "type": "seal", "decision": "positive"})
        if signatures.get("has_handwritten_signature"):
            trace.append({"source": "multimodal", "type": "signature", "decision": "positive"})

        ocr_payload = self._run_ocr(image_path)
        ocr_text = ocr_payload.get("text", "")
        ocr_lines = ocr_payload.get("lines", [])

        signature_hits = [keyword for keyword in SIGNATURE_ROLE_KEYWORDS if keyword in ocr_text]
        seal_hits = [keyword for keyword in SEAL_KEYWORDS if keyword in ocr_text]
        stamp_hint = self._detect_red_stamp_hint(image_path)
        handwriting_hint = self._detect_handwriting_hint(image_path)

        if signature_hits and not signatures.get("has_handwritten_signature"):
            signatures["has_handwritten_signature"] = True
            role_labels = self._collect_role_labels(ocr_lines)
            signatures["signature_details"] = signatures.get("signature_details") or [
                {
                    "signer_name": "无法辨认",
                    "role_label": " / ".join(role_labels) if role_labels else signature_hits[0],
                    "location": "待人工复核",
                }
            ]
            trace.append(
                {
                    "source": "ocr",
                    "type": "signature",
                    "decision": "positive",
                    "keywords": signature_hits,
                }
            )

        if seal_hits and not signatures.get("has_official_seal"):
            signatures["has_official_seal"] = True
            signatures["seal_details"] = signatures.get("seal_details") or [
                {
                    "seal_text": " / ".join(seal_hits),
                    "seal_type": "其他",
                }
            ]
            trace.append(
                {
                    "source": "ocr",
                    "type": "seal",
                    "decision": "positive",
                    "keywords": seal_hits,
                }
            )

        if stamp_hint["detected"] and not signatures.get("has_official_seal"):
            signatures["has_official_seal"] = True
            signatures["seal_details"] = signatures.get("seal_details") or [
                {
                    "seal_text": "图像检测到红章样式区域",
                    "seal_type": "其他",
                }
            ]
            trace.append(
                {
                    "source": "image_heuristic",
                    "type": "seal",
                    "decision": "positive",
                    "red_ratio": stamp_hint["red_ratio"],
                }
            )

        if handwriting_hint["detected"] and not signatures.get("has_handwritten_signature") and signature_hits:
            signatures["has_handwritten_signature"] = True
            signatures["signature_details"] = signatures.get("signature_details") or [
                {
                    "signer_name": "无法辨认",
                    "role_label": signature_hits[0],
                    "location": "疑似底部签批栏",
                }
            ]
            trace.append(
                {
                    "source": "image_heuristic",
                    "type": "signature",
                    "decision": "positive",
                    "dark_ratio": handwriting_hint["dark_ratio"],
                }
            )

        if signatures.get("has_official_seal") and stamp_hint["detected"]:
            signatures["has_digital_signature_image"] = signatures.get("has_digital_signature_image") or True

        confidence = self._estimate_confidence(trace, signatures)
        debug_payload = {
            "ocr_text": ocr_text[:2000],
            "ocr_lines": ocr_lines[:30],
            "red_stamp_hint": stamp_hint,
            "handwriting_hint": handwriting_hint,
            "signature_keyword_hits": signature_hits,
            "seal_keyword_hits": seal_hits,
            "multimodal_summary": visual_raw.get("signatures_and_seals"),
        }
        return signatures, trace, confidence, debug_payload

    @staticmethod
    def build_evidence_summary(
        visual_result: dict[str, Any],
        candidate_rules: list[tuple[Any, dict[str, float]]] | None = None,
    ) -> str:
        parts: list[str] = []
        signatures = visual_result.get("signatures_and_seals") or {}
        if signatures.get("has_official_seal"):
            parts.append("检测到盖章相关证据")
        if signatures.get("has_handwritten_signature"):
            parts.append("检测到签名或签批相关证据")

        content_summary = visual_result.get("content_summary")
        if content_summary:
            parts.append(f"内容摘要为：{content_summary}")

        entities = visual_result.get("key_entities") or {}
        entity_keys = [key for key, value in entities.items() if value]
        if entity_keys:
            parts.append(f"提取到关键字段：{', '.join(entity_keys[:6])}")

        if candidate_rules:
            top_rule, top_details = candidate_rules[0]
            parts.append(f"候选类型首位为“{top_rule.attachment_type}”，召回分数 {top_details.get('score', 0)}")

        return "；".join(parts)

    @staticmethod
    def _normalize_signatures(signatures: dict[str, Any]) -> dict[str, Any]:
        payload = signatures.copy() if isinstance(signatures, dict) else {}
        payload.setdefault("has_official_seal", False)
        payload.setdefault("seal_details", [])
        payload.setdefault("has_handwritten_signature", False)
        payload.setdefault("signature_details", [])
        payload.setdefault("has_digital_signature_image", False)
        return payload

    def _run_ocr(self, image_path: Path) -> dict[str, Any]:
        if self._ocr_engine is None:
            return {"text": "", "lines": []}
        try:
            result = self._ocr_engine(str(image_path))
        except Exception:  # noqa: BLE001
            return {"text": "", "lines": []}

        if not result:
            return {"text": "", "lines": []}

        maybe_lines = result[0] if isinstance(result, tuple) and result else result
        lines: list[str] = []
        if isinstance(maybe_lines, list):
            for item in maybe_lines:
                text = self._extract_ocr_text(item)
                if text:
                    lines.append(text)
        return {"text": "\n".join(lines), "lines": lines}

    @staticmethod
    def _extract_ocr_text(item: Any) -> str:
        if isinstance(item, str):
            return item.strip()
        if isinstance(item, (list, tuple)):
            for value in item[::-1]:
                if isinstance(value, str) and value.strip():
                    return value.strip()
                if isinstance(value, (list, tuple)) and value and isinstance(value[0], str):
                    return value[0].strip()
        return ""

    @staticmethod
    def _collect_role_labels(ocr_lines: list[str]) -> list[str]:
        labels: list[str] = []
        for line in ocr_lines:
            for keyword in SIGNATURE_ROLE_KEYWORDS:
                if keyword in line and keyword not in labels:
                    labels.append(keyword)
        return labels[:4]

    @staticmethod
    def _detect_red_stamp_hint(image_path: Path) -> dict[str, Any]:
        try:
            with Image.open(image_path) as image:
                rgb = image.convert("RGB")
                width, height = rgb.size
                crop = rgb.crop((int(width * 0.55), int(height * 0.55), width, height))
                pixels = list(crop.getdata())
        except Exception:  # noqa: BLE001
            return {"detected": False, "red_ratio": 0.0}

        if not pixels:
            return {"detected": False, "red_ratio": 0.0}

        red_pixels = 0
        for red, green, blue in pixels:
            if red > 150 and green < 120 and blue < 120 and red > green + 25 and red > blue + 25:
                red_pixels += 1
        red_ratio = red_pixels / len(pixels)
        return {"detected": red_ratio >= 0.005, "red_ratio": round(red_ratio, 4)}

    @staticmethod
    def _detect_handwriting_hint(image_path: Path) -> dict[str, Any]:
        try:
            with Image.open(image_path) as image:
                gray = image.convert("L")
                width, height = gray.size
                crop = gray.crop((0, int(height * 0.6), width, height))
                pixels = list(crop.getdata())
        except Exception:  # noqa: BLE001
            return {"detected": False, "dark_ratio": 0.0}

        if not pixels:
            return {"detected": False, "dark_ratio": 0.0}

        dark_pixels = sum(1 for value in pixels if value < 110)
        dark_ratio = dark_pixels / len(pixels)
        return {"detected": dark_ratio >= 0.08, "dark_ratio": round(dark_ratio, 4)}

    @staticmethod
    def _estimate_confidence(trace: list[dict[str, Any]], signatures: dict[str, Any]) -> float:
        score = 0.2
        for item in trace:
            if item["source"] == "multimodal":
                score += 0.35
            elif item["source"] == "ocr":
                score += 0.25
            elif item["source"] == "image_heuristic":
                score += 0.15
        if signatures.get("has_official_seal") and signatures.get("has_handwritten_signature"):
            score += 0.1
        return min(round(score, 2), 0.99)


def normalize_hint_text(value: str) -> str:
    return re.sub(r"\s+", "", value or "").lower()
