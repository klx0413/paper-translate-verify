---
name: paper-translate-verify
description: 把科研论文逐段翻译为可核验的双语对照结果：抽取并锁定术语表，按段翻译并保留数字、单位、引用标记、公式与否定/限定关系，确定性脚本逐段核验并指回原文定位；用于文献翻译、双语段落对齐与译文核验，不用于大意概括、摘要改写或一次性问答。
---

# 文献翻译：术语锁定 + 段落级双语对齐 + 硬核验

Challenge: `product-arena-01-5a9928c1`（阅读03｜文献翻译）。

聚焦子问题：**段落级双语对齐 + 确定性核验**。模型负责写译文措辞，脚本负责判定一段译文是否保留了
数字、单位、引用标记、公式、否定/限定词与锁定术语，并核对段落是否漏译、重复或错位，以及每个段落能否指回原文。

不要一次翻译整篇论文；按段分批翻译，每批一次模型请求。不要探索、不要重写脚本，直接按下面命令执行。

## 目录与环境

- Skill 根目录：本文件所在目录，评测时通常为 `/skills/weekly-skill`。
- 输入：`/input/case.json`、`/input/task.md`、案例指定的源文件（论文 PDF 或文本）。没有 `/input` 时用包内 `examples/` 自测，**不要自造正式案例**。
- 工作目录：`/app/work`（不存在则自动创建）；最终产物：`/app/output/result.json`。
- 预算：64 次模型请求、900 秒、单次回答 ≤16384 tokens（含推理）。先保交付，再改进。

## 流程（按顺序执行）

### 1. 读契约与源文件

- 读 `/input/case.json`：记下 `case_id`（**只能逐字复制**，自编号一律判 0）、材料清单、`output_contract`（若有）。
- 读 `/input/task.md`：确认目标语言与任务边界，不要依据错误的领域标签补造数据。
- 运行：

```bash
python3 /skills/weekly-skill/scripts/prepare.py \
  --case /input/case.json --input-root /input --work /app/work
```

该脚本抽取源文本到 `/app/work/source.txt`，并写 `/app/work/meta.json`（`case_id`、源文件名、语言猜测、字符数、页数）。
若源文件是不可读的扫描件（无文字层），脚本以非零码退出并说明；此时 `status=refused`，**不要翻译猜测的 OCR 文本**。
若脚本失败但平台提供了 `pdf-text-tool`/`pdf-render-tool`/`ocr-tool`，可先用平台工具导出文本再回填到 `/app/work/source.txt`。

### 2. 分段与特征抽取

```bash
python3 /skills/weekly-skill/scripts/segment.py \
  --work /app/work --output /app/work/segments.json
```

`segments.json` 每段含：`seg_id`、`locator`（页码/段号/区块）、`source`，以及抽取的
`numbers`、`number_units`、`citations`、`formulas`、`negation_cues`、`abbreviations`、`term_candidates`。
跨页/跨栏段落以 `locator` 记录接续；一个源段恰一个 `seg_id`，不重复、不错位。

### 3. 术语表抽取与锁定

```bash
python3 /skills/weekly-skill/scripts/glossary.py \
  --work /app/work --output /app/work/glossary.json
```

生成 `glossary.json` 骨架（`entries` 含 `source`、`target`(空)、`locked`(false)、`first_seen`、`count`、`sections`）。
你要为每个候选填 `target` 译名并把要强制统一的术语设 `locked: true`。规则：

- **只锁定确实出现在源文本中的术语**；不写材料里没有的术语，不依据领域标签凭空补术语。
- 同一源术语在标题、摘要、正文、图注、结论中必须使用同一译名。
- `unit_maps` 仅当 `task.md` 要求翻译单位名时填写；否则保留 SI 符号不译。

### 4. 逐段翻译

把 `segments.json` 按批（每批 3–6 段，控制单次回答 ≤16384 tokens）送入模型，产出 `/app/work/translation.json`：

