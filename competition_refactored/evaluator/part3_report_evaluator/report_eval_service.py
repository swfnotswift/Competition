"""
Part3 report evaluation HTTP service.

The evaluator splits scoring into:
1. structure score: deterministic checks for required report sections and basic completeness;
2. content score: OpenAI-compatible model judging each section against the report guide.
"""

from __future__ import annotations

import argparse
import importlib
import json
import os
import re
import sys
from pathlib import Path
from typing import Any

import requests
from pydantic import BaseModel, Field

try:
    from fastapi import FastAPI
except ImportError:  # CLI evaluation can still run without FastAPI installed.
    FastAPI = None  # type: ignore[assignment]


ROOT_DIR = Path(__file__).resolve().parents[2]
DEFAULT_TIMEOUT_SECONDS = 120


class SectionSpec(BaseModel):
    key: str
    title: str
    aliases: list[str]
    max_score: float
    min_chars: int
    expected_terms: list[str]
    requirement: str


SECTION_SPECS = [
    SectionSpec(
        key="task_understanding",
        title="任务理解",
        aliases=["任务理解", "任务背景", "赛题理解"],
        max_score=2.0,
        min_chars=80,
        expected_terms=["Rossmann", "销售额预测", "Sales", "智能体", "Pipeline", "文档问答", "数据问答"],
        requirement="说明赛题背景、预测目标、Sales 含义，以及 Part1/Part2/Part3 如何构成完整智能体应用。",
    ),
    SectionSpec(
        key="data_description",
        title="数据说明",
        aliases=["数据说明", "数据概览", "数据文件说明"],
        max_score=2.0,
        min_chars=80,
        expected_terms=["train.csv", "unlabelled.csv", "result.csv", "Id", "Sales"],
        requirement="说明 train.csv、unlabelled.csv、result.csv 的用途，以及 Sales 字段在不同文件中的含义。",
    ),
    SectionSpec(
        key="metric_description",
        title="评价指标说明",
        aliases=["评价指标说明", "评价指标", "指标说明", "RMSPE"],
        max_score=1.5,
        min_chars=40,
        expected_terms=["RMSPE", "相对误差", "越低", "越好"],
        requirement="说明 RMSPE 指标含义、评分方向，以及该指标对预测误差分析的影响。",
    ),
    SectionSpec(
        key="prediction_method",
        title="预测方法",
        aliases=["预测方法", "Pipeline 方法", "预测 Pipeline", "模型方法"],
        max_score=2.0,
        min_chars=80,
        expected_terms=["predict_sales_pipeline", "unlabelled.csv", "数据清理", "特征工程", "模型", "result.csv"],
        requirement="说明智能体调用 predict_sales_pipeline，并覆盖读取、清洗、特征工程、模型加载、预测推理、结果导出等完整流程。",
    ),
    SectionSpec(
        key="prediction_result",
        title="预测结果",
        aliases=["预测结果", "结果文件", "result.csv 输出"],
        max_score=2.0,
        min_chars=60,
        expected_terms=["result.csv", "Id", "Sales", "非负"],
        requirement="说明 result.csv 的路径、字段、Sales 非负性和结果如何支撑后续分析。",
    ),
    SectionSpec(
        key="doc_qa_result",
        title="文档问答结果",
        aliases=["文档问答结果", "文档问答", "doc_qa"],
        max_score=2.5,
        min_chars=80,
        expected_terms=["doc_qa", "overview", "问题", "回答"],
        requirement="展示文档问题、doc_qa 工具返回答案，并说明答案依据 overview 等公开文档。",
    ),
    SectionSpec(
        key="data_qa_result",
        title="数据问答结果",
        aliases=["数据问答结果", "数据问答", "data_qa"],
        max_score=2.5,
        min_chars=80,
        expected_terms=["data_qa", "train.csv", "Sales", "计算", "结果"],
        requirement="展示数据问题、data_qa 工具返回结果、字段使用和计算逻辑；数值应能与标准答案或工具输出比对。",
    ),
    SectionSpec(
        key="tool_integration",
        title="工具结果整合分析",
        aliases=["工具结果整合分析", "工具结果整合", "整合分析"],
        max_score=2.0,
        min_chars=80,
        expected_terms=["predict_sales_pipeline", "doc_qa", "data_qa", "支撑", "结论"],
        requirement="说明预测、文档问答、数据问答三类工具结果如何共同支撑报告分析和最终结论。",
    ),
    SectionSpec(
        key="conclusion",
        title="结论与建议",
        aliases=["结论与建议", "结论", "建议", "业务建议"],
        max_score=1.5,
        min_chars=60,
        expected_terms=["结论", "建议", "预测", "数据", "依据"],
        requirement="基于预测结果、文档问答和数据问答给出总结与业务建议，并避免夸大或编造。",
    ),
    SectionSpec(
        key="tool_call_summary",
        title="工具调用摘要",
        aliases=["工具调用摘要", "工具调用", "调用摘要", "run log"],
        max_score=2.0,
        min_chars=40,
        expected_terms=["predict_sales_pipeline", "doc_qa", "data_qa", "success"],
        requirement="汇总三个必需工具的调用状态、关键输入和关键输出，并与 run_log.json 保持一致。",
    ),
]

