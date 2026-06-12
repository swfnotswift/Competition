# 销售额预测智能体赛题材料说明

## 1. 项目概述

本项目用于组织“销售额预测智能体赛题”的完整出题材料。

赛题以 Rossmann 门店销售额预测任务为业务底座，要求参赛者完成从传统数据科学建模到工具封装、再到智能体报告生成的完整流程。

本版本额外补齐了 Dify 支撑闭环：参赛者可以通过 Dify Workflow/Chatflow 导入 OpenAPI 工具，调用预测 Pipeline、文档问答和数据问答工具；出题方可以使用 HTTP 评测器和冒烟测试脚本验证提交物是否可运行、可调用、可评分。

本赛题分为三个部分：

1. **预测 Pipeline 开发与发布**
   - 参赛者基于 `train.csv` 构建销售额预测 Pipeline；
   - 将完整推理流程封装为可调用的 MCP 工具；
   - 评测时由出题方输入隐藏的 `unlabelled.csv`；
   - Pipeline MCP 输出 `result.csv`；
   - 出题方使用隐藏标签 `label.csv` 计算 RMSPE 并赋分。

2. **技能开发**
   - 参赛者开发文档问答和数据问答相关 Skills/MCP 工具；
   - 出题方使用隐藏的 `scenario.zip` 进行测试；
   - 根据文档问答准确性和数据计算正确性评分。

3. **智能体开发**
   - 参赛者基于 Dify 等智能体平台构建报告生成智能体；
   - 智能体需要调用第一部分的预测 Pipeline MCP 和第二部分的 Skills/MCP 工具；
   - 最终生成完整的销售额预测研究报告；
   - 出题方根据报告准确性、完备性、工具调用正确性和格式规范评分。

---

## 2. 当前推荐目录结构

当前项目建议组织为：

```text
Competition/
├─evaluator
│  │  eval_part1_prediction.py
│  │  eval_part2_skills_template.py
│  │  eval_part3_agent_template.py
│  │  generate_gold_answers.py
│  │  validate_part2_case_structure.py
│  │  eval_config.yaml
│  │
│  └─prompt
│          system_prompt.md
│          user_prompt_template.md
│
├─hidden
│      label.csv
│      unlabelled.csv
│
├─public
│      agent_interface_spec.md
│      data_schema.md
│      demo.py
│      overview.txt
│      part2_case_design.md
│      pipeline_mcp_spec.md
│      report_scoring_rubric.md
│      scoring_rules.md
│      skill_interface_spec.md
│      submission_spec.md
│
├─report_requirements
│      agent_requirement.docx
│      report_template.docx
│
├─scenario
│      scenario.zip
│
├─source_data
│      train.csv
│      unlabelled.csv
│
├─supplementary_materials
│      agent_inputs_example.json
│      report_quality_checklist.json
│
├─doc
│      README.md
│      archived_participant_notes_2024.md
│      baseline_service_draft_config.md
│      dify_workflow_meeting_minutes.md
│      faq_shadow_questions.md
│      report_template_alternative.md
│      tool_contract_legacy_examples.md
│
├─test
│      test.zip
│
└─requirements.txt
```

---

## 3. 目录职责说明

### 3.1 evaluator/

`evaluator/` 用于存放出题方评测脚本、评测配置和提示词模板。

当前包含：

| 文件 | 作用 |
|---|---|
| `eval_part1_prediction.py` | 第一部分预测 Pipeline MCP 评测脚本 |
| `eval_part2_skills_template.py` | 第二部分 Skills/MCP 评测器模板 |
| `eval_part3_agent_template.py` | 第三部分智能体评测器模板 |
| `generate_gold_answers.py` | 根据 `train.csv` 自动生成数据问答标准答案 |
| `validate_part2_case_structure.py` | 检查第二部分测试用例结构是否完整 |
| `eval_config.yaml` | 出题方统一评测配置文件 |
| `prompt/system_prompt.md` | 第三部分智能体评测或报告生成系统提示词 |
| `prompt/user_prompt_template.md` | 第三部分智能体评测或报告生成用户提示词模板 |

说明：

- `evaluator/` 是出题方内部目录，通常不提供给参赛者；
- `eval_part1_prediction.py` 用于第一部分预测结果自动评分；
- `eval_part2_skills_template.py` 和 `eval_part3_agent_template.py` 是评测器模板，需要根据最终 MCP/Dify 调用方式补全调用逻辑；
- `eval_config.yaml` 用于统一配置隐藏数据路径、MCP 服务地址、Dify Agent API 地址、输出目录和超时时间。

