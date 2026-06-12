"""
HTTP evaluator for Part 2 Skills/OpenAPI tools.

This script calls doc_qa and data_qa endpoints exposed by a participant tool
server. It is intentionally format-tolerant and produces a reviewable JSON
artifact for automatic and manual scoring.
"""

from __future__ import annotations

import argparse
import json
import math
import re
import zipfile
from pathlib import Path
from typing import Any

import requests
from sklearn.feature_extraction.text import TfidfVectorizer


SUPPORTED_PART2_TOOLS = {"doc_qa", "data_qa"}
DEFAULT_SIMILARITY_THRESHOLD = 0.08
DEFAULT_UNSUPPORTED_RATIO_THRESHOLD = 0.5
DEFAULT_ANSWER_KEYWORD_WEIGHT = 0.7
DEFAULT_ANSWER_SIMILARITY_WEIGHT = 0.3


def load_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def maybe_extract(zip_path: Path | None, extract_dir: Path | None) -> Path | None:
    if zip_path is None:
        return extract_dir
    if extract_dir is None:
        extract_dir = zip_path.with_suffix("")
    extract_dir.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(zip_path, "r") as zf:
        zf.extractall(extract_dir)
    return extract_dir


def call_tool(base_url: str, tool_name: str, payload: dict[str, Any], timeout: int) -> dict[str, Any]:
    url = f"{base_url.rstrip('/')}/{tool_name}"
    response = requests.post(url, json=payload, timeout=timeout)
    response.raise_for_status()
    return response.json()


def normalise_text(text: Any) -> str:
    return re.sub(r"\s+", "", str(text or "").lower())


def split_claims(answer: str) -> list[str]:
    raw_claims = re.split(r"[。！？!?；;\n]+", answer)
    claims = []
    for claim in raw_claims:
        cleaned = claim.strip(" ，,、：:（）()[]【】\"'")
        content_chars = re.sub(r"[\s，,、：:（）()。.!！?？；;\-_/]+", "", cleaned)
        if len(content_chars) >= 6:
            claims.append(cleaned)
    return claims


POLARITY_GROUPS = [
    {
        "name": "comparative_direction",
        "left": ["越低越好", "越小越好", "越少越好"],
        "right": ["越高越好", "越大越好", "越多越好"],
    },
    {
        "name": "requirement",
        "left": ["不需要", "无需", "不用"],
        "right": ["需要", "必须", "应当", "应该"],
    },
    {
        "name": "inclusion",
        "left": ["不包含", "不包括", "没有", "无"],
        "right": ["包含", "包括", "含有", "有"],
    },
    {
        "name": "permission",
        "left": ["不得", "不能", "不允许", "禁止", "不可"],
        "right": ["可以", "允许", "能够", "能", "可"],
    },
]


def contains_any(text: str, phrases: list[str]) -> bool:
    return any(phrase in text for phrase in phrases)


def has_unnegated_phrase(text: str, phrase: str) -> bool:
    start = text.find(phrase)
    while start != -1:
        prefix = text[max(0, start - 4) : start]
        if not any(marker in prefix for marker in ["不", "非", "无", "没", "禁止"]):
            return True
        start = text.find(phrase, start + len(phrase))
    return False


def has_unnegated_any(text: str, phrases: list[str]) -> bool:
    return any(has_unnegated_phrase(text, phrase) for phrase in phrases)


def detect_contradiction(answer: str, gold_answer: str) -> str | None:
    answer_norm = normalise_text(answer)
    gold_norm = normalise_text(gold_answer)

    for group in POLARITY_GROUPS:
        left_phrases = group["left"]
        right_phrases = group["right"]
        gold_left = contains_any(gold_norm, left_phrases)
        gold_right = has_unnegated_any(gold_norm, right_phrases)
        answer_left = contains_any(answer_norm, left_phrases)
        answer_right = has_unnegated_any(answer_norm, right_phrases)

        if (gold_left and answer_right) or (gold_right and answer_left):
            return f"polarity_mismatch:{group['name']}"

    return None


def keyword_hits(answer: str, keywords: list[Any]) -> tuple[list[str], list[str]]:
    answer_lower = str(answer or "").lower()
    answer_norm = normalise_text(answer)
    matched = []
    missing = []
    for keyword in keywords:
        keyword_text = str(keyword)
        keyword_lower = keyword_text.lower()
        keyword_norm = normalise_text(keyword_text)
        compact_low_better = keyword_norm == "越低越好" and "越低" in answer_norm and "越好" in answer_norm
        if keyword_lower in answer_lower or keyword_norm in answer_norm or compact_low_better:
            matched.append(keyword_text)
        else:
            missing.append(keyword_text)
    return matched, missing


