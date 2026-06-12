import argparse
import json
from pathlib import Path

REQUIRED_FILES = ["questions.json", "rubric.json"]

def validate_case(case_dir: Path):
    errors = []
    for name in REQUIRED_FILES:
        if not (case_dir / name).exists():
            errors.append(f"Missing {name}")

    q_path = case_dir / "questions.json"
    if q_path.exists():
        try:
            data = json.loads(q_path.read_text(encoding="utf-8"))
            if "case_id" not in data:
                errors.append("questions.json missing case_id")
            if "tasks" not in data or len(data["tasks"]) != 2:
                errors.append("questions.json should contain exactly 2 tasks")
            else:
                modules = [t.get("module") for t in data["tasks"]]
                for required in ["doc_qa", "data_qa"]:
                    if required not in modules:
                        errors.append(f"Missing module {required}")
                unexpected = sorted(set(modules) - {"doc_qa", "data_qa"})
                for module in unexpected:
                    errors.append(f"Unexpected module {module}")
        except Exception as e:
            errors.append(f"Invalid questions.json: {e}")

    return errors

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--cases-dir", required=True)
    args = parser.parse_args()

    cases_dir = Path(args.cases_dir)
    all_errors = {}
    for case_dir in sorted(cases_dir.iterdir()):
        if case_dir.is_dir():
            errors = validate_case(case_dir)
            if errors:
                all_errors[case_dir.name] = errors

    if all_errors:
        print("Validation failed:")
        for case_id, errors in all_errors.items():
            print(f"- {case_id}")
            for e in errors:
                print(f"  - {e}")
        raise SystemExit(1)

    print("All case structures are valid.")

if __name__ == "__main__":
    main()