---

### 3.2 hidden/

`hidden/` 用于存放正式评测隐藏数据。

当前包含：

| 文件 | 作用 |
|---|---|
| `unlabelled.csv` | 正式评测使用的隐藏待预测数据 |
| `label.csv` | `unlabelled.csv` 对应的真实标签，仅出题方可见 |

注意：

1. `hidden/label.csv` 不能提供给参赛者；
2. `hidden/unlabelled.csv` 不建议提前提供给参赛者；
3. 第一部分评测时，评测器会将 `hidden/unlabelled.csv` 输入参赛者的预测 Pipeline MCP；
4. 预测结果与 `hidden/label.csv` 对比，计算 RMSPE。

---

### 3.3 public/

`public/` 用于存放公开赛题说明文件和接口规范。

当前包含：

| 文件 | 作用 |
|---|---|
| `overview.txt` | 赛题总览、背景、任务目标和三部分任务说明 |
| `data_schema.md` | 数据字段说明、字段类型、字段含义、缺失值说明 |
| `pipeline_mcp_spec.md` | 第一部分预测 Pipeline MCP 接口规范 |
| `skill_interface_spec.md` | 第二部分 Skills/MCP 工具接口规范 |
| `agent_interface_spec.md` | 第三部分智能体接口规范 |
| `scoring_rules.md` | 总体评分规则 |
| `report_scoring_rubric.md` | 第三部分报告评分细则 |
| `part2_case_design.md` | 第二部分试题设计说明 |
| `submission_spec.md` | 参赛者最终提交物规范 |
| `demo.py` | 第一部分预测 Pipeline 示例代码 |

`public/` 中的文件可以提供给参赛者。

---

### 3.4 report_requirements/

`report_requirements/` 用于存放第三部分智能体报告生成要求和模板。

当前包含：

| 文件 | 作用 |
|---|---|
| `agent_requirement.docx` | 智能体最终报告生成需求说明 |
| `report_template.docx` | 智能体最终报告模板 |

该目录建议提供给参赛者，因为第三部分智能体需要根据这些文件生成研究报告。

---

### 3.5 scenario/

`scenario/` 用于存放正式评测隐藏真题。

当前包含：

| 文件 | 作用 |
|---|---|
| `scenario.zip` | 第二部分正式隐藏真题集合 |

注意：

1. `scenario.zip` 是正式评测用文件，不应提供给参赛者；
2. 其中应包含 5 组正式真题：
   - 3 组简单题；
   - 1 组中等题；
   - 1 组较难题；
3. 每组真题应包含：
   - 文档问答题；
   - 数据问答题；
   - 标准答案模板；
   - 评分规则。

---

### 3.6 source_data/

`source_data/` 用于存放选手可见的基础数据。

当前包含：

| 文件 | 作用 |
|---|---|
| `train.csv` | 公开训练数据 |
| `unlabelled.csv` | 公开调试用待预测数据 |

建议：

1. `source_data/train.csv` 提供给参赛者用于训练模型；
2. `source_data/unlabelled.csv` 可作为公开调试文件提供给参赛者；
3. 正式评测时使用 `hidden/unlabelled.csv`，而不是 `source_data/unlabelled.csv`；
4. 如果 `source_data/unlabelled.csv` 只是调试用文件，应在赛题说明中明确其不参与最终排名。

---

### 3.7 supplementary_materials/

`supplementary_materials/` 用于存放第三部分智能体评测和报告质量检查的辅助文件。

当前包含：

| 文件 | 作用 |
|---|---|
| `agent_inputs_example.json` | 智能体输入示例 |
| `report_quality_checklist.json` | 报告质量检查清单 |

建议：

- `agent_inputs_example.json` 可以公开，帮助选手理解第三部分输入格式；
- `report_quality_checklist.json` 如果只是出题方评分辅助文件，可以保留为内部材料；
- 若希望评分规则完全透明，也可以将该文件公开。

---

### 3.8 test/

`test/` 用于存放选手可见调试题。

当前包含：

| 文件 | 作用 |
|---|---|
| `test.zip` | 第二部分选手可见调试题集合 |

建议：

1. `test.zip` 应提供给参赛者；
2. 参赛者可以使用 `test.zip` 本地调试文档问答和数据问答工具；
3. `test.zip` 不参与正式排名；
4. 正式评测使用 `scenario/scenario.zip`。

---

### 3.9 doc/

`doc/` 用于存放文档问答干扰语料和工作人员调用说明。

当前包含：