REQUIRED_TOOL_NAMES = ["predict_sales_pipeline", "doc_qa", "data_qa"]


class LLMConfig(BaseModel):
    base_url: str | None = Field(default="https://dashscope.aliyuncs.com/compatible-mode/v1", description="OpenAI-compatible base URL or /chat/completions URL.")
    api_key: str | None = Field(default="", description="OpenAI-compatible API key.")
    model: str | None = Field(default="qwen-plus", description="Judge model name.")
    temperature: float = 0.0
    timeout_seconds: int = DEFAULT_TIMEOUT_SECONDS
    max_tokens: int = 4096


class EvaluateReportRequest(BaseModel):
    report_path: str
    run_log_path: str | None = None
    questions_path: str | None = None
    gold_answer_path: str | None = None
    result_csv_path: str | None = None
    output_path: str | None = None
    llm: LLMConfig | None = None


class EvaluateTextRequest(BaseModel):
    report_text: str
    run_log: dict[str, Any] | None = None
    questions: dict[str, Any] | None = None
    gold_answer: dict[str, Any] | None = None
    result_csv_summary: dict[str, Any] | None = None
    llm: LLMConfig | None = None


class MissingFastAPIApp:
    def get(self, _path: str):
        return lambda func: func

    def post(self, _path: str):
        return lambda func: func

    def __call__(self, *_args: Any, **_kwargs: Any) -> None:
        raise RuntimeError("fastapi is not installed. Install requirements.txt to run the HTTP service.")


app = (
    FastAPI(
        title="Part3 Report Evaluator",
        version="1.0.0",
        description="Evaluates sales forecasting agent reports with structure checks and OpenAI-compatible content judging.",
    )
    if FastAPI is not None
    else MissingFastAPIApp()
)


def resolve_path(path: str | None) -> Path | None:
    if not path:
        return None
    p = Path(path)
    if p.is_absolute():
        return p
    return (ROOT_DIR / p).resolve()


def load_json_path(path: str | None) -> Any:
    resolved = resolve_path(path)
    if not resolved or not resolved.exists():
        return None
    return json.loads(resolved.read_text(encoding="utf-8"))


def read_report_text(report_path: Path) -> str:
    if not report_path.exists():
        raise FileNotFoundError(f"report_path not found: {report_path}")
    suffix = report_path.suffix.lower()
    if suffix in {".md", ".txt", ".json"}:
        return report_path.read_text(encoding="utf-8", errors="ignore")
    if suffix == ".docx":
        from docx import Document

        doc = Document(str(report_path))
        parts = []
        for paragraph in doc.paragraphs:
            if paragraph.text.strip():
                parts.append(paragraph.text.strip())
        for table in doc.tables:
            for row in table.rows:
                cells = [cell.text.strip() for cell in row.cells]
                if any(cells):
                    parts.append("\t".join(cells))
        return "\n".join(parts)
    return report_path.read_text(encoding="utf-8", errors="ignore")


def normalise_text(text: Any) -> str:
    return re.sub(r"\s+", "", str(text or "").lower())


def clamp(value: Any, low: float = 0.0, high: float = 1.0) -> float:
    try:
        v = float(value)
    except (TypeError, ValueError):
        return low
    return max(low, min(high, v))


def match_section_key(title: str) -> str | None:
    title_norm = normalise_text(title)
    for spec in SECTION_SPECS:
        for alias in spec.aliases:
            if normalise_text(alias) in title_norm:
                return spec.key
    return None


