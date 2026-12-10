# Nextflow Resume Atlas · 两次运行的证据工作台

[English](README.md) · [打开真实案例](https://master-626.github.io/nextflow-resume-atlas/demo.html) · [下载离线版](https://github.com/Master-626/nextflow-resume-atlas/releases/tag/v1.0.0) · [操作实录](https://master-626.github.io/nextflow-resume-atlas/#watch)

![含真实工作台预览的产品封面](docs/media/cover.png)

**哪些任务又跑了？为什么这样判断？** 面向维护 Nextflow 工作流、需要给同事交接排查结果的工程师。Atlas 在整次运行范围整理任务，不把短哈希、任务编号或表格顺序当作跨轮身份；不能配对时保留歧义。它只读导出的采集件，不启动他人的脚本，也不打开或修复缓存。

**运行要求：** Python 3.10 或更新版本，无运行时依赖，无需安装 Java、Nextflow 或服务器。生成的报告可直接从本地文件打开。

### 第一次审阅

解压 Release 中的 **nextflow-resume-atlas-1.0.0-offline.zip**。在解压目录用 Python 3.10 或更新版本运行：

```console
python resume-atlas.pyz compare examples/real/base examples/real/input-change --out my-review
```

双击 **my-review/index.html**，不需要服务器。自动化读取旁边的 **report.json**。源码目录将命令前缀换为 `python -m resume_atlas` 即可。还没有 Python？用浏览器直接打开包内 **docs/demo.html**，先查看已生成的真实案例。

源码命令在仓库根目录执行。输出目录必须是两个采集目录之外的新目录，不覆盖已有报告。成功返回退出码 **0**；输入或文件系统错误返回 **2**，并给出简短诊断。

- **先看执行事实**：后一次运行有多少尝试实际完成或失败，多少标为缓存命中。时间是后轮已执行、且有计时的任务时长之和，不是工作流墙钟时间，更不是节省的费用。
- **再看解释**：筛选 Confirmed / Inferred / Unknown，点选记录查看两轮状态、身份依据、差异分量和来源。只有在两侧都有依赖证据时，才将对应下游变化列作推断。
- **最后决定交接内容**：普通 HTML 包含本地名称，不要直接转发。界面可预览并下载脱敏 JSON；需要让同事也能浏览时，另生成脱敏 HTML 和 JSON：

```console
python resume-atlas.pyz compare examples/real/base examples/real/input-change --out handoff --share
```

共享版用别名取代任务、键和过程，不携带目录、脚本、原始输入、哈希或用时，但**计数、状态和依赖结构仍然可辨认**。先判断这些结构能否对外披露。

### 哪些结论可以写进报告

| 分类 | 可以写 | 不能写 |
|---|---|---|
| 已证实 | 日志记录到特定哈希分量变化；或 trace 明确标为 CACHED。 | 该变化是唯一重算原因；命中的是指定基线的缓存。 |
| 推断 | 上游任务有变化、两轮都有直接依赖证据，子任务的变化仅在已知输入分量上。 | 下游全部变化必定由它引起。 |
| 无法判断 | 恢复基准哈希相同却重新执行，或者记录不完整、重试歧义。 | 一定删了工作文件，或工作目录哈希变化必然代表脚本改了。 |

[上游工单](https://github.com/nextflow-io/nextflow/issues/4367)记录了手动比较两份日志的成本，该工单已关闭。[Nextflow 官方文档](https://docs.seqera.io/nextflow/cache-and-resume)已有基于 lineage 的单任务比较。Atlas 的边界是**整次工作流的保守对齐、按证据归类、重复差异归组及可控交接**，不替代 Nextflow 自己的调试命令。

### 换成自己的数据

每轮一个目录，必需文件 **trace.tsv** 至少有四列：`task_id`、`name`、`hash` 和 `status`。若有原生 `-dump-hashes json` 日志，保存为同目录的 **hashes.log**。可选侧表用来声明真正稳定的身份、验证过的边和分量含义。没有证据就不填。默认不信任显示标签；可参考 [引擎契约](docs/engine.md)。输出必须是新目录；纠正错误输入后可重试，不会覆盖以前的报告。

比较前可先检查单个采集目录，无需生成报告：

```console
python -m resume_atlas validate examples/real/base
```

该样例输出 `Resume Atlas: valid capture; 4 tasks; 2 dependency edges.`。`validate` 与 `compare` 共用文件格式、侧表和依赖图校验，只读已知采集文件，不生成文件，也不输出任务名称或路径。缺少可选证据时在 stderr 提醒并返回 0；输入无效时返回 2。校验通过只表示格式有效，跨轮配对仍可能缺少证据。此命令适用于当前源码及从当前源码重建的 zipapp。

### 真实对照与复现

`examples/real` 中包含固定 **Nextflow 25.10.2** 实际运行的两级排序/行数统计。选择 `base` 为基线，分别与 `resumed`（原样恢复）、`reordered`（调换输入顺序）、`input-change`（只改一份输入）、`script-change`（改排序命令）、`missing-output`（只移除受控输出）和 `recovered`（重新恢复）比较。干预事实保存在实验记录中，**不喂给分析器当作猜测提示**。另有完全离线的 `examples/synthetic`，覆盖歧义与证据缺失。

先安装一次开发检查工具；程序本身仍无运行时依赖，测试使用本地样例：

```console
python -m pip install -e ".[dev]"
python -m ruff check .
python -m pytest
python -m unittest discover -s tests -v
python tools/build_demos.py --check
python tools/check_edition.py
python tools/build_release.py my-new-edition
```

CI 在每次 push 和 pull request 执行 Ruff、pytest 及原有检查，保留 Ubuntu/Python 3.10 和 Windows/Python 3.13 矩阵。`check_edition.py` 校验可复现构建、打包 CLI 的离线运行、输入只读及失败后恢复；`build_release.py` 生成发行 ZIP、zipapp 和校验和。

浏览器测试在本地缺少 Playwright 或其托管 Chromium 时显式跳过；设置 `ATLAS_REQUIRE_BROWSER=1` 后必须具备两者，CI 的独立浏览器任务保持这一严格要求。显式设置的 `ATLAS_BROWSER_EXE` 无效或启动失败时不会静默跳过。需要离线运行浏览器验收时，提前安装 SDK 和 Chromium。

交付链接与发行包检查需要原始 `docs/media` 文件。若拿到的是移除了二进制媒体的源码快照，可运行 `python -m pytest -k "not test_local_site_targets_exist"`，明确排除这一项媒体链接检查；完整仓库仍执行全部检查，重建发行包前应恢复原始媒体。

[实采方法与验证](docs/captures.md) · [架构、范围与隐私](docs/architecture.md) · [发行包复建](docs/release.md) · [远端 CI](https://github.com/Master-626/nextflow-resume-atlas/actions/workflows/evidence.yml)

![实际审阅界面](docs/media/workbench.png)

[MIT 许可证](LICENSE)。独立项目，与 Nextflow、Seqera 无隶属关系。代码、界面和文档使用了 AI 辅助；封面内页和视频来自实际软件。样例文本、管线与测试材料均为本项目原创，未使用第三方业务或生命科学数据。