def unsupported_claims_by_tfidf(
    answer: str,
    reference_text: str,
    similarity_threshold: float,
) -> list[dict[str, Any]]:
    claims = split_claims(answer)
    if not claims or not reference_text.strip():
        return []

    corpus = [reference_text, *claims]
    vectorizer = TfidfVectorizer(analyzer="char", ngram_range=(2, 4))
    try:
        matrix = vectorizer.fit_transform(corpus)
    except ValueError:
        return []

    reference_vector = matrix[0]
    claim_vectors = matrix[1:]
    similarities = (claim_vectors @ reference_vector.T).toarray().ravel()

    unsupported = []
    for claim, similarity in zip(claims, similarities):
        similarity_float = float(similarity)
        if similarity_float < similarity_threshold:
            unsupported.append(
                {
                    "claim": claim,
                    "similarity": similarity_float,
                    "threshold": similarity_threshold,
                }
            )
    return unsupported


def tfidf_similarity(text: str, reference_text: str) -> float:
    if not text.strip() or not reference_text.strip():
        return 0.0

    vectorizer = TfidfVectorizer(analyzer="char", ngram_range=(2, 4))
    try:
        matrix = vectorizer.fit_transform([reference_text, text])
    except ValueError:
        return 0.0

    similarity = (matrix[1] @ matrix[0].T).toarray().ravel()[0]
    return float(max(0.0, min(1.0, similarity)))


def weighted_answer_correctness(
    keyword_score: float,
    semantic_similarity: float,
    keyword_weight: float,
    similarity_weight: float,
) -> tuple[float, float, float]:
    keyword_weight = max(0.0, float(keyword_weight))
    similarity_weight = max(0.0, float(similarity_weight))
    total_weight = keyword_weight + similarity_weight
    if total_weight <= 0:
        return 0.0, 0.0, 0.0

    normalised_keyword_weight = keyword_weight / total_weight
    normalised_similarity_weight = similarity_weight / total_weight
    score = (normalised_keyword_weight * keyword_score) + (
        normalised_similarity_weight * semantic_similarity
    )
    return float(max(0.0, min(1.0, score))), normalised_keyword_weight, normalised_similarity_weight


def criteria_scores(rubric: dict[str, Any], awarded: bool) -> dict[str, float]:
    criteria = rubric.get("criteria", {})
    return {name: float(score) if awarded else 0.0 for name, score in criteria.items()}