```json
{"segments": [{"seg_id": "p1", "translation": "……", "rationale": "……", "uncertainty": "……"}]}
```

规则：

- 每个 `seg_id` 恰一条译文；译文为中文（或 `task.md` 指定的目标语言）。
- 数字、单位符号、`[n]`/`(Author, 2020)`/`\cite{...}` 引用标记、`$...$`/`\(...\)` 公式**原样保留**。
- 否定与限定（not/no/only/unless/although/however/rather than 等）必须保留，不得反转或漏掉。
- 指代对象、因果与让步关系要与原文一致；需要消解指代时在 `rationale` 写明。
- 译不准或拿不准处：在 `uncertainty` 写明并给出暂译，不要含混略过。
- `rationale` 写关键译法依据（术语、指代、关系、取舍）。

### 5. 硬核验（决定一段是否合格）

```bash
python3 /skills/weekly-skill/scripts/audit.py \
  --work /app/work --output /app/work/audit.json
```

脚本按段判定并写入 `audit.json`：数字多重集是否一致、单位是否缺失、引用标记是否缺失、公式是否缺失、
锁定术语目标词是否缺失、否定/限定词是否缺失、`seg_id` 覆盖/多余。`audit.issues` 列出失败段与原因。
若 `audit.issues` 非空，**只重译失败段**，再跑一次 audit；最多两轮，避免无谓消耗请求。

### 6. 汇总结果并校验

```bash
python3 /skills/weekly-skill/scripts/build_result.py \
  --case /input/case.json --work /app/work --output /app/output/result.json
python3 /skills/weekly-skill/scripts/validate_result.py \
  /app/output/result.json --case /input/case.json
```

- 退出码 0 且 `/app/output/` 下出现**名字正好是 `result.json`** 的文件即完成（不要叫 `results.json`）。
- 若 case.json 提供 `output_contract`：先把需要填的契约字段值写入 `/app/work/contract_values.json`（JSON 对象，字段名→值），
  `build_result.py` 会合并这些值；未填的契约字段保持 `null`，不编造。
- `build_result.py` 同时写 `/app/output/inventory.tsv`（产物清单）与 `/app/output/repro_manifest.json`（复跑信息）。

## result.json 约定

信封字段（必含）：`case_id`、`status`、`status_reason`、`sources`、`uncertainty`、`change_records`、`limits`。
追踪字段：`source_language`、`target_language`、`glossary`、`segments`、`audit`、`verification`。

- `status`：`success`（所有段通过核验）/ `partial`（有段失败或译文文件缺失）/ `refused`（源文件不可读）。
  不要把 `partial` 写成 `success` 来掩盖丢数字或漏段；无法判断的译法写进 `uncertainty`，不写成事实。
- 每个段：`source` + `translation` + `rationale` + `uncertainty` + `issues`（核验结果）。
- 若 case.json 提供 `output_contract`，`build_result.py` 核对其字段名是否齐全；缺失字段写 `null` 并在 `status_reason` 说明，不编造。
- 每次覆盖 `result.json` 前先备份到 `/app/work/result.prev.json`；`change_records`/`uncertainty` 只增不删。

## 失败与异常

- 源文件缺失/不可读：`refused`，`status_reason` 写清原因与可人工接管位置。
- 无文字层扫描件：停止，不翻译猜测 OCR 文本。
- 某段无译文：`partial`，不要用邻近段的摘要填充。
- 数字多重集不一致、缺引用/公式/单位、锁定术语目标缺失、否定/限定缺失：该段 fail。
- 材料没写的字段写「材料未说明」；做不到的写进 `limits`，不写成已完成。

## 自查（交付前）

```bash
python3 /skills/weekly-skill/scripts/run_example.py
```

跑通 `examples/minimal/`（**合成示例，非官方案例**）：验证完整流水线可运行，且篡改数字/锁定术语会被核验脚本抓出。
正式提交包中不得包含预制官方答案、密钥或缓存。