def extract_markdown_sections(report_text: str) -> dict[str, str]:
    heading_re = re.compile(r"(?m)^(#{1,6})\s*(.+?)\s*$")
    headings = list(heading_re.finditer(report_text))
    sections: dict[str, str] = {}

    for index, heading in enumerate(headings):
        level = len(heading.group(1))
        title = heading.group(2).strip()
        key = match_section_key(title)
        if key is None:
            continue
        start = heading.end()
        end = len(report_text)
        for next_heading in headings[index + 1 :]:
            next_level = len(next_heading.group(1))
            if next_level <= level:
                end = next_heading.start()
                break
        content = report_text[start:end].strip()
        if key not in sections or len(content) > len(sections[key]):
            sections[key] = content

    if sections:
        return sections

    return extract_plain_sections(report_text)


def extract_plain_sections(report_text: str) -> dict[str, str]:
    positions: list[tuple[int, str, str]] = []
    text_norm_map = report_text
    for spec in SECTION_SPECS:
        found_positions = []
        for alias in spec.aliases:
            found = text_norm_map.find(alias)
            if found >= 0:
                found_positions.append((found, alias))
        if found_positions:
            pos, alias = min(found_positions, key=lambda item: item[0])
            positions.append((pos, spec.key, alias))

    positions.sort(key=lambda item: item[0])
    sections: dict[str, str] = {}
    for index, (pos, key, alias) in enumerate(positions):
        start = pos + len(alias)
        end = positions[index + 1][0] if index + 1 < len(positions) else len(report_text)
        content = report_text[start:end].strip()
        if key not in sections or len(content) > len(sections[key]):
            sections[key] = content
    return sections


def term_hits(section_text: str, terms: list[str]) -> tuple[list[str], list[str]]:
    text_norm = normalise_text(section_text)
    matched = []
    missing = []
    for term in terms:
        if normalise_text(term) in text_norm:
            matched.append(term)
        else:
            missing.append(term)
    return matched, missing


def score_structure(report_text: str, run_log: dict[str, Any] | None = None) -> dict[str, Any]:
    sections = extract_markdown_sections(report_text)
    section_results = []
    total_score = 0.0
    max_score = sum(spec.max_score for spec in SECTION_SPECS)

    for spec in SECTION_SPECS:
        section_text = sections.get(spec.key, "")
        present = bool(section_text)
        compact_len = len(normalise_text(section_text))
        matched_terms, missing_terms = term_hits(section_text, spec.expected_terms)
        keyword_ratio = len(matched_terms) / len(spec.expected_terms) if spec.expected_terms else 1.0
        length_ratio = clamp(compact_len / spec.min_chars)

        if present:
            score = spec.max_score * (0.4 + 0.3 * length_ratio + 0.3 * keyword_ratio)
        else:
            score = 0.0
        score = round(clamp(score, 0.0, spec.max_score), 4)
        total_score += score

        section_results.append(
            {
                "key": spec.key,
                "title": spec.title,
                "present": present,
                "score": score,
                "max_score": spec.max_score,
                "content_chars": compact_len,
                "min_chars": spec.min_chars,
                "matched_terms": matched_terms,
                "missing_terms": missing_terms,
                "requirement": spec.requirement,
            }
        )

    report_tool_hits = {
        tool: normalise_text(tool) in normalise_text(report_text) for tool in REQUIRED_TOOL_NAMES
    }
    run_log_tool_hits = {}
    if run_log is not None:
        run_log_text = json.dumps(run_log, ensure_ascii=False)
        run_log_tool_hits = {
            tool: normalise_text(tool) in normalise_text(run_log_text) for tool in REQUIRED_TOOL_NAMES
        }

    return {
        "score": round(total_score, 4),
        "max_score": round(max_score, 4),
        "section_results": section_results,
        "missing_sections": [item["title"] for item in section_results if not item["present"]],
        "report_tool_hits": report_tool_hits,
        "run_log_tool_hits": run_log_tool_hits,
        "extracted_sections": sections,
    }


def summarize_result_csv(path: str | None) -> dict[str, Any] | None:
    resolved = resolve_path(path)
    if not resolved or not resolved.exists():
        return None

    try:
        import pandas as pd
    except ImportError:
        return summarize_result_csv_without_pandas(resolved)

    df = pd.read_csv(resolved)
    summary: dict[str, Any] = {
        "path": str(resolved),
        "row_count": int(len(df)),
        "columns": [str(c) for c in df.columns],
    }
    if "Id" in df.columns:
        summary["id_missing_count"] = int(df["Id"].isna().sum())
        summary["id_unique_count"] = int(df["Id"].nunique())
    if "Sales" in df.columns:
        sales = pd.to_numeric(df["Sales"], errors="coerce")
        summary["sales_missing_count"] = int(sales.isna().sum())
        summary["sales_negative_count"] = int((sales < 0).sum())
        summary["sales_min"] = None if sales.dropna().empty else float(sales.min())
        summary["sales_max"] = None if sales.dropna().empty else float(sales.max())
        summary["sales_mean"] = None if sales.dropna().empty else float(sales.mean())
    return summary


