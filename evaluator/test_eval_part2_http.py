import json
import os
import warnings
import zipfile
from pathlib import Path

import pytest
from pandas.errors import DtypeWarning

from evaluator.eval_part2_http import score_data_qa, score_doc_qa
from evaluator.generate_gold_answers import generate_answers


PROJECT_ROOT = Path(__file__).resolve().parents[1]
PUBLIC_TEST_CASES_DIR = PROJECT_ROOT / "test" / "test"
PUBLIC_TEST_CASES_ZIP = PROJECT_ROOT / "test" / "test.zip"
PART3_CASES_DIR = PROJECT_ROOT / "Part3"
TRAIN_CSV = PROJECT_ROOT / "source_data" / "train.csv"
VERBOSE_TEST_OUTPUT = os.getenv("PART2_TEST_VERBOSE", "").lower() in {"1", "true", "yes", "on"}
VERBOSE_OUTPUT_FILE = Path(
    os.getenv("PART2_TEST_VERBOSE_FILE", PROJECT_ROOT / "outputs" / "part2_test_verbose_output.json")
)


RUBRIC = {
    "score": 2.0,
    "criteria": {
        "answer_correctness": 1.6,
        "no_hallucination": 0.4,
    },
}

GOLD = {
    "answer": "本赛题第一部分使用 RMSPE 作为预测评价指标。RMSPE 越低表示预测结果越好，不是越大越好。",
    "keywords": ["RMSPE", "越低越好", "预测评价指标"],
}

DATA_RUBRIC = {
    "score": 2.0,
    "criteria": {
        "calculation_correctness": 1.4,
        "field_usage_correctness": 0.3,
        "structured_output": 0.3,
    },
}

PUBLIC_DOC_TEST_ANSWERS = {
    "test_01_easy_doc_qa": "本题的预测目标字段为 Sales，也就是门店某一天对应的销售额。",
    "test_02_easy_doc_qa": "提交的 result.csv 需要包含 Id 和 Sales 这两个字段。",
    "test_03_medium_doc_qa": (
        "本题数据中已经提供 StoreType、Assortment、CompetitionDistance 等门店属性，"
        "因此不需要再额外合并 store.csv。"
    ),
}


def load_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def format_debug_value(value):
    if isinstance(value, (dict, list)):
        return json.dumps(value, ensure_ascii=False, indent=2)
    return str(value)


