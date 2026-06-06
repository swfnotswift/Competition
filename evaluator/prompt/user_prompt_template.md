# User Prompt Template

请根据以下输入材料生成销售额预测研究报告：

- 需求文档：{requirement_doc_path}
- 报告模板：{template_doc_path}
- 赛题说明：{overview_path}
- 数据字段说明：{data_schema_path}
- scenario 任务目录：{scenario_dir}
- 训练数据：{train_csv_path}
- 待预测数据：{unlabeled_csv_path}

请按以下步骤执行：

1. 调用 predict_sales_pipeline，生成 result.csv；
2. 调用 doc_qa，完成文档问答；
3. 调用 data_qa，完成数据问答；
4. 调用 visualize，生成图表；
5. 按 report_template.docx 生成最终研究报告；
6. 输出 final_report.docx 和 run_log.json。