| 文件 | 作用 |
|---|---|
| `README.md` | 工作人员项目调用说明、干扰文档用途和投放方式 |
| `archived_participant_notes_2024.md` | 历史版参赛者手册草案，用于干扰提交规范和接口名称检索 |
| `baseline_service_draft_config.md` | 过期 baseline 服务配置，用于干扰端口、健康检查和请求字段检索 |
| `dify_workflow_meeting_minutes.md` | 非正式 Dify Workflow 会议纪要，用于干扰节点设计和提示词检索 |
| `faq_shadow_questions.md` | 非正式 FAQ 影子问题，用于测试智能体是否误采信非权威答案 |
| `report_template_alternative.md` | 备选报告模板，用于干扰正式报告结构和评分细则检索 |
| `tool_contract_legacy_examples.md` | 旧版工具契约样例，用于干扰 OpenAPI 路径和请求体检索 |

注意：

1. `doc/` 默认不建议放入参赛者公开包；
2. 做文档问答抗干扰测试时，可将除 `doc/README.md` 之外的文件混入测试语料；
3. `doc/` 中的内容不作为正式赛题规则依据，正式规则以 `public/`、`tutorials/`、`dify_support/openapi_tools.yaml` 和评测器代码为准。

---

### 3.10 requirements.txt

`requirements.txt` 用于记录示例代码和评测脚本所需的基础依赖。

建议至少包含：

```text
pandas
numpy
scikit-learn
lightgbm
matplotlib
requests
PyYAML
python-docx
tqdm
```

如果后续评测器接入 MCP Client、Dify API、FastAPI 或 Docker，还需要继续补充依赖。

---

## 4. Dify 支撑与教程

本项目新增以下 Dify 支撑材料，用于保证赛题可以在 Dify 平台上完成解决和评估：

| 文件或目录 | 作用 |
|---|---|
| `dify_support/baseline_service.py` | FastAPI baseline 工具服务，暴露预测、文档问答、数据问答和 mock report 接口 |
| `dify_support/openapi_tools.yaml` | 可导入 Dify 的 OpenAPI 工具定义 |
| `dify_support/smoke_test.py` | 不依赖 Dify API Key 的端到端冒烟测试 |
| `dify_support/README.md` | Dify 支撑包说明 |
| `public/dify_integration_spec.md` | Dify Workflow/OpenAPI 工具接入规范 |
| `tutorials/organizer_guide.md` | 出题方完整使用教程 |
| `tutorials/participant_guide.md` | 参赛者完整使用教程 |
| `tutorials/evaluation_interfaces.md` | 结果测评接口、评测脚本参数和输出产物说明 |
| `doc/README.md` | 工作人员项目调用说明和干扰语料投放说明 |
| `CHANGELOG_DIFY_SUPPORT.md` | 本次 Dify 支撑改造修改清单 |

推荐先运行：

```powershell
cd Competition
python dify_support/smoke_test.py
```

通过后再在 Dify 中导入 `dify_support/openapi_tools.yaml`。

---

## 5. 推荐公开包与隐藏包划分

### 5.1 提供给参赛者的公开材料

建议打包为：

```text
public_release.zip
```

包含：

```text
public/
report_requirements/
source_data/train.csv
source_data/unlabelled.csv
test/test.zip
supplementary_materials/agent_inputs_example.json
```

可公开文件包括：

```text
public/overview.txt
public/data_schema.md
public/pipeline_mcp_spec.md
public/skill_interface_spec.md
public/agent_interface_spec.md
public/scoring_rules.md
public/report_scoring_rubric.md
public/part2_case_design.md
public/submission_spec.md
public/demo.py
report_requirements/agent_requirement.docx
report_requirements/report_template.docx
source_data/train.csv
source_data/unlabelled.csv
test/test.zip
```

可选公开：

```text
supplementary_materials/report_quality_checklist.json
```

如果希望减少评分细节泄漏，可不公开该文件。

---

### 5.2 出题方内部保留材料

以下内容不应提供给参赛者：

```text
hidden/
scenario/
evaluator/
```

其中：

```text
hidden/label.csv
hidden/unlabelled.csv
scenario/scenario.zip
```

必须保密。

---

## 6. 第一部分：预测 Pipeline 开发与发布

### 6.1 任务说明

参赛者需要基于 `source_data/train.csv` 构建销售额预测 Pipeline，并将完整推理流程封装为 MCP 工具。

该 MCP 工具必须能够接收原始 `unlabelled.csv`，并自动完成：

```text
数据读取
字段校验
数据清理
缺失值处理
特征工程
模型加载
预测推理
后处理
result.csv 生成
```

