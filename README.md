# paper-translate-verify

一个可被 Agent 调用的**文献翻译 Skill**，用于 Playground 题目「阅读03｜文献翻译」（`product-arena-01-5a9928c1`）。

聚焦子问题：**术语锁定 + 段落级双语对齐 + 确定性硬核验**——把科研论文逐段翻译成可核验的双语对照结果，
确保术语在标题/摘要/正文/图注/结论中同一译名，长文不漏段、不重复、不错位，数字、单位、引用标记、公式、
否定与限定关系被脚本逐段核对，每段译文带原文定位与译法依据。

## 设计

「模型写措辞，脚本做判定」：

| 脚本 | 作用 |
|-|-|
| `scripts/prepare.py` | 定位源文件、抽取文字层（扫描件无文字层时如实报失败） |
| `scripts/segment.py` | 按段切分 + `seg_id`/`locator` + 特征抽取 |
| `scripts/glossary.py` | 只从源文本生成术语候选，锁定后全文同译名 |
| `scripts/audit.py` | 七项硬核验（段覆盖/数字/引用/公式/单位/锁定术语/否定限定） |
| `scripts/build_result.py` | 汇总 `result.json` + `inventory.tsv` + `repro_manifest.json` |
| `scripts/validate_result.py` | 信封字段与 `case_id` 校验 |

详见 `SKILL.md`（调用流程）、`USAGE.md`（使用说明）、`SUBMISSION.md`（方案说明）、`resources/`（契约与规则）。

## 本地自测

```bash
python3 scripts/run_example.py
```

`examples/minimal/` 是**合成示例**（非官方案例），自测验证「正确译文全部通过、篡改数字/锁定术语被脚本抓出」。

## 依赖

Python 3.8+，仅标准库，无网络、无第三方依赖。
