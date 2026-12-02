# intel-normalize — 发布日期解析与发布机构名称规范化

情报简报模块的两个**纯函数**实现（虚构示例数据，不含任何真实机构或个人信息）。

- `normalize_date(raw, page_meta, fetched_at) -> (date, confidence, source)`
- `normalize_publisher(raw, source) -> canonical_name`（含 `publisher_unverified` 标记）

## 依赖与运行环境

- Python 3.9+（实测 3.11.9）
- 运行时依赖：`PyYAML>=6.0`（仅显式加载器 `load_alias_dict` 用；默认字典为内联常量，导入期不读文件）
- 测试依赖：`pytest>=8.0`、`hypothesis>=6.0`
- 无网络、无数据库、无外部账号；两个函数均为纯函数（同输入必得同输出，不读写全局状态）

安装：

```
python -m pip install -r requirements.txt
```

运行全部测试：

```
python -m pytest -q
```

预期输出末行：`147 passed in ~11s`（见 `docs/checks/pytest-all.log`）。

## 目录结构

```
intel_normalize/
  __init__.py                    # 导出 DateResult / normalize_date / PublisherResult / normalize_publisher
  dates.py                       # 日期规范化（正文 → meta → URL 三级回退）
  publishers.py                  # 机构名规范化（内联别名字典常量 + 部门后缀剥离 + 回退）
  resources/publisher_aliases.yaml  # 虚构别名字典示例
tests/
  test_dates.py                  # 46 条核心日期用例 + 中文复合数/闰年/缺失/回退/三元组检查
  test_dates_property.py         # 属性测试（推断不晚于抓取日期、02-29 只落真闰年）
  test_publishers.py             # 15 条命中 + 标准名自匹配 + 未命回退 + 纯函数/只读/注入
scripts/
  ac_matrix.py                   # 输出机器可读 AC 用例矩阵
  reverse_control.py             # 反向对照：故意断言错误值，证明断言有效
docs/checks/                     # 真实测试日志
```

## 设计决策与实现要点

### normalize_date

1. **解析顺序**：正文 `raw` → page_meta 的 `article:published_time` 再 `PubDate` → URL 路径（`url`/`canonical_url`）。先命中者胜，`source` 标记来源为 `body`/`meta`/`url`/`none`。
2. **支持格式**：`2026-11-03`、`2026/11/03`、`2026.11.03`、`2026年11月3日`、`二〇二六年十一月三日`、`发布时间：11-03`（缺年份）等；中文数字年/月/日按 `〇零一二三…十` 解析。
3. **缺年份推断**：以 `fetched_at` 为上限；若“抓取年 + 月日”晚于抓取日期，则回退一年，保证推断结果**不晚于**抓取日期。`fetched_at` 缺失时无法推断，返回空（绝不猜年份）。
4. **绝不静默用抓取日期**：正文/meta/URL 都找不到日期时返回 `date=None`、`confidence=0.0`、`source="none"`，`need_manual_date` 为 True。抓取日期只用于缺年份推断，绝不冒充发布日期。
5. **返回值**：`DateResult` 是 `(date, confidence, source)` 三元组（可直接解包），`need_manual_date` 为派生属性（`date is None`）。

### normalize_publisher

1. **YAML 别名字典**：`resources/publisher_aliases.yaml` 为每个标准名列出简称/全称/带部门后缀等写法（示例全部虚构）。
2. **匹配**：NFKC 规范化并去除内部空白后精确匹配；未命中再尝试剥离部门后缀（如“办公室”“综合处”“秘书处”…）后匹配；仍不中则做最长包含匹配（应对“据XX局消息”式写法）。
3. **回退**：未命中字典时回退到来源名（无来源则回退清洗后的原文），并置 `publisher_unverified=True`，绝不臆造标准名。
4. **返回**：`PublisherResult(canonical_name, publisher_unverified, matched_alias)`。

## 逐条 AC 核对表

> 以下“测试用例名”“证据文件:行号”均由仓库内真实文件对应；数字来自实测日志。

### AC1 — 40 条日期用例（含中文数字、缺年份、跨年）解析结果全部正确

| 工单要点 | 证据文件:行号 | 测试用例 | 判定依据 |
| --- | --- | --- | --- |
| ≥40 条日期用例 | `tests/test_dates.py:12-67`（CASES 共 46 条，含 F05 URL 结尾日期） | `test_case_count_is_at_least_40` | `docs/checks/ac1-dates.log` → `107 passed`；`docs/checks/ac-cases.log` → `AC1 summary: 46/46 date cases passed` |
| 含中文数字 | `tests/test_dates.py:25-32`（B01–B08） | `test_normalize_date_cases[B01..B08]` | 同上，逐条 PASS |
| 含缺年份 | `tests/test_dates.py:34-45`（C01–C08、D01–D03） | `test_normalize_date_cases[C..D..]` | 同上，逐条 PASS |
| 含跨年 | `tests/test_dates.py:35,36,39,41,44,45`（C02/C03/C06/C08/D02/D03 回退一年） | `test_normalize_date_cases[C02,C03,C06,C08,D02,D03]` | 同上，逐条 PASS |
| 全部正确（pytest） | `docs/checks/ac1-dates.log` | 全部 `test_dates.py` | 末行 `107 passed in ~1s` |

### AC2 — 缺年份推断不会得到晚于抓取日期的日期（属性测试）