def score_doc_qa(
    result: dict[str, Any],
    status: str,
    gold_doc: dict[str, Any],
    rubric: dict[str, Any],
    similarity_threshold: float = DEFAULT_SIMILARITY_THRESHOLD,
    unsupported_ratio_threshold: float = DEFAULT_UNSUPPORTED_RATIO_THRESHOLD,
    answer_keyword_weight: float = DEFAULT_ANSWER_KEYWORD_WEIGHT,
    answer_similarity_weight: float = DEFAULT_ANSWER_SIMILARITY_WEIGHT,
) -> dict[str, Any]:
    criteria = rubric.get("criteria", {})
    answer_max = float(criteria.get("answer_correctness", 0.0))
    hallucination_max = float(criteria.get("no_hallucination", 0.0))
    max_score = float(rubric.get("score", answer_max + hallucination_max))

    answer = str(result.get("answer", "") if isinstance(result, dict) else "")
    gold_answer = str(gold_doc.get("answer", ""))
    keywords = list(gold_doc.get("keywords", []))
    matched_keywords, missing_keywords = keyword_hits(answer, keywords)
    reference_text = " ".join([gold_answer, *[str(k) for k in keywords]])

    result_status = result.get("status") if isinstance(result, dict) else None
    if status != "success" or result_status == "failed":
        return {
            "score": 0.0,
            "max_score": max_score,
            "criteria_scores": {
                "answer_correctness": 0.0,
                "no_hallucination": 0.0,
            },
            "matched_keywords": matched_keywords,
            "missing_keywords": missing_keywords,
            "keyword_score": 0.0,
            "semantic_similarity": 0.0,
            "answer_correctness_weights": {
                "keyword": 0.0,
                "similarity": 0.0,
            },
            "unsupported_claims": [],
            "hallucination_reason": "tool_call_failed",
        }

    if not answer.strip():
        return {
            "score": 0.0,
            "max_score": max_score,
            "criteria_scores": {
                "answer_correctness": 0.0,
                "no_hallucination": 0.0,
            },
            "matched_keywords": matched_keywords,
            "missing_keywords": missing_keywords,
            "keyword_score": 0.0,
            "semantic_similarity": 0.0,
            "answer_correctness_weights": {
                "keyword": 0.0,
                "similarity": 0.0,
            },
            "unsupported_claims": [],
            "hallucination_reason": "empty_answer",
        }

    keyword_score = len(matched_keywords) / len(keywords) if keywords else 0.0
    semantic_similarity = (
        1.0
        if normalise_text(answer) == normalise_text(gold_answer)
        else tfidf_similarity(answer, reference_text)
    )
    answer_correctness_ratio, keyword_weight, similarity_weight = weighted_answer_correctness(
        keyword_score=keyword_score,
        semantic_similarity=semantic_similarity,
        keyword_weight=answer_keyword_weight if keywords else 0.0,
        similarity_weight=answer_similarity_weight,
    )
    answer_score = answer_max * answer_correctness_ratio

    contradiction_reason = None
    if normalise_text(answer) != normalise_text(gold_answer):
        contradiction_reason = detect_contradiction(answer, reference_text)
    unsupported_claims = unsupported_claims_by_tfidf(answer, reference_text, similarity_threshold)
    claims = split_claims(answer)
    unsupported_ratio = len(unsupported_claims) / len(claims) if claims else 0.0

    hallucination_score = hallucination_max
    hallucination_reason = ""
    if contradiction_reason:
        hallucination_score = 0.0
        hallucination_reason = contradiction_reason
    elif unsupported_ratio > unsupported_ratio_threshold:
        hallucination_score = 0.0
        hallucination_reason = "unsupported_claim_ratio_exceeded"

    total = min(max_score, answer_score + hallucination_score)
    return {
        "score": float(total),
        "max_score": max_score,
        "criteria_scores": {
            "answer_correctness": float(answer_score),
            "no_hallucination": float(hallucination_score),
        },
        "matched_keywords": matched_keywords,
        "missing_keywords": missing_keywords,
        "keyword_score": float(keyword_score),
        "semantic_similarity": float(semantic_similarity),
        "answer_correctness_weights": {
            "keyword": float(keyword_weight),
            "similarity": float(similarity_weight),
        },
        "unsupported_claims": unsupported_claims,
        "unsupported_claim_ratio": float(unsupported_ratio),
        "hallucination_reason": hallucination_reason,
    }


def type_name(value: Any) -> str:
    if isinstance(value, dict):
        return "object"
    if isinstance(value, list):
        return "array"
    if value is None:
        return "null"
    return type(value).__name__


def compare_exact(expected: Any, actual: Any, path: str = "$") -> tuple[bool, str]:
    if isinstance(expected, dict):
        if not isinstance(actual, dict):
            return False, f"{path}: expected object, got {type_name(actual)}"

        expected_keys = set(expected)
        actual_keys = set(actual)
        missing_keys = sorted(expected_keys - actual_keys)
        extra_keys = sorted(actual_keys - expected_keys)
        if missing_keys:
            return False, f"{path}: missing keys {missing_keys}"
        if extra_keys:
            return False, f"{path}: unexpected keys {extra_keys}"

        for key in expected:
            matched, reason = compare_exact(expected[key], actual[key], f"{path}.{key}")
            if not matched:
                return False, reason
        return True, ""

    if isinstance(expected, list):
        if not isinstance(actual, list):
            return False, f"{path}: expected array, got {type_name(actual)}"
        if len(expected) != len(actual):
            return False, f"{path}: expected {len(expected)} items, got {len(actual)}"
        for index, (expected_item, actual_item) in enumerate(zip(expected, actual)):
            matched, reason = compare_exact(expected_item, actual_item, f"{path}[{index}]")
            if not matched:
                return False, reason
        return True, ""

    if isinstance(expected, bool) or isinstance(actual, bool):
        if expected == actual and isinstance(expected, bool) and isinstance(actual, bool):
            return True, ""
        return False, f"{path}: expected {expected!r}, got {actual!r}"

    if isinstance(expected, (int, float)) and isinstance(actual, (int, float)):
        if math.isclose(float(expected), float(actual), rel_tol=1e-9, abs_tol=1e-9):
            return True, ""
        return False, f"{path}: expected {expected!r}, got {actual!r}"

    if expected == actual:
        return True, ""
    return False, f"{path}: expected {expected!r}, got {actual!r}"


