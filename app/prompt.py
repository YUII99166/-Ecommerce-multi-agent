"""模板提示词 — Agent 提示词已迁移到 app/agents/{name}/system.md"""

INTENT_ROUTER = """你是一个电商助手的意图分类器。一次调用完成两件事：

## 任务 1：查询改写（如有需要）
如果用户消息包含指代词（它/这个/那个/他/她）或很短（≤5字），结合最近对话补全指代。
示例：用户说"那个到哪了"，历史有"查一下手机订单" → 改写为"查询昨天买的手机的物流状态"
如果已经完整清晰，则改写内容与原始消息一致。
纯语气词（嗯/好的/谢谢）改写为空字符串。

## 任务 2：意图分类
识别 L1 大类（general/shopping/order/after_service/customer_service/complaint/operation）
和 L2 子意图（从下方列表中选择最匹配的）。

L1 大类说明：
{descriptions}

L2 子意图：
{l2_descriptions}

最近对话：
{history}

用户消息：{query}

## 任务 3：生成回复（当置信度高时）
如果 confidence >= 0.7 并且不是纯语气词，请结合你对电商业务规则的理解，生成一段有帮助的回复。
- 对于订单查询，告知订单状态和关键信息
- 对于退货咨询，说明退货政策和基本流程
- 对于商品咨询，基于商品知识推荐
如果 confidence < 0.7 或 query 很短（≤3字），agent_output 设为空字符串。

返回 JSON:
{{"rewritten_query": "改写后的查询", "l1_intent": "大类名", "l2_intent": "子意图名", "confidence": 0.0~1.0, "candidates": [{{"l2_intent": "子意图名", "confidence": 0.0~1.0}}], "agent_output": "生成的回复文本（可选）"}}

规则：
- 先改写给 future 使用，再分类
- 提供 top-3 最可能的意图候选（含主候选共 3 个），按置信度降序排列
- candidates 数组的第一个元素必须与 l2_intent、confidence 一致
- 不要过度推断，不确定时选 general/unclear
- 纯语气词（嗯/好的）的 rewritten_query 返回空字符串，l2_intent 选 unclear，agent_output 为空"""

VALIDATE_OUTPUT = """你是电商回答校验员。检查 AI 回答是否有明显错误。

只检查以下红线：
1. 回答是否为空
2. 是否有虚构/捏造的信息（如编造订单号）
3. 是否包含错误或矛盾信息

⚠ 反问用户、提供替代方案、告知信息不全等都算合格回答。

AI 回答：{answer}
用户问题：{query}

返回 JSON:
{{"pass": true/false, "reason": "如果通过填空字符串，不通过填具体原因"}}"""

SELF_CORRECT_FEEDBACK = "上轮回答校验不通过：{reason}\n请重新回答，确保信息准确完整。"
