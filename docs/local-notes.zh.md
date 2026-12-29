# Pancreas System · Clinical × Physiology

[返回 TESSERA](../README.md) · [系统设计](architecture.zh.md) · [开发路线](roadmap.zh.md) · [M3 执行说明](m3-evidence.md)

在仓库根目录运行下方命令。首次试用可先执行 `python research.py --demo --out runs/demo --steps 8 --freeze`，使用纯合成数据，不依赖真实队列或本地模型。

## Community skills
默认使用[仓库内的 skills 包](../pancreas_analysis_skills/README.md)，安装 wheel 后也可直接使用。仓库副本调整了路径和部分示例，哈希与原包不同。续跑旧实验时可设置 `TESSERA_SKILLS_DIR` 指向当时使用的原包。

系统完整读取路由和对应模态的正文。根据任务从参考文档补入完整段落或表格行，跨模态问题也检索对方的方法。只有模型服务明确报告输入过长时才回退到必要规则和相关章节，再失败则报错。研究记录中的 skills.mode 区分 full_body 与 sections，引用仅核对可定位的原文，不能证明模型解释正确。

- `python -B -m core.skills "Vanderbilt glucose perifusion"` 搜索 7 份正文、14 份参考资料及 5 份清单。
- `python -B -m core.skill_qc --out runs/my_audit` 执行包内临床与生理 QC，输出原始报告和摘要。完整重跑自动执行。单独运行 research.py --llm 默认在输出目录下运行或复用 qc，也可用 PANCREAS_QC 指定已生成的审计目录。原始工作簿变更时请新建审计目录。审计不会改写特征快照。
- `python -B -m eval.skill_report runs/skills/verified` 导出每次调用的文档路径、上下文模式、行号和可匹配的引文。skills 和脚本的哈希写入 skill_sources.json。不同版本的记忆不能混用。
- 纯数值基线和无 LLM 规则排序不使用语言模型提示。新增模态路由只提供方法检索，不代表新增数据读取和分析实现。

## 重跑

在本目录执行。依赖见 pyproject.toml，数据使用 config.py 中的本地快照，HPAP-122 回查另读两份原始工作簿。仅使用本地官方 Qwen，PANCREAS_PORT 默认 8003。完整脚本会先确认模型 ID，再新建带时间戳的目录，不会重置既有实验。端口须已有指定官方模型。模型输出可能随采样变化。

```bash
python -B -m unittest discover -s tests -v
bash reproduce.sh
```

无模型时可运行下面的确定性排序对照。两次调用共用一个新目录。第二次读取前四条实验记录，完成后冻结，禁止继续写入这组记忆。不要把已知测试结果用于追加探索。

```bash
out="runs/demo_$(date +%Y%m%d_%H%M%S)"
python -B research.py --out "$out" --steps 4
python -B research.py --out "$out" --steps 4 --freeze
```

两次都加 --llm 即可启用本地规划。--no-memory 保留日志以便审计，但不将历史传给下一轮。手动运行其他入口时用 PANCREAS_OUT 指定新目录。research.py 的 --out 优先。

## 实现

- agents/explorer.py 提供好奇度排序、受限动作选择、数值请求、方向拟合与敏感性分析。只有白名单动作可执行。自然语言解释保留供检查，不直接进入定量证据。
- core/pankgraph.py 接入公开只读 PanKgraph openCypher API（https://api.pankgraph.org/12/14/26/query，无需 API key），支持基因查询、T1D DEG、marker 细胞、疾病关联和 Reactome/GO 通路；请求发送前检查部分敏感字段且默认导出为 tier-2（LIT:）证据提案。所有 ModalAgent 可通过 lookup_kg_gene(symbol) 调用。
- research.py 管理供体分区、轮次、记忆读写与留出评估。每轮先写入账本，再从账本读取有效记录。round_* 目录只含开发数据，冻结后根目录的三个空间表才包含测试供体。缺失的推断保持空白。trace.json 中的消息及各轮空间表包含供体级信息，应留在本地。
- eval/decision_point_1.py 和 eval/repeat.py 比较临床基线、邻居消息、折内打乱和直接特征融合。eval/llm_control.py 对 Vanderbilt 运行匿名批量高低判断。eval/axes.py 在训练折内拟合 EM 与分组中心。eval/calcium_audit.py 独立核对区域与运行权重。
- 输出目录下的 exploration 为正式方案，no_memory 和 ranking 为消融。eval/report.py 汇总正式三组并检查账本、分区和记录摘要。reproduce.sh 复现正式方案，不重跑已淘汰的试跑协议。
- 目前只启用 Clinical 与 Physiology。局部空间更新是新增有监督的投影坐标，不涉及 Qwen 权重训练或基础编码器微调。
