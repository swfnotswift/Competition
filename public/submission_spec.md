# Submission Specification

## 1. 文件目的

本文档规定参赛者最终提交物的组织形式、命名方式和接口说明要求。

参赛者需要提交三个部分内容：

1. 预测 Pipeline MCP；
2. Skills/MCP 工具集合；
3. 智能体应用。

提交物应保证出题方评测系统能够自动启动、调用和复现结果。

---

## 2. 推荐提交目录结构

建议参赛者最终提交如下结构：

```text
submission/
├── README.md
├── requirements.txt
├── docker-compose.yaml
├── part1_pipeline_mcp/
│   ├── server.py
│   ├── train.py
│   ├── predict_pipeline.py
│   ├── models/
│   │   └── model_file
│   ├── configs/
│   └── README.md
│
├── part2_skills_mcp/
│   ├── server.py
│   ├── doc_qa.py
│   ├── data_qa.py
│   ├── visualize.py
│   ├── outputs/
│   └── README.md
│
└── part3_agent/
    ├── agent_config.md
    ├── dify_app_export.yml
    ├── openapi_tools.yaml
    ├── api_info.json
    ├── prompts/
    └── README.md
```

若参赛者使用其他结构，必须在顶层 `README.md` 中说明每个文件或目录的作用。

如果基于 Dify 平台参赛，`part3_agent/dify_app_export.yml` 和 `part3_agent/openapi_tools.yaml` 为必需提交物。

---

## 3. 第一部分提交要求：预测 Pipeline MCP

### 3.1 提交内容

第一部分应包含：

```text
1. 预测 Pipeline MCP 服务代码；
2. 模型训练代码；
3. 完整推理 Pipeline 代码；
4. 模型文件；
5. 启动说明；
6. 调用示例；
7. 依赖环境说明。
```

### 3.2 工具功能

预测 Pipeline MCP 必须能够接收原始 `unlabelled.csv`，并自动完成：

```text
数据读取
字段校验
数据清理
缺失值处理
特征工程
模型加载
预测推理
结果后处理
result.csv 生成
```

评测系统调用的是完整 Pipeline，而不是裸模型。

### 3.3 推荐工具名称

```text
predict_sales_pipeline
```

或：

```text
predict_sales
```

若使用其他名称，需要在提交说明中明确说明。

### 3.4 输入格式

```json
{
  "input_csv_path": "hidden/unlabelled.csv",
  "output_dir": "outputs/"
}
```

### 3.5 输出格式

```json
{
  "status": "success",
  "result_csv_path": "outputs/result.csv",
  "row_count": 41088,
  "message": ""
}
```

### 3.6 result.csv 格式

```csv
Id,Sales
1,4202.0
2,4926.0
3,8074.0
```

要求：

1. 必须包含 `Id` 和 `Sales` 两列；
2. 行数必须与输入 `unlabelled.csv` 一致；
3. `Id` 顺序必须与输入文件一致；
4. `Sales` 必须为非负数；
5. 不得输出额外字段。

---

## 4. 第二部分提交要求：Skills/MCP 工具集合

### 4.1 提交内容

第二部分应包含文档问答、数据问答和数据可视化工具。

建议至少提供以下工具：

```text
doc_qa
data_qa
visualize
```

若基于 Dify 平台参赛，必须同时提供 OpenAPI 工具定义文件，并保证以下 operationId 可被 Dify 导入：

```text
predict_sales_pipeline
doc_qa
data_qa
visualize
```

参考 `dify_support/openapi_tools.yaml`。

### 4.2 doc_qa

用于基于赛题语料回答文档问题。

推荐输入：

```json
{
  "question": "当前竞赛的评价指标是什么？",
  "corpus_dir": "corpus/"
}
```

推荐输出：

```json
{
  "answer": "本赛题第一部分使用 RMSPE 作为评价指标，RMSPE 越低越好。",
  "evidence": [
    {
      "source": "overview.txt",
      "text": "证据文本"
    }
  ],
  "status": "success",
  "message": ""
}
```