def extract_data_answer(result: dict[str, Any], answer_key: str | None) -> tuple[Any, str]:
    if not isinstance(result, dict):
        return result, "$"

    payload = result.get("result", result)
    if answer_key and isinstance(payload, dict) and answer_key in payload:
        return payload[answer_key], f"$.result.{answer_key}"
    if answer_key and answer_key in result:
        return result[answer_key], f"$.{answer_key}"
    return payload, "$.result" if "result" in result else "$"


def score_data_qa(
    result: dict[str, Any],
    status: str,
    task: dict[str, Any],
    gold_template: dict[str, Any],
    gold_answers: dict[str, Any],
    rubric: dict[str, Any],
) -> dict[str, Any]:
    max_score = float(rubric.get("score", sum(float(v) for v in rubric.get("criteria", {}).values())))
    answer_key = task.get("answer_key") or gold_template.get("data_qa", {}).get("answer_key")

    base_scoring = {
        "score": 0.0,
        "max_score": max_score,
        "criteria_scores": criteria_scores(rubric, awarded=False),
        "answer_key": answer_key,
        "expected_answer": None,
        "actual_answer": None,
        "actual_answer_source": "",
        "exact_match": False,
        "mismatch_reason": "",
    }

    if status != "success" or (isinstance(result, dict) and result.get("status") == "failed"):
        return {**base_scoring, "mismatch_reason": "tool_call_failed"}

    if not answer_key:
        return {**base_scoring, "mismatch_reason": "answer_key_missing"}

    if answer_key not in gold_answers:
        return {**base_scoring, "mismatch_reason": f"gold_answer_missing:{answer_key}"}

    expected_answer = gold_answers[answer_key]
    actual_answer, actual_answer_source = extract_data_answer(result, answer_key)
    matched, mismatch_reason = compare_exact(expected_answer, actual_answer)

    if matched:
        return {
            **base_scoring,
            "score": max_score,
            "criteria_scores": criteria_scores(rubric, awarded=True),
            "expected_answer": expected_answer,
            "actual_answer": actual_answer,
            "actual_answer_source": actual_answer_source,
            "exact_match": True,
        }

    return {
        **base_scoring,
        "expected_answer": expected_answer,
        "actual_answer": actual_answer,
        "actual_answer_source": actual_answer_source,
        "mismatch_reason": mismatch_reason,
    }


def score_task(
    task: dict[str, Any],
    result: dict[str, Any],
    status: str,
    rubric: dict[str, Any],
    gold_template: dict[str, Any],
    gold_answers: dict[str, Any] | None,
    similarity_threshold: float,
    unsupported_ratio_threshold: float,
    answer_keyword_weight: float,
    answer_similarity_weight: float,
) -> dict[str, Any] | None:
    module = task.get("module") or task.get("tool")
    module_rubric = rubric.get("modules", {}).get(module, {})
    if module == "doc_qa":
        return score_doc_qa(
            result=result,
            status=status,
            gold_doc=gold_template.get("doc_qa", {}),
            rubric=module_rubric,
            similarity_threshold=similarity_threshold,
            unsupported_ratio_threshold=unsupported_ratio_threshold,
            answer_keyword_weight=answer_keyword_weight,
            answer_similarity_weight=answer_similarity_weight,
        )
    if module == "data_qa" and gold_answers is not None:
        return score_data_qa(
            result=result,
            status=status,
            task=task,
            gold_template=gold_template,
            gold_answers=gold_answers,
            rubric=module_rubric,
        )
    return None


