# S06｜规范导出与文件检查｜作品说明

## 好任务

面向「科研图在作图软件里预览正常，导出后却出现边缘文字被裁、特殊符号缺失、文件打不开，或物理尺寸/分辨率/颜色模式/字体/线宽不符合要求」这一真实交付问题。输入为技术要求 JSON 与提供 `make_figure()` 的 Python 作图脚本；期望产出为按 `file_name` 指定名称与格式导出的 TIFF/PDF/EPS 文件、逐项如实实测的 `preflight.json`，以及 `result.json`。明确不处理：新增科学数据分析或重新设计科研内容、把改 dpi 标签或插值放大冒充恢复原生高分辨率、在未实际运行的情况下声称软件兼容。

## 好作品

入口 `SKILL.md` 定义「解析 required → 准备 export_artwork.py → 真实实测 → 写 preflight.json → 诚实裁定 → 交付」六步。运行时脚本调用方式固定为 `export_artwork.py <要求.json> <作图脚本.py> <输出目录>`；本包已提供 `export_artwork.py`，直接调用。核心判断规则：`preflight.json` 每项含 `required`/`measured`/`pass`，`measured` 必须来自对真实生成文件的实测读取（格式、物理尺寸、真实 DPI 与像素尺寸、颜色模式、压缩、字体嵌入、透明度、线宽、文件大小、矢量图元），并以 `all_pass` 汇总；未实测项标 `not_measured`。任一项不通过即 `all_pass=false`、`status=partial` 并写明原因。产物为图文件、`preflight.json`、`result.json`。提交包只含 UTF-8 文本，不含凭证。

## 好效果

本 Skill 的可核验机制：① `preflight.json` 的 `measured` 与 `required` 分离且来自真实文件读取，评审可独立复核每项 `pass`；② 渲染检查单列 `render_checks`，覆盖文字缺失、边缘裁切、排版错乱；③ 对「改 dpi 标签/插值放大」「未运行却声称软件兼容」设显式禁令，避免用假合规换分。这是机制说明，不是效果宣称：正式评分由平台用不同图稿与技术要求让 AI 按 Skill 执行导出脚本，依据实际文件与预检报告按四项官方考察内容评测；本说明不含任何自行编造的分数或未做过的验证。局限：运行环境缺少目标格式所需依赖、字体不可用、配置要求自相矛盾时会标 `partial` 与 `uncertainties`，不假报导出合规。

---
提交包文件：`SKILL.md`（方法/契约/自检）、`SUBMISSION.md`（本文件）、`GITHUB_URL.txt`（第一行 GitHub 链接，第二行相对文件路径）、`export_artwork.py`（题面指定的运行时脚本）。全部为 UTF-8 文本，不含二进制文件，不含任何账号凭证。
