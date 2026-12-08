# Task 8：Agent 记忆系统与 PowerContext 实现

本次围绕 D4《Agent 开发与记忆系统》和 I7《PowerContext 的设计与实现》展开：D4 把记忆拆成短期记忆与三类长期记忆，并处理多用户隔离和成本；I7 把上下文落到来源、引用、装配、交接和经验审核。

## D4：Agent 开发与记忆系统

Agent 不是一次性问答，而是“推理 → 行动 → 观察”的 ReAct 循环，`max_steps` 用来防止无限转圈。转圈或卡住往往不是模型问题，而是检索结果或工具定义不够好。

![Agent 通过推理、行动、观察循环推进，必要时受最大步数限制](assets/D4-01-react-loop.png)

### 短期记忆与三类长期记忆

短期记忆是当前会话的 `messages`，会话结束就消失；LangGraph 等框架用 Checkpointer 保存。长期记忆分三类：

- 语义记忆：存用户事实和偏好。先从对话提炼事实，再按语义检索；旧的矛盾偏好要随时间降权。
- 情景记忆：存过去的成功案例，检索相似案例后作为 few-shot 放进 Prompt。
- 程序记忆：System Prompt 和行为规则，是三类中唯一可由 Agent 自我修改的。

三种长期记忆都在推理前注入：程序记忆进 System Prompt，语义记忆和情景记忆检索后拼进 `messages`；对话结束后再提炼并保存新记忆。PowerMem 只用 `search`/`add` 两个接入点，不重写 Agent 架构。无记忆版本重启就丢背景，有记忆版本才能继续。

![程序记忆、语义记忆和情景记忆在推理前注入，形成本次请求的上下文](assets/D4-02-memory-architecture.png)

### 多用户隔离与权限

多用户记忆共用存储，视图必须隔离，键是 `user_id → agent_id → run_id`。写入带命名空间，检索时必须在查询构建阶段就按 `user_id` 过滤，不能全库搜完再在应用层丢掉别人的记忆。更新和删除先鉴权再改数据，失败显式返回错误；`current_user_id` 必须来自登录态或 Token，不能相信前端。

### 长期记忆的成本控制

长期记忆有四笔账：存储、写入、检索和上下文 Token。控制顺序是先压缩、再分层、最后硬删：

1. 压缩：存提炼后的事实，不存对话原文；多条碎片可巩固蒸馏成稳定事实；画像字段和长尾事实分开存。
2. 冷热分层：热层放近期高频记忆并保留完整索引；温层降低副本；冷层归档，默认不进入日常检索。
3. 定期清理：先 dry-run，再按“降权 → 归档 → 硬淘汰”分级执行；删除时级联清理向量索引和缓存，并按 `user_id` 隔离执行。

课程给出的 LOCOMO 结果：有选择的记忆加衰减为 78.7%，全量塞入只有 52.9%。说明“记得全”不等于更好，还会拖累检索和成本。

![长期记忆的四笔成本，以及压缩、冷热分层、定期清理三条控本杠杆](assets/D4-04-memory-storage-cost.png)

### 课后行动

已运行课程配套代码，通过结果对比，确实能感觉到有无记忆带来的产品体验上的差别。

## I7：PowerContext 的设计与实现

PowerContext 用 Scope 限定工作范围，用 Source 保存来源，用 Artifact 保存整理后的产物，由 Trigger 根据事件和状态决定处理动作，关系可以记为 `Source → Artifact ← Trigger`。写入路径分两类：已经确认的内容直接写 Memory；原始材料先存 Source，再提取 Memory 或整理 Topic；任务结果作为 Source 生成候选经验，只有审核通过才成为正式 Experience。

### 内容类型与引用

不同内容有不同读取方式：Memory 按查询检索有效条目；Topic Memory 先找主题再读详情；Profile 由装配设置显式选择背景快照；Experience 只召回审核后的当前版本；Handoff、Skill、Prompt 各有自己的入口。`ArtifactRef` 用 `family`、`artifact_id` 和 `revision` 定位修订，`MemoryCitation` 还包含条目 ID 和正文版本。更新会产生新修订；停用后条目退出当前召回，但旧引用仍能读到当时的内容。Lineage 记录生成时实际使用的来源，引用回答“读到了什么”，Lineage 解释“依据什么形成”。

![Scope 下组织 Source、Artifact、版本链和候选，PreparedContext 只服务本次请求](assets/I7-01-domain-model.png)

### PreparedContext 的装配

`PreparedContext` 不是把资料拼成一段字符串。检索先过滤不符合准入条件的候选，再做融合排序和可选重排；`PreparedContextBuilder` 按 `assembly.sections` 选择类型，按 Scope、修订和条目版本去重，在 `max_bytes` 内测量完整输出。正文太长时可以缩短展示内容，但引用保持完整；剩余空间只够极短片段时，装配器会跳过这条，继续尝试后面的条目。渲染器会把历史材料标成不可信内容，结果用 `ready` 或 `empty` 表示，并返回实际 `content_bytes`。装配结果只是本次视图，不会重新存成长期记忆。

### 交接、经验与宿主

交接分临时和持久：`prepare` 生成草稿，`finalize` 校验证据后返回 `PreparedHandoff`，接手者可以直接继续；调用 `commit` 才保存新的 Handoff 修订，并检查准备时的基线是否仍然有效，避免旧交接覆盖后来的进度。接手方通过 Acknowledgement 表达接受、需要澄清或拒绝。

经验也要审核：Work Contract 保存目标和完成条件，Task Outcome 保存实际结果及检查情况；生成出的 Experience 先进入 Candidate，审核针对确定版本，批准后才参与召回。已批准的经验可以继续生成 Skill 候选，但 Skill 还要独立审核，并显式发布或导出给宿主，不会因为引用了经验就自动获得批准。

宿主可以通过 HTTP、Python Client 或 MCP 接入。Scope ID 只负责选择资料范围，访问权限由服务端另行判断；辅助召回失败时可以记录原因并继续原任务，显式保存、审核或提交失败则必须如实返回。存储层可以使用 SQLite、seekDB 或 OceanBase，上层要保持内容版本、引用和有效状态的语义一致。

![宿主通过统一接入层调用 Server/Runtime，底层存储可替换](assets/I7-02-interface-layers.png)

### 接口实验

1. 预算对照：用 `max_bytes` 为 8000 和 512 分别请求 `context/prepare`，比较 `status`、`content_bytes` 和 `content`；预算覆盖正文、引用和格式说明，短记忆在两种预算下可能相同，512 字节连必要结构都放不下时会返回 `empty`。
2. 交接对照：先准备并读取 `PreparedHandoff`，确认没有提交；再调用 `commit_handoff` 保存引用，在新会话中用该 revision 读取，核对目标、已验证进度和待办。
3. 停用对照：停用测试 Memory 后，普通搜索不再返回它，`list_memory_entries(include_inactive: true)` 显示为 `inactive`，但停用前的 citation 仍能读到当时的正文和状态。
4. 矛盾条目：另建 Scope 保存两条不兼容的约束，先列出双方 citation 和分歧，再由人确认采用哪条；不能只按写入时间选较新的记录。

![三种存储后端共享同一检索契约，能力差异通过探测暴露](assets/I7-03-storage-backends.png)

### 课后思考&行动

本节无。
