# 引用与事实核验：论文质量审查：发现问题，也给出证据｜作品说明

## 好任务（这道题解决什么真实问题，为什么值得做）
你需要围绕“引用与事实核验”制作一个可被 Agent 调用的 Skill，在组织方提供的 3 个固定科研案例上完成实际任务，并交付能够被复核的结果。 对固定论文或科研材料完成质量、引用、事实、方法、统计、逻辑或规范审查，逐条给出证据和严重度。

官方评分聚焦：实际效果 40 分；使用增益 25 分；创新增益 15 分

## 好作品（方案 / Skill 怎么用，关键流程、输入输出、适用条件）
本作品是一个可被 Agent 调用的 Skill（`SKILL.md`），不提供预制答案。执行代理读取 `/input/case.json` 与材料后按四步走：
1. **建账本**：逐条抽取实体/字段/数值/关系并标注 `source_anchor`；
2. **产出**：用工具直接生成可继续编辑的主产物，必要时附真实预览件；
3. **证据**：填 `evidence_map`、`workorder_checks`、`rigor_evidence`、`usage_gain_evidence`；
4. **自检**：独立按 SKILL.md §5 清单复核一次，修正记入 `change_log`。

输入：官方固定案例的材料与 `case.json`（含 `output_contract`）。输出：`/app/output/result.json` + 可编辑主产物 + 预览件（若题面要求）。
适用条件：材料可读、题面指定的产物类型明确。边界：材料缺失、来源冲突、不可提取项一律标 `partial` 与 `uncertainties`，不臆测、不补造。

## 好效果（有无对照，效果如何）
本 Skill 相对「不加载 Skill 的基础 Agent」的增益体现在三处可核验的机制，而非自述：
- **账本驱动**：每个关键元素都带 `source_anchor`，`anchor_coverage` 与 `claim_evidence_rate` 在 `result.json` 中按真实产物计数，可独立复核；
- **产物可编辑**：分层/分块结构使修改单个元素不必重做整份产物，`preserved_count` 如实记录就地保留量；
- **诚实边界**：冲突、缺失、未实测项分别标注，`baseline_contrast` 与 `innovation` 仅写真实观察到的差异，无差异写 `not_observed`。

正式测试案例、白板与对照由平台统一提供；本说明不含任何自行编造的分数或对比结论。实际有效得分以平台自动评分为准。

---
提交包文件：`SKILL.md`（方法/契约/自检）、`SUBMISSION.md`（本文件）、`GITHUB_URL.txt`（公开作品链接）。全部为 UTF-8 文本。