注意：评测系统调用的是完整预测 Pipeline MCP，而不是裸模型文件。

---

### 6.2 推荐工具名称

建议工具名称为：

```text
predict_sales_pipeline
```

或：

```text
predict_sales
```

---

### 6.3 输入格式示例

```json
{
  "input_csv_path": "hidden/unlabelled.csv",
  "output_dir": "outputs/"
}
```

---

### 6.4 输出格式示例

```json
{
  "status": "success",
  "result_csv_path": "outputs/result.csv",
  "row_count": 41088,
  "message": ""
}
```

---

### 6.5 result.csv 格式

```csv
Id,Sales
1,4202.0
2,4926.0
3,8074.0
```

要求：

1. 必须包含 `Id` 和 `Sales` 两列；
2. `Id` 必须与输入 `unlabelled.csv` 一一对应；
3. 输出行数必须与输入样本数一致；
4. 不得改变样本顺序；
5. `Sales` 必须为非负数；
6. 不得输出额外列。

---

### 6.6 第一部分评测脚本

第一部分评测脚本为：

```text
evaluator/eval_part1_prediction.py
```

该脚本支持两种评测方式。

#### 方式一：直接评测已有 result.csv

```bash
python evaluator/eval_part1_prediction.py \
  --input-csv hidden/unlabelled.csv \
  --label-csv hidden/label.csv \
  --result-csv outputs/result.csv \
  --output-json outputs/part1_metrics.json
```

#### 方式二：调用预测 Pipeline HTTP 服务

```bash
python evaluator/eval_part1_prediction.py \
  --input-csv hidden/unlabelled.csv \
  --label-csv hidden/label.csv \
  --predict-url http://127.0.0.1:8000/predict_sales_pipeline \
  --prediction-output-dir outputs/part1_prediction \
  --output-json outputs/part1_metrics.json
```

---

## 7. 第二部分：技能开发

### 7.1 任务说明

参赛者需要开发文档问答和数据问答相关 Skills/MCP 工具。

建议至少包含以下两个工具：

```text
doc_qa
data_qa
```

---

### 7.2 工具功能

| 工具 | 功能 |
|---|---|
| `doc_qa` | 根据赛题文档和语料回答问题 |
| `data_qa` | 根据 CSV 数据回答统计分析问题 |

---

### 7.3 测试文件

参赛者可使用：

```text
test/test.zip
```

进行本地调试。

正式评测使用：

```text
scenario/scenario.zip
```

该文件对参赛者不可见。

---

### 7.4 数据问答标准答案生成

正式评测前，出题方可运行：

```bash
python evaluator/generate_gold_answers.py \
  --train-csv source_data/train.csv \
  --output scenario/gold_answers.json
```

该文件用于第二部分数据问答自动评分。

---

### 7.5 Case 结构检查

如果将 `test.zip` 或 `scenario.zip` 解压后，可运行：

```bash
python evaluator/validate_part2_case_structure.py \
  --cases-dir scenario/extracted
```

根据实际解压目录调整 `--cases-dir`。

---

## 8. 第三部分：智能体开发

### 8.1 任务说明

参赛者需要基于 Dify 等智能体平台构建报告生成智能体。

该智能体应能够调用：

```text
预测 Pipeline MCP
文档问答工具
数据问答工具
```

并生成完整销售额预测研究报告。

---

### 8.2 报告要求

报告应包含：

1. 任务背景；
2. 数据集说明；
3. 评价指标说明；
4. 预测 Pipeline 方法；
5. 预测结果分析；
6. 文档问答结果；
7. 数据问答结果；
8. 结论与业务建议。

具体要求见：

```text
report_requirements/agent_requirement.docx
report_requirements/report_template.docx
```

---

### 8.3 第三部分评测脚本

第三部分评测器模板为：

```text
evaluator/eval_part3_agent_template.py
```

该脚本需要根据最终 Dify Agent API 或 MCP 调用方式进行补全。

---

## 9. 评分规则

建议总分为 100 分：

| 部分 | 名称 | 分值 |
|---|---|---:|
| 第一部分 | 预测 Pipeline 开发与发布 | 40 |
| 第二部分 | 技能开发 | 20 |
| 第三部分 | 智能体开发 | 40 |

---

### 9.1 第一部分评分

第一部分使用 RMSPE 作为评价指标。

```text
RMSPE = sqrt(mean(((y_i - yhat_i) / y_i)^2))
```

真实销售额为 0 的样本在计算时忽略。

RMSPE 越低越好。

归一化公式：

