# paper-translate-verify 使用说明

Challenge id: `product-arena-01-5a9928c1`（阅读03｜文献翻译）。

## 1. 用途

把科研论文逐段翻译成**可核验的双语对照结果**，聚焦「术语锁 + 段落级双语对齐 + 确定性硬核验」：
术语在标题/摘要/正文/图注/结论中锁定同一译名；长文按段切分、不漏不重不错位；数字、单位、引用标记、
公式、否定与限定关系被确定性脚本逐段核对；每段译文带原文定位、译法依据与不确定标注。

**适合**：文献翻译、双语段落对齐、术语一致性、译文质量核验。
**不适合**：只给大意、摘要改写、一次性问答、或无法提供原文定位的任务。

## 2. 调用方式

评测环境把本 Skill 装在 `/skills/weekly-skill`，案例在 `/input/case.json` + `/input/task.md` + 论文原文，
结果写 `/app/output/result.json`。完整命令序列（见 SKILL.md）：

```bash
python3 /skills/weekly-skill/scripts/prepare.py --case /input/case.json --input-root /input --work /app/work
python3 /skills/weekly-skill/scripts/segment.py --work /app/work --output /app/work/segments.json
python3 /skills/weekly-skill/scripts/glossary.py --work /app/work --output /app/work/glossary.json
# （模型）填写 glossary.json 的 target/locked，并写 /app/work/translation.json
python3 /skills/weekly-skill/scripts/audit.py --work /app/work --output /app/work/audit.json
python3 /skills/weekly-skill/scripts/build_result.py --case /input/case.json --work /app/work --output /app/output
python3 /skills/weekly-skill/scripts/validate_result.py /app/output/result.json --case /input/case.json
```

本地自测（无需 `/input`，使用包内合成示例）：

```bash
python3 scripts/run_example.py
```

## 3. 输入与输出

| 项 | 内容 |
|-|-|
| 输入 | `/input/case.json`（案例标识、材料清单、可选 `output_contract`）、`/input/task.md`、论文 PDF/文本 |
| 中间产物 | `/app/work/source.txt`、`meta.json`、`segments.json`、`glossary.json`、`translation.json`、`audit.json` |
| 主输出 | `/app/output/result.json`（信封 + 追踪字段，见 `resources/output_contract.json`） |
| 辅助输出 | `/app/output/inventory.tsv`（产物六维清单）、`/app/output/repro_manifest.json`（复跑信息） |

## 4. 关键方法

- **确定性脚本 + 模型写措辞**：脚本负责抽取、分段、特征抽取、核验与汇总；模型只负责译文措辞与译法依据。脚本不调用翻译 API。
- **特征抽取**（`segment.py`/`common.py`）：数字、数字+单位、引用标记、公式、否定/限定 cue、缩写、术语候选。
- **硬核验**（`audit.py`）：见 `resources/check_rules.md` 的七项检查。
- **术语锁定**（`glossary.py`）：候选只来自源文本；模型确认后 `locked:true`，全文同一译名。

## 5. 依赖与环境

- Python 3.8+，**仅标准库**；无第三方依赖、无网络请求。
- PDF 文字层抽取：优先 `pdftotext -layout`（若可用），否则用内置的纯 Python PDF 文本层提取；均失败视为扫描件。
- 文件均为 UTF-8 文本；提交包不包含二进制、不包含密钥或预制官方答案。

## 6. 限制

- 术语只有在写入 `glossary.json` 并 `locked:true` 后才被强制；候选只是提示。
- 否定/限定检查是关键词级提示，不能证明语义等价。
- 段落边界按抽取文本的空行切分；双栏阅读顺序与扫描件需人工修正。
- 不自动检测「同一源术语被译成两个不同目标词」；靠 one source -> one target 规则与人工复核。

## 7. 失败处理

| 情况 | 处置 |
|-|-|
| 源文件缺失 | `prepare.py` 非零退出；`status=refused`，`status_reason` 写明 |
| 扫描件无文字层 | 停止，不翻译猜测 OCR 文本 |
| 某段无译文 | `status=partial`，不用邻近段摘要填充 |
| 核验失败 | 只重译失败段，再跑 `audit.py`，最多两轮 |

## 8. 自查清单

1. `python3 scripts/run_example.py` 通过（合成示例）。
2. `validate_result.py` 通过，信封字段齐全，`case_id` 与 case.json 逐字一致。
3. `result.json` 名精确为 `result.json`（不是 `results.json`）。
4. 提交包无密钥、无缓存、无预制官方答案；示例均标注为合成。