### 4.3 data_qa

用于基于 CSV 文件回答数据统计问题。

推荐输入：

```json
{
  "question": "训练集中销售额最大的是哪一天，多少？",
  "csv_path": "data/train.csv"
}
```

推荐输出：

```json
{
  "answer": "训练集中销售额最大的一条样本为 ...",
  "calculation": "计算过程说明",
  "result": {},
  "status": "success",
  "message": ""
}
```

### 4.4 visualize

用于生成数据可视化图表。

推荐输入：

```json
{
  "question": "绘制 Sales 分布直方图。",
  "csv_path": "data/train.csv",
  "output_dir": "outputs/charts/"
}
```

推荐输出：

```json
{
  "chart_path": "outputs/charts/sales_distribution.png",
  "chart_type": "histogram",
  "used_fields": ["Sales"],
  "description": "图表说明",
  "status": "success",
  "message": ""
}
```

---

## 5. 第三部分提交要求：智能体应用

### 5.1 提交内容

第三部分应提交智能体应用的配置、调用方式和说明文档。

如果使用 Dify，建议提交：

```text
1. Dify App 导出文件；
2. Dify App API 地址；
3. API Key 获取或配置说明；
4. Agent 编排说明；
5. 工具绑定说明；
6. Prompt 设计说明；
7. 报告生成示例。
```

### 5.2 智能体输入

智能体应能够接收：

```json
{
  "requirement_doc_path": "report_requirements/agent_requirement.docx",
  "template_doc_path": "report_requirements/report_template.docx",
  "train_csv_path": "source_data/train.csv",
  "unlabelled_csv_path": "hidden/unlabelled.csv",
  "scenario_path": "scenario/scenario.zip"
}
```

### 5.3 智能体输出

智能体最终应输出一份完整研究报告。

推荐输出格式包括：

```text
.docx
.pdf
.md
```

若输出为 `.md`，应保证图表路径和内容可被评测系统读取。

---

## 6. 顶层 README 要求

参赛者提交物中必须包含顶层 `README.md`，说明：

```text
1. 项目结构；
2. 环境依赖；
3. 启动命令；
4. 第一部分 Pipeline MCP 调用方式；
5. 第二部分 Skills/MCP 调用方式；
6. 第三部分智能体调用方式；
7. 重要配置文件；
8. 模型文件位置；
9. 已知限制。
```

---

## 7. 依赖环境要求

参赛者应提供：

```text
requirements.txt
```

或：

```text
environment.yml
```

如使用 Docker，也可提供：

```text
Dockerfile
docker-compose.yml
```

评测环境会优先根据参赛者提交的依赖文件构建运行环境。

---

## 8. 禁止行为

参赛者不得：

1. 访问隐藏标签文件 `label.csv`；
2. 在推理阶段读取真实 `Sales`；
3. 要求评测系统提供特征工程后的数据；
4. 手动修改评测输入文件；
5. 输出不符合格式要求的 `result.csv`；
6. 在智能体报告中编造未由数据或工具支持的结论；
7. 依赖未声明的外部服务；
8. 使用与提交说明不一致的工具接口。

---

## 9. 提交检查清单

提交前请确认：

```text
[ ] 第一部分 Pipeline MCP 可以启动
[ ] Pipeline MCP 可以接收原始 unlabelled.csv
[ ] Pipeline MCP 可以生成 result.csv
[ ] result.csv 只包含 Id 和 Sales 两列
[ ] 第二部分 doc_qa 工具可以调用
[ ] 第二部分 data_qa 工具可以调用
[ ] 第二部分 visualize 工具可以生成图表
[ ] 第三部分智能体可以调用前两部分工具
[ ] 智能体可以生成完整研究报告
[ ] README.md 已说明所有启动与调用方式
[ ] requirements.txt 或 environment.yml 已提供
[ ] 没有访问 hidden/label.csv 的逻辑
```