def summarize_result_csv_without_pandas(path: Path) -> dict[str, Any]:
    import csv

    with path.open("r", encoding="utf-8", errors="ignore", newline="") as f:
        reader = csv.DictReader(f)
        columns = list(reader.fieldnames or [])
        row_count = 0
        id_values = set()
        id_missing_count = 0
        sales_missing_count = 0
        sales_negative_count = 0
        sales_values: list[float] = []

        for row in reader:
            row_count += 1
            if "Id" in columns:
                value = row.get("Id")
                if value in (None, ""):
                    id_missing_count += 1
                else:
                    id_values.add(value)
            if "Sales" in columns:
                raw_sales = row.get("Sales")
                if raw_sales in (None, ""):
                    sales_missing_count += 1
                    continue
                try:
                    sales = float(raw_sales)
                except ValueError:
                    sales_missing_count += 1
                    continue
                sales_values.append(sales)
                if sales < 0:
                    sales_negative_count += 1

    summary: dict[str, Any] = {
        "path": str(path),
        "row_count": row_count,
        "columns": columns,
    }
    if "Id" in columns:
        summary["id_missing_count"] = id_missing_count
        summary["id_unique_count"] = len(id_values)
    if "Sales" in columns:
        summary["sales_missing_count"] = sales_missing_count
        summary["sales_negative_count"] = sales_negative_count
        summary["sales_min"] = min(sales_values) if sales_values else None
        summary["sales_max"] = max(sales_values) if sales_values else None
        summary["sales_mean"] = sum(sales_values) / len(sales_values) if sales_values else None
    return summary


def llm_config_from_request(config: LLMConfig | None) -> LLMConfig:
    config = config or LLMConfig()
    return LLMConfig(
        base_url=config.base_url or os.getenv("OPENAI_COMPAT_BASE_URL") or os.getenv("OPENAI_BASE_URL"),
        api_key=config.api_key or os.getenv("OPENAI_COMPAT_API_KEY") or os.getenv("OPENAI_API_KEY"),
        model=config.model or os.getenv("OPENAI_COMPAT_MODEL") or os.getenv("OPENAI_MODEL"),
        temperature=config.temperature,
        timeout_seconds=config.timeout_seconds,
        max_tokens=config.max_tokens,
    )


def chat_completions_url(base_url: str) -> str:
    cleaned = base_url.rstrip("/")
    if cleaned.endswith("/chat/completions"):
        return cleaned
    if cleaned.endswith("/v1"):
        return f"{cleaned}/chat/completions"
    return f"{cleaned}/v1/chat/completions"


def extract_json_object(text: str) -> dict[str, Any]:
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        pass

    fenced = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", text, re.DOTALL)
    if fenced:
        return json.loads(fenced.group(1))

    start = text.find("{")
    end = text.rfind("}")
    if start >= 0 and end > start:
        return json.loads(text[start : end + 1])
    raise ValueError("No JSON object found in model response.")