| 工单要点 | 证据文件:行号 | 测试用例 | 判定依据 |
| --- | --- | --- | --- |
| 属性测试：任意月日 + 任意抓取日期，推断结果 ≤ 抓取日期 | `tests/test_dates_property.py:16-29` | `test_inferred_year_never_after_fetch`（Hypothesis 500 例） | `docs/checks/ac2-property.log` → `4 passed` |
| 边界补充 | `tests/test_dates.py:101-114` | `test_missing_year_inference_not_after_fetch` | `docs/checks/ac1-dates.log` 内 PASS |

### AC3 — 找不到日期时返回空并标 need_manual_date，而非抓取日期

| 工单要点 | 证据文件:行号 | 测试用例 | 判定依据 |
| --- | --- | --- | --- |
| 找不到返回空 + need_manual_date | `tests/test_dates.py:58-61`（G01–G04）与 `81-89` | `test_need_manual_date_flag[G..]` | `docs/checks/ac3-missing-date.log` → `52 passed`；`ac-cases.log` AC3 行 `need_manual_date=True` |
| 绝不返回抓取日期 | `tests/test_dates.py:92-99` | `test_missing_date_never_uses_crawl_date`（4 种抓取日期） | 同上，断言 `result.date != crawl` 通过 |

### 交付物 — 两个函数 / YAML 别名字典 / 15 条机构用例 / README

| 交付物 | 证据文件:行号 | 用例/说明 | 判定依据 |
| --- | --- | --- | --- |
| 两个纯函数 | `intel_normalize/dates.py:1`、`intel_normalize/publishers.py:1` | `normalize_date` / `normalize_publisher` | `docs/checks/pytest-all.log` → `145 passed` |
| YAML 别名字典示例 | `intel_normalize/resources/publisher_aliases.yaml:1-37` | 6 个虚构标准名及别名 | 目录结构/文件存在 |
| ≥15 条机构用例 | `tests/test_publishers.py:21-37`（HIT_CASES 15 组 P01–P15） | `test_alias_hit[P01..P15]` | `docs/checks/publishers.log` → `36 passed`；`ac-cases.log` → `PUB summary: 15/15 publisher cases passed` |
| README | 本文件 | 运行与测试方法 | — |

## 逐条复跑命令与期望输出

```
# AC1：46 条日期用例（含 F05 URL 结尾日期）
python -m pytest tests/test_dates.py -q
# 期望末行：107 passed

# AC2：属性测试（Hypothesis）
python -m pytest tests/test_dates_property.py -q
# 期望末行：4 passed

# AC3：缺失日期用例
python -m pytest tests/test_dates.py -q -k "missing or need_manual"
# 期望末行：52 passed, 55 deselected

# 机构用例
python -m pytest tests/test_publishers.py -q
# 期望末行：36 passed

# 全部测试
python -m pytest -q
# 期望末行：147 passed

# 机器可读 AC 矩阵
python scripts/ac_matrix.py
# 期望末行：AC3|...|need_manual_date=True|PASS

# 反向对照：故意断言错误值，应触发 AssertionError
python scripts/reverse_control.py
# 期望末行：reverse-control: 3/3 checks confirmed
```

对应日志位于 `docs/checks/`：`ac1-dates.log`、`ac2-property.log`、`ac3-missing-date.log`、`publishers.log`、`pytest-all.log`、`ac-cases.log`、`reverse-control.log`、`environment.log`。

## 反向对照（证明测试非空跑）

`scripts/reverse_control.py` 故意用错误期望断言（错误的推断年份、用抓取日期冒充缺失日期、错误的机构标准名），三项均真实抛出 `AssertionError`，输出 `reverse-control: 3/3 checks confirmed`（见 `docs/checks/reverse-control.log`）。

## 健壮性说明

- `normalize_date` 的 meta/URL 分支使用 `allow_md=False` 与全 `Y-M-D` 正则：meta 只接受绝对时间戳、URL 只接受完整年月日，二者**不参与**缺年份推断，从而保证所有缺年份推断只发生在正文且严格以 `fetched_at` 为上限（AC2）。

- **内联只读常量、导入期零 I/O**：别名字典内联为模块级不可变常量 `DEFAULT_ALIASES = types.MappingProxyType({...})`，模块导入时不读任何文件、不做反序列化；`normalize_publisher` 每次只读取该固定映射，函数体内零 I/O、零全局突变，保持纯函数。`get_alias_dict()` 返回同一不可变对象；`alias_lookup` 参数允许调用方注入自定义映射。
- **加载失败抛明确异常**：`load_alias_dict` 对文件缺失/格式错误抛 `AliasDictError`（不再静默吞掉）；调用方据此显式失败而非拿到空字典静默回退。
- **标准名自匹配**：YAML 中每个标准名本身也列入 `aliases`，`load_alias_dict` 同时把标准名写入 lookup，故用标准名原文调用返回自身且 `publisher_unverified=False`。
- 部门后缀表覆盖 办公室/综合处/秘书处/科研部/数据资源部/信息处 等，剥离后缀后仍可命中标准名。
- 最长包含匹配按「最长优先、同长按标准名字典序」确定，结果可复现。

## 未覆盖说明

- 未实现时区换算：日期仅取日历日期，`article:published_time` 若带时区偏移不改变日历日期语义（情报简报按发布地日历日归档）。
- 未做繁体/异体字归一：中文数字按 `〇零一二三…十` 集合解析，繁体数字不在范围内。
- 未接入真实抓取管线：本工单只交付纯函数与字典，抓取与入库由其他工单负责（README 已写明对接点：调用方传入正文、page_meta、fetched_at）。