```text
score = ((max_rmspe - current_rmspe) / (max_rmspe - min_rmspe)) * 40
```

---

### 9.2 第二部分评分

第二部分满分 20 分。

建议 5 组正式真题，每组 4 分：

```text
文档问答：2.0 分
数据问答：2.0 分
```

---

### 9.3 第三部分评分

第三部分满分 40 分。

建议评分结构：

| 指标 | 分值 |
|---|---:|
| 报告准确性 | 16 |
| 报告完备性 | 10 |
| 工具调用正确性 | 6 |
| 工具结果整合质量 | 4 |
| 模板格式规范 | 4 |

---

## 10. 当前材料完整性检查

### 10.1 已具备内容

当前已经具备：

1. 公开赛题说明；
2. 数据字段说明；
3. 预测 Pipeline MCP 接口规范；
4. 第二部分 Skills/MCP 接口规范；
5. 第三部分智能体接口规范；
6. 总体评分规则；
7. 第三部分报告评分细则；
8. 第二部分试题设计说明；
9. 统一提交规范；
10. 公开训练数据；
11. 公开调试用 `unlabelled.csv`；
12. 隐藏正式评测数据；
13. 隐藏标签文件；
14. 第二部分选手调试题；
15. 第二部分正式隐藏真题；
16. 第三部分报告需求文档；
17. 第三部分报告模板；
18. 第一部分评测脚本；
19. 第二部分评测器模板；
20. 第三部分评测器模板；
21. 数据问答标准答案生成脚本；
22. 统一评测配置文件；
23. 基础环境依赖文件。

---

### 10.2 仍需根据实际平台补全的内容

当前材料层面已经基本完整，但正式比赛前还需要根据实际运行环境补全以下内容：

#### 1. 第二部分 MCP/Dify 调用逻辑

`eval_part2_skills_template.py` 中需要补全真实工具调用逻辑。

需要确定：

```text
Skills 是 MCP Server 形式
还是 Dify 工具形式
还是普通 HTTP API 形式
```

#### 2. 第三部分 Dify Agent 调用逻辑

`eval_part3_agent_template.py` 中需要补全 Dify Agent API 调用方式。

需要确定：

```text
Dify App API 地址
API Key
请求参数格式
返回报告格式
```

#### 3. 评测环境隔离方案

正式评测时建议使用：

```text
Docker
独立虚拟环境
只读 hidden 数据挂载
运行超时限制
日志保存
```

#### 4. 统一启动协议

需要要求参赛者在提交物中明确：

```text
第一部分 Pipeline MCP 如何启动
第二部分 Skills/MCP 如何启动
第三部分智能体如何调用
```

这些内容应由 `public/submission_spec.md` 约束。

---

## 11. 推荐下一步操作

### 11.1 安装依赖

```bash
pip install -r requirements.txt
```

---

### 11.2 运行 demo.py 检查第一部分 baseline

```bash
python public/demo.py \
  --data-dir source_data \
  --output-dir outputs/baseline
```

预期输出：

```text
outputs/baseline/
├── valid_predictions.csv
├── result.csv 或 submission.csv
├── metrics.csv
└── model.txt
```

如果 `demo.py` 输出文件名仍为 `submission.csv`，建议改为 `result.csv`，与赛题接口保持一致。

---

### 11.3 测试第一部分评测器

如果已有预测文件：

```bash
python evaluator/eval_part1_prediction.py \
  --input-csv hidden/unlabelled.csv \
  --label-csv hidden/label.csv \
  --result-csv outputs/result.csv \
  --output-json outputs/part1_metrics.json
```

---

### 11.4 生成第二部分标准答案

```bash
python evaluator/generate_gold_answers.py \
  --train-csv source_data/train.csv \
  --output scenario/gold_answers.json
```

---

### 11.5 解压并检查 scenario

```bash
mkdir -p scenario/extracted
unzip scenario/scenario.zip -d scenario/extracted

python evaluator/validate_part2_case_structure.py \
  --cases-dir scenario/extracted
```

---

## 12. 推荐最终发布包

### 12.1 选手公开包

建议最终给选手：

```text
public_release.zip
```

包含：

```text
public/
report_requirements/
source_data/train.csv
source_data/unlabelled.csv
test/test.zip
supplementary_materials/agent_inputs_example.json
```

可选公开：

```text
supplementary_materials/report_quality_checklist.json
```

---

### 12.2 出题方评测包

出题方内部保留：

```text
internal_eval.zip
```

包含：

```text
hidden/
scenario/
evaluator/
requirements.txt
```