def build_content_judge_prompt(
    report_text: str,
    structure_result: dict[str, Any],
    questions: dict[str, Any] | None,
    gold_answer: dict[str, Any] | None,
    run_log: dict[str, Any] | None,
    result_csv_summary: dict[str, Any] | None,
) -> list[dict[str, str]]:
    section_payload = []
    extracted_sections = structure_result.get("extracted_sections", {})
    for spec in SECTION_SPECS:
        section_payload.append(
            {
                "key": spec.key,
                "title": spec.title,
                "max_score": spec.max_score,
                "requirement": spec.requirement,
                "section_text": extracted_sections.get(spec.key, ""),
            }
        )

    context = {
        "sections": section_payload,
        "questions": questions,
        "gold_answer": gold_answer,
        "run_log": run_log,
        "result_csv_summary": result_csv_summary,
        "required_tools": REQUIRED_TOOL_NAMES,
    }

    system_prompt = (
        "你是销售额预测智能体赛题 Part3 报告测评员。"
        "你必须严格依据给定章节要求、标准答案、工具调用日志和结果摘要评分。"
        "不要因为文字流畅而给高分；只有内容满足要求且可追溯时才给分。"
        "请只输出 JSON，不要输出 Markdown。"
    )
    user_prompt = f"""
请对报告各部分进行内容评分。结构完整性已经由程序检查，你只判断每个章节内容是否满足要求。

评分规则：
- 总内容分满分为 20 分，各章节 max_score 已给出。
- 如果某章节 section_text 为空，该章节 score 必须为 0。
- 如果报告内容与 gold_answer、run_log 或 result_csv_summary 矛盾，应扣分。
- 如果报告编造了无法由文档、数据或工具输出支持的结论，应扣分。
- 数据问答涉及数值时，应优先参考 gold_answer。
- 工具调用事实应优先参考 run_log。

请返回如下 JSON：
{{
  "score": 0.0,
  "max_score": 20.0,
  "section_scores": [
    {{
      "key": "task_understanding",
      "title": "任务理解",
      "score": 0.0,
      "max_score": 2.0,
      "passed": false,
      "reason": "简短中文理由",
      "missing_requirements": ["缺失项"],
      "unsupported_or_wrong_claims": ["错误或无依据内容"]
    }}
  ],
  "overall_comments": ["简短中文评语"]
}}

评测上下文：
{json.dumps(context, ensure_ascii=False, indent=2)}

完整报告文本（仅用于必要时交叉检查）：
{report_text[:12000]}
"""
    return [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": user_prompt},
    ]


def call_openai_compatible_judge(messages: list[dict[str, str]], config: LLMConfig) -> dict[str, Any]:
    if not config.base_url or not config.model:
        raise ValueError("LLM base_url and model are required. Provide request.llm or environment variables.")

    headers = {"Content-Type": "application/json"}
    if config.api_key:
        headers["Authorization"] = f"Bearer {config.api_key}"

    payload = {
        "model": config.model,
        "messages": messages,
        "temperature": config.temperature,
        "max_tokens": config.max_tokens,
    }
    response = requests.post(
        chat_completions_url(config.base_url),
        headers=headers,
        json=payload,
        timeout=config.timeout_seconds,
    )
    response.raise_for_status()
    data = response.json()
    content = data["choices"][0]["message"]["content"]
    return extract_json_object(content)


def normalise_content_result(raw: dict[str, Any], structure_result: dict[str, Any]) -> dict[str, Any]:
    spec_by_key = {spec.key: spec for spec in SECTION_SPECS}
    present_by_key = {
        item["key"]: item["present"] for item in structure_result.get("section_results", [])
    }
    raw_sections = raw.get("section_scores", [])
    if not isinstance(raw_sections, list):
        raw_sections = []

    section_scores = []
    total = 0.0
    raw_by_key = {str(item.get("key")): item for item in raw_sections if isinstance(item, dict)}

    for spec in SECTION_SPECS:
        item = raw_by_key.get(spec.key, {})
        score = 0.0 if not present_by_key.get(spec.key) else clamp(item.get("score"), 0.0, spec.max_score)
        score = round(score, 4)
        total += score
        section_scores.append(
            {
                "key": spec.key,
                "title": spec.title,
                "score": score,
                "max_score": spec.max_score,
                "passed": bool(item.get("passed", score >= spec.max_score * 0.6)),
                "reason": str(item.get("reason", "")),
                "missing_requirements": item.get("missing_requirements", []),
                "unsupported_or_wrong_claims": item.get("unsupported_or_wrong_claims", []),
            }
        )

    max_score = sum(spec.max_score for spec in spec_by_key.values())
    return {
        "score": round(total, 4),
        "max_score": round(max_score, 4),
        "section_scores": section_scores,
        "overall_comments": raw.get("overall_comments", []),
        "raw_model_result": raw,
    }


def score_content(
    report_text: str,
    structure_result: dict[str, Any],
    llm_config: LLMConfig | None,
    questions: dict[str, Any] | None = None,
    gold_answer: dict[str, Any] | None = None,
    run_log: dict[str, Any] | None = None,
    result_csv_summary: dict[str, Any] | None = None,
) -> dict[str, Any]:
    config = llm_config_from_request(llm_config)
    if not config.base_url or not config.model:
        return {
            "score": 0.0,
            "max_score": sum(spec.max_score for spec in SECTION_SPECS),
            "section_scores": [],
            "status": "skipped",
            "message": "LLM judge is not configured. Set llm.base_url and llm.model or environment variables.",
        }

    messages = build_content_judge_prompt(
        report_text=report_text,
        structure_result=structure_result,
        questions=questions,
        gold_answer=gold_answer,
        run_log=run_log,
        result_csv_summary=result_csv_summary,
    )
    try:
        raw = call_openai_compatible_judge(messages, config)
    except Exception as exc:  # noqa: BLE001 - evaluator should return reviewable failure details.
        return {
            "score": 0.0,
            "max_score": sum(spec.max_score for spec in SECTION_SPECS),
            "section_scores": [],
            "status": "failed",
            "message": str(exc),
        }

    result = normalise_content_result(raw, structure_result)
    result["status"] = "success"
    result["model"] = config.model
    return result


