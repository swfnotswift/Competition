# 销售额预测智能体赛题（重构版）

该目录是原项目的独立重构版本。原目录和原评测代码未被修改。

重构目标：

1. 将出题方材料与评测程序分开；
2. 保留原有 CLI、分部 HTTP 和统一 HTTP 评测方式；
3. 新增固定格式答案文件夹评测；
4. 明确公开材料、私有材料、参赛答案和评测产物的边界。

## 目录结构

```text
competition_refactored/
├── organizer/
│   ├── public/                 # 可发布给参赛者的材料
│   ├── private/                # 标签、正式 case、标准答案
│   └── config/                 # 出题方评测配置
├── evaluator/                  # 评测算法、HTTP 服务、文件夹评分器
├── submissions/
│   └── example/                # 出题方私有完整参考答案与格式示例
├── outputs/                    # 评测输出，不提交版本库
└── requirements.txt            # 评测系统最小依赖
```

`organizer/private/` 不得打入参赛者材料包。
`submissions/example/` 包含由隐藏标签构造的完整参考答案，也不得打入参赛者材料包。

## 安装与工作目录

```bash
cd competition_refactored
python -m pip install -r requirements.txt
```

后续命令均应在 `competition_refactored/` 下执行。

## 方式一：保留的原有 HTTP 评测接口

启动统一服务：

```bash
python -m uvicorn evaluator.eval_service:app --host 127.0.0.1 --port 8010
```

保留的主要接口：

| 接口 | 用途 |
|---|---|
| `POST /part1/evaluate` | 按文件路径或选手预测服务评测 Part 1 |
| `POST /part1/normalize` | 多个 RMSPE 结果相对归一化 |
| `POST /part2/evaluate` | 调用选手 `doc_qa`、`data_qa` 服务 |
| `POST /part3/evaluate_report` | 按报告文件路径评测 Part 3 |
| `POST /part3/evaluate_text` | 直接评测报告文本 |
| `POST /folder/evaluate` | 新增：读取固定答案文件夹 |

原有 CLI 脚本也继续保留在 `evaluator/` 中。

## 方式二：固定答案文件夹评测

每个队伍提交一个文件夹：

```text
team_x/
├── submission.json
├── part1/
│   └── result.csv
├── part2/
│   └── answers.json
└── part3/
    ├── report.md               # 也可为 report.docx 或 report.txt
    └── run_log.json            # 推荐提供；缺失时工具日志检查不得分
```

详细字段见 [submissions/FORMAT.md](submissions/FORMAT.md)。

评测单个答案文件夹：

```bash
python -m evaluator.folder_evaluator \
  --submission-dir submissions/team_x \
  --output outputs/team_x.json
```

批量评测：

```bash
python -m evaluator.folder_evaluator \
  --submissions-root submissions/official \
  --output outputs/batch_summary.json
```

批量模式把 `submissions/official/` 的每个直接子目录视为一个队伍，并使用原有公式在本批次参赛者之间归一化 Part 1 RMSPE。

单份模式不会虚构 Part 1 的 40 分制结果，只返回 RMSPE、RMSE、MAE，以及 Part 2/3 分数。最终总分需要批量模式才能得到。

## 文件夹评测 HTTP 示例

```bash
curl -X POST http://127.0.0.1:8010/folder/evaluate \
  -H 'Content-Type: application/json' \
  -d '{
    "submission_dir": "submissions/team_x",
    "output_path": "outputs/team_x.json"
  }'
```

## Part 3 内容评分

默认配置只执行确定性的报告结构评分，LLM 内容分状态为 `skipped`。如需启用内容评分，在 `organizer/config/folder_evaluation.json` 中配置 OpenAI-compatible 模型，并妥善通过内部配置管理 API Key；正式环境不建议把密钥提交进仓库。