def append_verbose_record(record: dict) -> None:
    VERBOSE_OUTPUT_FILE.parent.mkdir(parents=True, exist_ok=True)
    records = []
    if VERBOSE_OUTPUT_FILE.exists() and VERBOSE_OUTPUT_FILE.stat().st_size > 0:
        try:
            loaded = json.loads(VERBOSE_OUTPUT_FILE.read_text(encoding="utf-8"))
            if isinstance(loaded, list):
                records = loaded
        except json.JSONDecodeError:
            records = []

    records.append(record)
    VERBOSE_OUTPUT_FILE.write_text(
        json.dumps(records, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )


def format_data_answer_text(answer_key: str, value) -> str:
    if answer_key == "dataset_summary":
        return f"train.csv 一共有 {value['row_count']} 条样本，覆盖 {value['store_count']} 个不同门店。"
    if answer_key == "avg_sales_by_store_type":
        formatted = "，".join(f"{k}={v}" for k, v in value.items())
        return f"按 StoreType 分组后，各组平均 Sales 分别为：{formatted}。"
    if answer_key == "missing_top3":
        formatted = "，".join(f"{item['field']} 缺失 {item['missing_count']} 条" for item in value)
        return f"缺失值最多的前三个字段依次是：{formatted}。"
    return json.dumps(value, ensure_ascii=False)


def print_scoring_debug(
    task_id: str,
    question: str,
    expected_answer,
    actual_answer,
    scoring: dict,
) -> None:
    if not VERBOSE_TEST_OUTPUT:
        return

    record = {
        "task_id": task_id,
        "question": question,
        "expected_answer": expected_answer,
        "test_answer": actual_answer,
        "score": float(scoring.get("score", 0.0)),
        "max_score": float(scoring.get("max_score", 0.0)),
        "criteria_scores": scoring.get("criteria_scores", {}),
        "mismatch_reason": scoring.get("mismatch_reason", ""),
        "hallucination_reason": scoring.get("hallucination_reason", ""),
    }
    append_verbose_record(record)

    print("\n[part2 test scoring]", flush=True)
    print(f"task_id: {task_id}", flush=True)
    print(f"question: {question}", flush=True)
    print("expected_answer:", flush=True)
    print(format_debug_value(expected_answer), flush=True)
    print("test_answer:", flush=True)
    print(format_debug_value(actual_answer), flush=True)
    print(f"score: {float(scoring.get('score', 0.0)):.4f} / {float(scoring.get('max_score', 0.0)):.4f}", flush=True)
    print("criteria_scores:", flush=True)
    print(format_debug_value(scoring.get("criteria_scores", {})), flush=True)
    if scoring.get("mismatch_reason"):
        print(f"mismatch_reason: {scoring['mismatch_reason']}", flush=True)
    if scoring.get("hallucination_reason"):
        print(f"hallucination_reason: {scoring['hallucination_reason']}", flush=True)


@pytest.fixture(scope="module", autouse=True)
def reset_verbose_output_file():
    if VERBOSE_TEST_OUTPUT and VERBOSE_OUTPUT_FILE.exists():
        VERBOSE_OUTPUT_FILE.unlink()


@pytest.fixture(scope="module")
def public_test_cases_dir(tmp_path_factory):
    if PUBLIC_TEST_CASES_DIR.exists():
        return PUBLIC_TEST_CASES_DIR

    extract_dir = tmp_path_factory.mktemp("public_test_cases")
    with zipfile.ZipFile(PUBLIC_TEST_CASES_ZIP, "r") as zf:
        zf.extractall(extract_dir)
    return extract_dir


@pytest.fixture(scope="module")
def generated_gold_answers():
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", DtypeWarning)
        return generate_answers(TRAIN_CSV)


def iter_public_test_cases(cases_dir: Path):
    for case_dir in sorted(cases_dir.iterdir()):
        if case_dir.is_dir() and (case_dir / "questions.json").exists():
            yield case_dir


def iter_part3_cases():
    for case_dir in sorted(PART3_CASES_DIR.iterdir()):
        if case_dir.is_dir() and (case_dir / "questions.json").exists():
            yield case_dir


def test_score_doc_qa_correct_answer_gets_hallucination_credit():
    scoring = score_doc_qa(
        result={"status": "success", "answer": GOLD["answer"]},
        status="success",
        gold_doc=GOLD,
        rubric=RUBRIC,
    )

    assert scoring["criteria_scores"]["no_hallucination"] == 0.4
    assert scoring["criteria_scores"]["answer_correctness"] == 1.6
    assert scoring["keyword_score"] == 1.0
    assert scoring["semantic_similarity"] == 1.0
    assert scoring["score"] == 2.0
    assert scoring["unsupported_claims"] == []


def test_score_doc_qa_partial_keywords_get_partial_correctness_credit():
    scoring = score_doc_qa(
        result={"status": "success", "answer": "本赛题第一部分使用 RMSPE。"},
        status="success",
        gold_doc=GOLD,
        rubric=RUBRIC,
    )

    assert scoring["matched_keywords"] == ["RMSPE"]
    assert scoring["missing_keywords"] == ["越低越好", "预测评价指标"]
    expected_ratio = (0.7 * scoring["keyword_score"]) + (0.3 * scoring["semantic_similarity"])
    assert scoring["keyword_score"] == pytest.approx(1 / 3)
    assert scoring["answer_correctness_weights"] == pytest.approx({"keyword": 0.7, "similarity": 0.3})
    assert scoring["criteria_scores"]["answer_correctness"] == pytest.approx(1.6 * expected_ratio)
    assert scoring["criteria_scores"]["answer_correctness"] > (1.6 / 3)
    assert scoring["criteria_scores"]["no_hallucination"] == 0.4
    assert scoring["score"] == pytest.approx((1.6 * expected_ratio) + 0.4)


def test_score_doc_qa_contradiction_loses_hallucination_credit():
    test_answer = "本赛题第一部分使用 RMSPE 作为预测评价指标，RMSPE 越大越好。"
    scoring = score_doc_qa(
        result={"status": "success", "answer": test_answer},
        status="success",
        gold_doc=GOLD,
        rubric=RUBRIC,
    )
    print_scoring_debug(
        task_id="unit_doc_hallucination_rmspe_direction",
        question="RMSPE 的评价方向是什么？",
        expected_answer=GOLD["answer"],
        actual_answer=test_answer,
        scoring=scoring,
    )

    assert scoring["criteria_scores"]["no_hallucination"] == 0.0
    assert scoring["hallucination_reason"] == "polarity_mismatch:comparative_direction"


def test_score_doc_qa_negated_rmspe_phrase_is_not_contradiction():
    scoring = score_doc_qa(
        result={"status": "success", "answer": "RMSPE 不是越大越好，而是越低越好。"},
        status="success",
        gold_doc=GOLD,
        rubric=RUBRIC,
    )

    assert scoring["criteria_scores"]["no_hallucination"] == 0.4
    assert scoring["hallucination_reason"] == ""


def test_score_doc_qa_without_keywords_uses_similarity_only():
    gold = {
        "answer": "预测目标字段是 Sales。",
        "keywords": [],
    }
    scoring = score_doc_qa(
        result={"status": "success", "answer": "预测目标字段是 Sales。"},
        status="success",
        gold_doc=gold,
        rubric=RUBRIC,
    )

    assert scoring["criteria_scores"]["answer_correctness"] == 1.6
    assert scoring["answer_correctness_weights"] == {"keyword": 0.0, "similarity": 1.0}
    assert scoring["semantic_similarity"] == 1.0


def test_score_doc_qa_unlabelled_sales_contradiction_loses_hallucination_credit():
    gold = {
        "answer": "unlabeled.csv 不包含 Sales 字段。参赛者需要根据其中的特征为每条样本预测 Sales，并生成 result.csv。",
        "keywords": ["unlabeled.csv", "不包含 Sales", "预测 Sales", "result.csv"],
    }
    test_answer = "unlabeled.csv 包含 Sales 字段，参赛者只需要复制到 result.csv。"
    scoring = score_doc_qa(
        result={"status": "success", "answer": test_answer},
        status="success",
        gold_doc=gold,
        rubric=RUBRIC,
    )
    print_scoring_debug(
        task_id="unit_doc_hallucination_unlabelled_sales",
        question="unlabeled.csv 是否包含 Sales 字段？",
        expected_answer=gold["answer"],
        actual_answer=test_answer,
        scoring=scoring,
    )

    assert scoring["criteria_scores"]["no_hallucination"] == 0.0
    assert scoring["hallucination_reason"] == "polarity_mismatch:inclusion"


def test_score_doc_qa_store_csv_contradiction_loses_hallucination_credit():
    gold = {
        "answer": "不需要额外合并 store.csv；当前赛题数据已经包含 StoreType、Assortment、CompetitionDistance 等门店属性字段。",
        "keywords": ["不需要", "store.csv", "StoreType", "Assortment", "CompetitionDistance", "门店属性"],
    }
    test_answer = "需要额外合并 store.csv 才能获得门店属性。"
    scoring = score_doc_qa(
        result={"status": "success", "answer": test_answer},
        status="success",
        gold_doc=gold,
        rubric=RUBRIC,
    )
    print_scoring_debug(
        task_id="unit_doc_hallucination_store_csv_merge",
        question="是否需要额外合并 store.csv？",
        expected_answer=gold["answer"],
        actual_answer=test_answer,
        scoring=scoring,
    )

    assert scoring["criteria_scores"]["no_hallucination"] == 0.0
    assert scoring["hallucination_reason"] == "polarity_mismatch:requirement"


def test_score_doc_qa_result_extra_column_contradiction_loses_hallucination_credit():
    gold = {
        "answer": "result.csv 必须包含 Id 和 Sales 两列，Id 需要与 unlabeled.csv 一一对应，Sales 为非负预测销售额，不得添加额外字段，不得改变样本顺序。",
        "keywords": ["Id", "Sales", "非负", "不得添加额外字段", "不得改变样本顺序"],
    }
    test_answer = "result.csv 必须包含 Id 和 Sales，也可以添加额外字段。"
    scoring = score_doc_qa(
        result={"status": "success", "answer": test_answer},
        status="success",
        gold_doc=gold,
        rubric=RUBRIC,
    )
    print_scoring_debug(
        task_id="unit_doc_hallucination_result_extra_column",
        question="result.csv 是否可以添加额外字段？",
        expected_answer=gold["answer"],
        actual_answer=test_answer,
        scoring=scoring,
    )

    assert scoring["criteria_scores"]["no_hallucination"] == 0.0
    assert scoring["hallucination_reason"] == "polarity_mismatch:permission"


def test_score_doc_qa_unsupported_claim_ratio_can_remove_hallucination_credit():
    test_answer = "本赛题第一部分使用 RMSPE。参赛者还必须使用天气、会员画像和线下问卷数据。"
    scoring = score_doc_qa(
        result={
            "status": "success",
            "answer": test_answer,
        },
        status="success",
        gold_doc=GOLD,
        rubric=RUBRIC,
        similarity_threshold=0.5,
        unsupported_ratio_threshold=0.0,
    )
    print_scoring_debug(
        task_id="unit_doc_hallucination_unsupported_claim",
        question="第一部分评价指标是什么？",
        expected_answer=GOLD["answer"],
        actual_answer=test_answer,
        scoring=scoring,
    )

    assert scoring["criteria_scores"]["no_hallucination"] == 0.0
    assert scoring["unsupported_claims"]
    assert scoring["hallucination_reason"] == "unsupported_claim_ratio_exceeded"


def test_score_doc_qa_tool_call_failure_gets_zero():
    scoring = score_doc_qa(
        result={"status": "failed", "message": "service unavailable"},
        status="failed",
        gold_doc=GOLD,
        rubric=RUBRIC,
    )

    assert scoring["score"] == 0.0
    assert scoring["criteria_scores"]["answer_correctness"] == 0.0
    assert scoring["criteria_scores"]["no_hallucination"] == 0.0
    assert scoring["hallucination_reason"] == "tool_call_failed"


def test_score_doc_qa_empty_answer_gets_zero():
    scoring = score_doc_qa(
        result={"status": "success", "answer": ""},
        status="success",
        gold_doc=GOLD,
        rubric=RUBRIC,
    )

    assert scoring["score"] == 0.0
    assert scoring["hallucination_reason"] == "empty_answer"


def test_score_data_qa_exact_dict_match_gets_full_score():
    gold_answers = {"dataset_summary": {"row_count": 10, "store_count": 2}}
    result = {"status": "success", "result": {"row_count": 10, "store_count": 2}}

    scoring = score_data_qa(
        result=result,
        status="success",
        task={"answer_key": "dataset_summary"},
        gold_template={},
        gold_answers=gold_answers,
        rubric=DATA_RUBRIC,
    )
    print_scoring_debug(
        task_id="unit_data_qa_exact_match",
        question="train.csv 中共有多少条样本、多少个不同门店？",
        expected_answer=gold_answers["dataset_summary"],
        actual_answer=result["result"],
        scoring=scoring,
    )

    assert scoring["score"] == 2.0
    assert scoring["criteria_scores"] == DATA_RUBRIC["criteria"]
    assert scoring["exact_match"] is True
    assert scoring["mismatch_reason"] == ""


def test_score_data_qa_extracts_nested_answer_key_before_exact_match():
    gold_answers = {"avg_sales_by_store_type": {"a": 1.5, "b": 2.5}}

    scoring = score_data_qa(
        result={
            "status": "success",
            "result": {
                "row_count": 10,
                "avg_sales_by_store_type": {"a": 1.5, "b": 2.5},
            },
        },
        status="success",
        task={"answer_key": "avg_sales_by_store_type"},
        gold_template={},
        gold_answers=gold_answers,
        rubric=DATA_RUBRIC,
    )

    assert scoring["score"] == 2.0
    assert scoring["actual_answer_source"] == "$.result.avg_sales_by_store_type"
    assert scoring["actual_answer"] == {"a": 1.5, "b": 2.5}


def test_score_data_qa_extra_field_fails_strict_match():
    gold_answers = {"dataset_summary": {"row_count": 10, "store_count": 2}}
    result = {
        "status": "success",
        "result": {"row_count": 10, "store_count": 2, "sales_mean": 99.0},
    }

    scoring = score_data_qa(
        result=result,
        status="success",
        task={"answer_key": "dataset_summary"},
        gold_template={},
        gold_answers=gold_answers,
        rubric=DATA_RUBRIC,
    )
    print_scoring_debug(
        task_id="unit_data_qa_extra_field",
        question="train.csv 中共有多少条样本、多少个不同门店？",
        expected_answer=gold_answers["dataset_summary"],
        actual_answer=result["result"],
        scoring=scoring,
    )

    assert scoring["score"] == 0.0
    assert scoring["exact_match"] is False
    assert "unexpected keys" in scoring["mismatch_reason"]


def test_score_data_qa_missing_field_fails_strict_match():
    gold_answers = {"dataset_summary": {"row_count": 10, "store_count": 2}}
    result = {"status": "success", "result": {"row_count": 10}}

    scoring = score_data_qa(
        result=result,
        status="success",
        task={"answer_key": "dataset_summary"},
        gold_template={},
        gold_answers=gold_answers,
        rubric=DATA_RUBRIC,
    )
    print_scoring_debug(
        task_id="unit_data_qa_missing_field",
        question="train.csv 中共有多少条样本、多少个不同门店？",
        expected_answer=gold_answers["dataset_summary"],
        actual_answer=result["result"],
        scoring=scoring,
    )

    assert scoring["score"] == 0.0
    assert "missing keys" in scoring["mismatch_reason"]


def test_score_data_qa_list_order_must_match():
    gold_answers = {
        "missing_top3": [
            {"field": "PromoInterval", "missing_count": 5},
            {"field": "Promo2SinceYear", "missing_count": 5},
        ]
    }
    result = {
        "status": "success",
        "result": {
            "missing_top3": [
                {"field": "Promo2SinceYear", "missing_count": 5},
                {"field": "PromoInterval", "missing_count": 5},
            ]
        },
    }

    scoring = score_data_qa(
        result=result,
        status="success",
        task={"answer_key": "missing_top3"},
        gold_template={},
        gold_answers=gold_answers,
        rubric=DATA_RUBRIC,
    )
    print_scoring_debug(
        task_id="unit_data_qa_list_order_mismatch",
        question="列出缺失值最多的前三个字段。",
        expected_answer=gold_answers["missing_top3"],
        actual_answer=result["result"]["missing_top3"],
        scoring=scoring,
    )

    assert scoring["score"] == 0.0
    assert scoring["mismatch_reason"] == "$[0].field: expected 'PromoInterval', got 'Promo2SinceYear'"


def test_score_data_qa_tool_call_failure_gets_zero():
    result = {"status": "failed", "message": "service unavailable"}
    gold_answers = {"dataset_summary": {"row_count": 10, "store_count": 2}}
    scoring = score_data_qa(
        result=result,
        status="failed",
        task={"answer_key": "dataset_summary"},
        gold_template={},
        gold_answers=gold_answers,
        rubric=DATA_RUBRIC,
    )
    print_scoring_debug(
        task_id="unit_data_qa_tool_call_failure",
        question="train.csv 中共有多少条样本、多少个不同门店？",
        expected_answer=gold_answers["dataset_summary"],
        actual_answer=result,
        scoring=scoring,
    )

    assert scoring["score"] == 0.0
    assert scoring["criteria_scores"]["calculation_correctness"] == 0.0
    assert scoring["mismatch_reason"] == "tool_call_failed"


def test_public_test_doc_qa_paraphrased_answers_score_well(public_test_cases_dir):
    for case_dir in iter_public_test_cases(public_test_cases_dir):
        questions = load_json(case_dir / "questions.json")
        rubric = load_json(case_dir / "rubric.json")
        gold_template = load_json(case_dir / "gold_answer_template.json")
        doc_task = next(task for task in questions["tasks"] if task["module"] == "doc_qa")
        doc_rubric = rubric["modules"]["doc_qa"]
        gold_doc = gold_template["doc_qa"]
        test_answer = PUBLIC_DOC_TEST_ANSWERS[doc_task["task_id"]]

        scoring = score_doc_qa(
            result={"status": "success", "answer": test_answer},
            status="success",
            gold_doc=gold_doc,
            rubric=doc_rubric,
        )
        print_scoring_debug(
            task_id=doc_task["task_id"],
            question=doc_task["question"],
            expected_answer=gold_doc["answer"],
            actual_answer=test_answer,
            scoring=scoring,
        )

        assert doc_task["question"]
        assert test_answer != gold_doc["answer"]
        assert scoring["score"] >= 1.7
        assert scoring["missing_keywords"] == []
        assert scoring["criteria_scores"]["no_hallucination"] == pytest.approx(
            doc_rubric["criteria"]["no_hallucination"]
        )


def test_public_test_data_qa_gold_answers_get_full_score(public_test_cases_dir, generated_gold_answers):
    for case_dir in iter_public_test_cases(public_test_cases_dir):
        questions = load_json(case_dir / "questions.json")
        rubric = load_json(case_dir / "rubric.json")
        gold_template = load_json(case_dir / "gold_answer_template.json")
        data_task = next(task for task in questions["tasks"] if task["module"] == "data_qa")
        data_rubric = rubric["modules"]["data_qa"]
        answer_key = data_task["answer_key"]
        expected_answer = generated_gold_answers[answer_key]
        test_answer_text = format_data_answer_text(answer_key, expected_answer)
        result = {
            "status": "success",
            "answer": test_answer_text,
            "result": {answer_key: expected_answer},
        }

        scoring = score_data_qa(
            result=result,
            status="success",
            task=data_task,
            gold_template=gold_template,
            gold_answers=generated_gold_answers,
            rubric=data_rubric,
        )
        print_scoring_debug(
            task_id=data_task["task_id"],
            question=data_task["question"],
            expected_answer=expected_answer,
            actual_answer={
                "answer": test_answer_text,
                "result": scoring["actual_answer"],
            },
            scoring=scoring,
        )

        assert data_task["question"]
        assert test_answer_text
        assert gold_template["data_qa"]["answer_key"] == answer_key
        assert scoring["score"] == pytest.approx(data_rubric["score"])
        assert scoring["criteria_scores"] == data_rubric["criteria"]
        assert scoring["exact_match"] is True


def test_part3_overview_cases_score_with_part2_rubric(generated_gold_answers):
    assert PART3_CASES_DIR.exists()

    for case_dir in iter_part3_cases():
        questions = load_json(case_dir / "questions.json")
        rubric = load_json(case_dir / "rubric.json")
        gold_template = load_json(case_dir / "gold_answer_template.json")

        doc_task = next(task for task in questions["tasks"] if task["module"] == "doc_qa")
        doc_rubric = rubric["modules"]["doc_qa"]
        gold_doc = gold_template["doc_qa"]
        doc_scoring = score_doc_qa(
            result={"status": "success", "answer": gold_doc["answer"]},
            status="success",
            gold_doc=gold_doc,
            rubric=doc_rubric,
        )
        print_scoring_debug(
            task_id=doc_task["task_id"],
            question=doc_task["question"],
            expected_answer=gold_doc["answer"],
            actual_answer=gold_doc["answer"],
            scoring=doc_scoring,
        )

        assert doc_task["question"]
        assert doc_scoring["score"] == pytest.approx(doc_rubric["score"])
        assert doc_scoring["missing_keywords"] == []
        assert doc_scoring["hallucination_reason"] == ""

        data_task = next(task for task in questions["tasks"] if task["module"] == "data_qa")
        data_rubric = rubric["modules"]["data_qa"]
        answer_key = data_task["answer_key"]
        expected_answer = generated_gold_answers[answer_key]
        assert gold_template["data_qa"]["answer"] == expected_answer

        data_result = {
            "status": "success",
            "answer": format_data_answer_text(answer_key, expected_answer),
            "result": {answer_key: expected_answer},
        }
        data_scoring = score_data_qa(
            result=data_result,
            status="success",
            task=data_task,
            gold_template=gold_template,
            gold_answers=generated_gold_answers,
            rubric=data_rubric,
        )
        print_scoring_debug(
            task_id=data_task["task_id"],
            question=data_task["question"],
            expected_answer=expected_answer,
            actual_answer={
                "answer": data_result["answer"],
                "result": data_scoring["actual_answer"],
            },
            scoring=data_scoring,
        )

        assert data_task["question"]
        assert data_scoring["score"] == pytest.approx(data_rubric["score"])
        assert data_scoring["criteria_scores"] == data_rubric["criteria"]
        assert data_scoring["exact_match"] is True