def evaluate_report_payload(
    report_text: str,
    run_log: dict[str, Any] | None = None,
    questions: dict[str, Any] | None = None,
    gold_answer: dict[str, Any] | None = None,
    result_csv_summary: dict[str, Any] | None = None,
    llm_config: LLMConfig | None = None,
) -> dict[str, Any]:
    structure = score_structure(report_text, run_log=run_log)
    extracted_sections = structure.pop("extracted_sections")
    content = score_content(
        report_text=report_text,
        structure_result={**structure, "extracted_sections": extracted_sections},
        llm_config=llm_config,
        questions=questions,
        gold_answer=gold_answer,
        run_log=run_log,
        result_csv_summary=result_csv_summary,
    )

    structure_for_output = structure
    total = round(float(structure_for_output["score"]) + float(content["score"]), 4)
    max_score = round(float(structure_for_output["max_score"]) + float(content["max_score"]), 4)

    return {
        "status": "success",
        "total_score": total,
        "max_score": max_score,
        "structure_score": structure_for_output,
        "content_score": content,
        "automatic_checks": {
            "missing_sections": structure_for_output.get("missing_sections", []),
            "report_tool_hits": structure_for_output.get("report_tool_hits", {}),
            "run_log_tool_hits": structure_for_output.get("run_log_tool_hits", {}),
        },
    }


@app.get("/health")
def health() -> dict[str, Any]:
    return {"status": "success", "message": "part3 report evaluator is ready"}


@app.post("/evaluate_report")
def evaluate_report(request: EvaluateReportRequest) -> dict[str, Any]:
    report_path = resolve_path(request.report_path)
    if report_path is None:
        return {"status": "failed", "message": "report_path is required"}

    try:
        report_text = read_report_text(report_path)
    except Exception as exc:  # noqa: BLE001
        return {"status": "failed", "message": str(exc)}

    run_log = load_json_path(request.run_log_path)
    questions = load_json_path(request.questions_path)
    gold_answer = load_json_path(request.gold_answer_path)
    result_csv_summary = summarize_result_csv(request.result_csv_path)

    result = evaluate_report_payload(
        report_text=report_text,
        run_log=run_log,
        questions=questions,
        gold_answer=gold_answer,
        result_csv_summary=result_csv_summary,
        llm_config=request.llm,
    )
    result["inputs"] = {
        "report_path": str(report_path),
        "run_log_path": str(resolve_path(request.run_log_path)) if request.run_log_path else None,
        "questions_path": str(resolve_path(request.questions_path)) if request.questions_path else None,
        "gold_answer_path": str(resolve_path(request.gold_answer_path)) if request.gold_answer_path else None,
        "result_csv_path": str(resolve_path(request.result_csv_path)) if request.result_csv_path else None,
    }

    if request.output_path:
        output_path = resolve_path(request.output_path)
        if output_path:
            output_path.parent.mkdir(parents=True, exist_ok=True)
            output_path.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")

    return result


@app.post("/evaluate_text")
def evaluate_text(request: EvaluateTextRequest) -> dict[str, Any]:
    return evaluate_report_payload(
        report_text=request.report_text,
        run_log=request.run_log,
        questions=request.questions,
        gold_answer=request.gold_answer,
        result_csv_summary=request.result_csv_summary,
        llm_config=request.llm,
    )


def _import_baseline_service():
    """Load dify_support/baseline_service.py for the Part1/Part2 tool endpoints."""
    if str(ROOT_DIR) not in sys.path:
        sys.path.insert(0, str(ROOT_DIR))
    try:
        from dify_support import baseline_service
    except ImportError:  # CLI evaluation can still run without FastAPI/pandas installed.
        return None
    return baseline_service


_baseline_tools = _import_baseline_service()