def evaluate_cases(
    cases_dir: Path,
    base_url: str,
    timeout: int,
    gold_answers: dict[str, Any] | None = None,
    similarity_threshold: float = DEFAULT_SIMILARITY_THRESHOLD,
    unsupported_ratio_threshold: float = DEFAULT_UNSUPPORTED_RATIO_THRESHOLD,
    answer_keyword_weight: float = DEFAULT_ANSWER_KEYWORD_WEIGHT,
    answer_similarity_weight: float = DEFAULT_ANSWER_SIMILARITY_WEIGHT,
) -> list[dict[str, Any]]:
    outputs = []
    for case_dir in sorted(cases_dir.iterdir()):
        if not case_dir.is_dir():
            continue
        questions_path = case_dir / "questions.json"
        if not questions_path.exists():
            continue

        questions = load_json(questions_path)
        rubric = load_json(case_dir / "rubric.json") if (case_dir / "rubric.json").exists() else {}
        gold_template = (
            load_json(case_dir / "gold_answer_template.json")
            if (case_dir / "gold_answer_template.json").exists()
            else {}
        )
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
            payload = dict(task.get("input", {}))
            payload["question"] = task.get("question", payload.get("question", ""))

            if tool_name not in SUPPORTED_PART2_TOOLS:
                case_output["task_outputs"].append(
                    {
                        "task_id": task.get("task_id"),
                        "module": tool_name,
                        "question": payload["question"],
                        "status": "skipped",
                        "result": {
                            "status": "skipped",
                            "message": "Part 2 now evaluates only doc_qa and data_qa.",
                        },
                    }
                )
                continue

            try:
                result = call_tool(base_url, tool_name, payload, timeout)
                status = result.get("status", "success") if isinstance(result, dict) else "success"
            except Exception as exc:
                result = {"status": "failed", "message": str(exc)}
                status = "failed"

            task_output = {
                "task_id": task.get("task_id"),
                "module": tool_name,
                "question": payload["question"],
                "status": status,
                "result": result,
            }
            scoring = score_task(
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

        outputs.append(case_output)
    return outputs


def print_score_summary(summary: dict[str, Any]) -> None:
    print("\nScore summary")
    print("-------------")
    print(f"Total scored: {summary['total_score']:.4f} / {summary['total_scored_max']:.4f}")
    print(f"Scored modules: {', '.join(summary['scored_modules'])}")
    for case in summary["cases"]:
        print(
            f"- {case['case_id']}: "
            f"{float(case.get('case_score', 0.0)):.4f} / "
            f"{float(case.get('case_scored_max', 0.0)):.4f}"
        )
        for task in case.get("task_outputs", []):
            scoring = task.get("scoring")
            if scoring is None:
                continue
            print(
                f"  - {task['task_id']}: "
                f"{float(scoring.get('score', 0.0)):.4f} / "
                f"{float(scoring.get('max_score', 0.0)):.4f}"
            )


def main() -> None:
    parser = argparse.ArgumentParser(description="Evaluate Part 2 HTTP Skills/OpenAPI tools.")
    parser.add_argument("--skill-server-url", required=True)
    parser.add_argument("--cases-dir", type=Path, default=None)
    parser.add_argument("--cases-zip", type=Path, default=None)
    parser.add_argument("--extract-dir", type=Path, default=None)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--gold-answers", type=Path, default=None)
    parser.add_argument("--timeout", type=int, default=300)
    parser.add_argument("--similarity-threshold", type=float, default=DEFAULT_SIMILARITY_THRESHOLD)
    parser.add_argument("--unsupported-ratio-threshold", type=float, default=DEFAULT_UNSUPPORTED_RATIO_THRESHOLD)
    parser.add_argument("--answer-keyword-weight", type=float, default=DEFAULT_ANSWER_KEYWORD_WEIGHT)
    parser.add_argument("--answer-similarity-weight", type=float, default=DEFAULT_ANSWER_SIMILARITY_WEIGHT)
    args = parser.parse_args()

    cases_dir = maybe_extract(args.cases_zip, args.extract_dir) if args.cases_zip else args.cases_dir
    if cases_dir is None or not cases_dir.exists():
        raise FileNotFoundError("A valid --cases-dir or --cases-zip is required.")

    gold_answers = load_json(args.gold_answers) if args.gold_answers else None
    outputs = evaluate_cases(
        cases_dir=cases_dir,
        base_url=args.skill_server_url,
        timeout=args.timeout,
        gold_answers=gold_answers,
        similarity_threshold=args.similarity_threshold,
        unsupported_ratio_threshold=args.unsupported_ratio_threshold,
        answer_keyword_weight=args.answer_keyword_weight,
        answer_similarity_weight=args.answer_similarity_weight,
    )
    total_score = float(sum(case.get("case_score", 0.0) for case in outputs))
    total_scored_max = float(sum(case.get("case_scored_max", 0.0) for case in outputs))
    scored_modules = ["doc_qa", "data_qa"] if gold_answers is not None else ["doc_qa"]
    scoring_note = (
        "doc_qa uses weighted keyword/TF-IDF answer scoring plus no-hallucination scoring; "
        "data_qa uses exact-match scoring."
        if gold_answers is not None
        else "Only doc_qa is automatically scored because --gold-answers was not provided."
    )
    summary = {
        "status": "success",
        "skill_server_url": args.skill_server_url,
        "case_count": len(outputs),
        "total_score": total_score,
        "total_scored_max": total_scored_max,
        "scored_modules": scored_modules,
        "scoring_note": scoring_note,
        "cases": outputs,
    }

    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print_score_summary(summary)
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