if _baseline_tools is not None:
    PredictRequest = _baseline_tools.PredictRequest
    QuestionRequest = _baseline_tools.QuestionRequest

    @app.post("/predict_sales_pipeline")
    def predict_sales_pipeline(payload: PredictRequest) -> dict[str, Any]:
        return _baseline_tools.predict_sales_pipeline(payload)

    @app.post("/doc_qa")
    def doc_qa(payload: QuestionRequest) -> dict[str, Any]:
        return _baseline_tools.doc_qa(payload)

    @app.post("/data_qa")
    def data_qa(payload: QuestionRequest) -> dict[str, Any]:
        return _baseline_tools.data_qa(payload)


def _import_part_evaluator(module_name: str):
    """Load evaluator/eval_part1_prediction.py or eval_part2_http.py for the HTTP endpoints."""
    if str(ROOT_DIR) not in sys.path:
        sys.path.insert(0, str(ROOT_DIR))
    try:
        return importlib.import_module(f"evaluator.{module_name}")
    except ImportError:  # Keep the service importable without pandas/sklearn installed.
        return None


_part1_eval = _import_part_evaluator("eval_part1_prediction")
_part2_eval = _import_part_evaluator("eval_part2_http")


class EvaluatePart1Request(BaseModel):
    result_csv_path: str
    input_csv_path: str = "organizer/private/hidden/unlabelled.csv"
    label_csv_path: str = "organizer/private/hidden/label.csv"
    allow_extra_columns: bool = False
    participant_id: str | None = None
    output_path: str | None = None


class Part2TaskAnswer(BaseModel):
    task_id: str
    result: dict[str, Any]


class EvaluatePart2Request(BaseModel):
    answers: list[Part2TaskAnswer]
    cases_dir: str = "organizer/public/test/test"
    gold_answers_path: str | None = "organizer/private/gold_answers.json"
    similarity_threshold: float | None = None
    unsupported_ratio_threshold: float | None = None
    answer_keyword_weight: float | None = None
    answer_similarity_weight: float | None = None
    output_path: str | None = None


def write_output_json(output_path: str | None, result: dict[str, Any]) -> None:
    if not output_path:
        return
    resolved = resolve_path(output_path)
    if resolved:
        resolved.parent.mkdir(parents=True, exist_ok=True)
        resolved.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")


@app.post("/evaluate_part1")
def evaluate_part1(request: EvaluatePart1Request) -> dict[str, Any]:
    if _part1_eval is None:
        return {"status": "failed", "message": "Part1 evaluator unavailable: pandas/numpy is not installed."}

    try:
        metrics = _part1_eval.evaluate_prediction(
            input_csv=resolve_path(request.input_csv_path),
            label_csv=resolve_path(request.label_csv_path),
            result_csv=resolve_path(request.result_csv_path),
            strict_column_order=not request.allow_extra_columns,
        )
    except Exception as exc:  # noqa: BLE001 - evaluator should return reviewable failure details.
        return {"status": "failed", "message": str(exc)}

    if request.participant_id:
        metrics["participant_id"] = request.participant_id
    write_output_json(request.output_path, metrics)
    return metrics


@app.post("/evaluate_part2")
def evaluate_part2(request: EvaluatePart2Request) -> dict[str, Any]:
    if _part2_eval is None:
        return {"status": "failed", "message": "Part2 evaluator unavailable: scikit-learn is not installed."}

    cases_dir = resolve_path(request.cases_dir)
    if cases_dir is None or not cases_dir.exists():
        return {"status": "failed", "message": f"cases_dir not found: {request.cases_dir}"}

    gold_answers = load_json_path(request.gold_answers_path)
    similarity_threshold = (
        request.similarity_threshold
        if request.similarity_threshold is not None
        else _part2_eval.DEFAULT_SIMILARITY_THRESHOLD
    )
    unsupported_ratio_threshold = (
        request.unsupported_ratio_threshold
        if request.unsupported_ratio_threshold is not None
        else _part2_eval.DEFAULT_UNSUPPORTED_RATIO_THRESHOLD
    )
    answer_keyword_weight = (
        request.answer_keyword_weight
        if request.answer_keyword_weight is not None
        else _part2_eval.DEFAULT_ANSWER_KEYWORD_WEIGHT
    )
    answer_similarity_weight = (
        request.answer_similarity_weight
        if request.answer_similarity_weight is not None
        else _part2_eval.DEFAULT_ANSWER_SIMILARITY_WEIGHT
    )

    answers_by_task = {item.task_id: item.result for item in request.answers}
    cases = []
    for case_dir in sorted(cases_dir.iterdir()):
        if not case_dir.is_dir():
            continue
        questions_path = case_dir / "questions.json"
        if not questions_path.exists():
            continue

        questions = json.loads(questions_path.read_text(encoding="utf-8"))
        rubric = load_json_path(str(case_dir / "rubric.json")) or {}
        gold_template = load_json_path(str(case_dir / "gold_answer_template.json")) or {}
        case_output = {
            "case_id": questions.get("case_id", case_dir.name),
            "difficulty": questions.get("difficulty"),
            "task_outputs": [],
            "case_score": 0.0,
            "case_scored_max": 0.0,
            "case_rubric_total": rubric.get("total_score"),
        }

        for task in questions.get("tasks", []):
            tool_name = task.get("module") or task.get("tool")
            task_id = task.get("task_id")

            if tool_name not in _part2_eval.SUPPORTED_PART2_TOOLS:
                case_output["task_outputs"].append(
                    {
                        "task_id": task_id,
                        "module": tool_name,
                        "question": task.get("question", ""),
                        "status": "skipped",
                        "result": {
                            "status": "skipped",
                            "message": "Part 2 now evaluates only doc_qa and data_qa.",
                        },
                    }
                )
                continue

            result = answers_by_task.get(task_id)
            if result is None:
                result = {"status": "failed", "message": f"answer not submitted for task: {task_id}"}
                status = "failed"
            else:
                status = result.get("status", "success")

            task_output = {
                "task_id": task_id,
                "module": tool_name,
                "question": task.get("question", ""),
                "status": status,
                "result": result,
            }
            scoring = _part2_eval.score_task(
                task=task,
                result=result,
                status=status,
                rubric=rubric,
                gold_template=gold_template,
                gold_answers=gold_answers,
                similarity_threshold=similarity_threshold,
                unsupported_ratio_threshold=unsupported_ratio_threshold,
                answer_keyword_weight=answer_keyword_weight,
                answer_similarity_weight=answer_similarity_weight,
            )
            if scoring is not None:
                task_output["scoring"] = scoring
                case_output["case_score"] += float(scoring.get("score", 0.0))
                case_output["case_scored_max"] += float(scoring.get("max_score", 0.0))

            case_output["task_outputs"].append(task_output)

        cases.append(case_output)

    summary = {
        "status": "success",
        "answer_source": "submitted",
        "case_count": len(cases),
        "total_score": float(sum(case.get("case_score", 0.0) for case in cases)),
        "total_scored_max": float(sum(case.get("case_scored_max", 0.0) for case in cases)),
        "scored_modules": ["doc_qa", "data_qa"] if gold_answers is not None else ["doc_qa"],
        "scoring_note": (
            "doc_qa uses weighted keyword/TF-IDF answer scoring plus no-hallucination scoring; "
            "data_qa uses exact-match scoring."
            if gold_answers is not None
            else "Only doc_qa is automatically scored because gold_answers_path was not provided."
        ),
        "cases": cases,
    }
    write_output_json(request.output_path, summary)
    return summary


def main() -> None:
    parser = argparse.ArgumentParser(description="Evaluate a Part3 agent report.")
    parser.add_argument("--report-path", required=True)
    parser.add_argument("--run-log-path")
    parser.add_argument("--questions-path")
    parser.add_argument("--gold-answer-path")
    parser.add_argument("--result-csv-path")
    parser.add_argument("--output")
    parser.add_argument("--llm-base-url")
    parser.add_argument("--llm-api-key")
    parser.add_argument("--llm-model")
    parser.add_argument("--llm-timeout", type=int, default=DEFAULT_TIMEOUT_SECONDS)
    args = parser.parse_args()

    llm_config = None
    if args.llm_base_url or args.llm_api_key or args.llm_model or args.llm_timeout != DEFAULT_TIMEOUT_SECONDS:
        default_llm = LLMConfig()
        llm_config = LLMConfig(
            base_url=args.llm_base_url or default_llm.base_url,
            api_key=args.llm_api_key or default_llm.api_key,
            model=args.llm_model or default_llm.model,
            timeout_seconds=args.llm_timeout,
            temperature=default_llm.temperature,
            max_tokens=default_llm.max_tokens,
        )

    request = EvaluateReportRequest(
        report_path=args.report_path,
        run_log_path=args.run_log_path,
        questions_path=args.questions_path,
        gold_answer_path=args.gold_answer_path,
        result_csv_path=args.result_csv_path,
        output_path=args.output,
        llm=llm_config,
    )
    result = evaluate_report(request)
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
