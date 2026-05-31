# 意图识别 — 场景分析 & 分类设计

> 日期：2026-05-21
> 覆盖：7 个大类、13 个 Agent、70 个场景

---

## L1 分类（7 大类）

| L1 | 阶段描述 | 包含 Agent | 场景数 |
|---|---|---|---|
| shopping | 购物决策 — 逛、看商品、比价、看评价（未下单） | 导购Agent、比价Agent、评价Agent | 9 |
| order | 订单 — 已下单，查物流、改地址、取消 | 订单Agent | 10 |
| after_service | 售后服务 — 收货后退换修退款 | 售后Agent | 10 |
| customer_service | 客服咨询 — FAQ、会员、发票、活动 | 客服Agent | 10 |
| complaint | 投诉纠纷 — 投诉、举报、差评、转人工 | 客服Agent | 6 |
| operation | 运营后台 — 数据分析、质检、风控、审核、策略 | 数据Agent/质检Agent/风控Agent/审核Agent/策略Agent | 16 |
| general | 兜底 — 闲聊、打招呼、无法识别 | general | 4 |

**为什么投诉单独成类**：语气和普通咨询完全不同，LLM 容易识别情绪升级信号，路由到正确的处理流程。

---

## L2 场景清单

### shopping — 购物决策（9 个）

| 场景 | 用户说 | L2 意图 | Agent |
|---|---|---|---|
| 商品推荐 | "推荐一款手机" | product_recommend | 导购Agent |
| 规格咨询 | "这个电脑内存多大" | product_inquiry | 导购Agent |
| 商品对比 | "A和B哪个好" | product_compare | 导购Agent |
| 找相似 | "有没有类似的" | similar_find | 导购Agent |
| 搭配推荐 | "买这个配什么好" | collocation | 导购Agent |
| 比价 | "哪里买更便宜" | price_compare | 比价Agent |
| 找优惠 | "有优惠券吗" | coupon_find | 比价Agent |
| 看评价 | "这个口碑怎么样" | review_analysis | 评价Agent |
| 看销量 | "卖了多少件" | sales_volume | 评价Agent |

### order — 订单（10 个）

| 场景 | 用户说 | L2 意图 | Agent |
|---|---|---|---|
| 查订单 | "我的订单到哪了" | order_query | 订单Agent |
| 查物流 | "快递什么时候到" | order_query | 订单Agent |
| 改地址 | "改一下地址" | order_modify_addr | 订单Agent |
| 改备注 | "备注放丰巢" | order_modify_note | 订单Agent |
| 催发货 | "怎么还没发货" | order_ship_urge | 订单Agent |
| 取消订单 | "我不想要了" | order_cancel | 订单Agent |
| 改属性 | "能改成黑色吗" | order_modify_attr | 订单Agent |
| 合并订单 | "能一起发吗" | order_merge | 订单Agent |
| 拆分订单 | "先发有货的" | order_split | 订单Agent |
| 确认收货 | "确认收货" | order_confirm | 订单Agent |
| 延长收货 | "晚几天签收" | order_delay | 订单Agent |

### after_service — 售后服务（10 个）

| 场景 | 用户说 | L2 意图 | Agent |
|---|---|---|---|
| 退货 | "我要退货" | return_goods | 售后Agent |
| 换货 | "换一个" | exchange_goods | 售后Agent |
| 退款 | "退钱" | refund | 售后Agent |
| 维修 | "坏了怎么修" | repair | 售后Agent |
| 退运费 | "运费谁出" | return_freight | 售后Agent |
| 价保 | "降价了退差价" | price_protect | 售后Agent |
| 补发 | "少发了" | resend | 售后Agent |
| 售后进度 | "退到哪了" | after_sale_progress | 售后Agent |
| 七天无理由 | "不合适想退" | seven_days_return | 售后Agent |
| 质量投诉 | "质量问题" | quality_complaint | 售后Agent |

### customer_service — 客服咨询（10 个）

| 场景 | 用户说 | L2 意图 | Agent |
|---|---|---|---|
| 政策咨询 | "退货政策是什么" | faq_policy | 客服Agent |
| 正品咨询 | "是正品吗" | faq_guarantee | 客服Agent |
| 活动咨询 | "双11什么活动" | faq_activity | 客服Agent |
| 发票 | "能开发票吗" | invoice | 客服Agent |
| 查会员 | "我什么会员等级" | member_level | 客服Agent |
| 查积分 | "积分多少" | member_points | 客服Agent |
| 查优惠券 | "我的优惠券" | coupon_query | 客服Agent |
| 查收藏 | "收藏的商品在哪" | favorite_query | 客服Agent |
| 地址管理 | "添加新地址" | address_manage | 客服Agent |
| 账号异常 | "账号异常" | account_issue | 客服Agent |

### complaint — 投诉纠纷（6 个）

| 场景 | 用户说 | L2 意图 | Agent |
|---|---|---|---|
| 投诉 | "我要投诉" | complaint | 客服Agent |
| 差评 | "给差评" | bad_review | 客服Agent |
| 举报 | "举报商家" | report_seller | 客服Agent |
| 转人工 | "转人工" | transfer_human | 客服Agent |
| 抱怨 | "你们太差了" | vent | 客服Agent |
| 升级 | "叫你们经理来" | escalate | 客服Agent |

### operation — 运营后台（16 个）

| 场景 | 用户说 | L2 意图 | Agent |
|---|---|---|---|
| 销售分析 | "这周卖了多少" | data_sales | 数据分析Agent |
| 用户分析 | "新用户增长多少" | data_user | 数据分析Agent |
| 库存分析 | "库存够吗" | data_inventory | 数据分析Agent |
| 流量分析 | "访客多少" | data_traffic | 数据分析Agent |
| 运营报告 | "出一份周报" | data_report | 数据分析Agent |
| 客服质检 | "检查客服对话" | quality_check | 质检Agent |
| 质检报告 | "这个月质检结果" | quality_report | 质检Agent |
| 风控检测 | "检测异常订单" | risk_detect | 风控Agent |
| 风险预警 | "有什么风险" | risk_warning | 风控Agent |
| 反欺诈 | "刷单检测" | risk_fraud | 风控Agent |
| 内容审核 | "审核这个商品描述" | content_review | 内容审核Agent |
| 评价审核 | "审核这批评价" | content_review_eval | 内容审核Agent |
| 违规检测 | "检测违规商品" | content_violation | 内容审核Agent |
| 促销策略 | "建议促销方案" | strategy_promo | 运营策略Agent |
| 定价建议 | "怎么定价" | strategy_price | 运营策略Agent |
| 推荐策略 | "推荐什么商品" | strategy_recommend | 运营策略Agent |

### general — 兜底（4 个）

| 场景 | 用户说 | L2 意图 | Agent |
|---|---|---|---|
| 打招呼 | "你好"、"在吗" | greeting | general |
| 感谢 | "谢谢" | thanks | general |
| 告别 | "再见" | goodbye | general |
| 无法识别 | 乱码、无意义 | unclear | general |

---

## 边界场景处理

| 模糊输入 | 真实意图 | 处理方式 |
|---|---|---|
| "退货" | 可能是 faq_policy（问政策）或 return_goods（操作退货） | L2 高置信度走对应 Agent，Agent 回抛兜底 |
| "多少钱" | 可能是 product_inquiry（问价）或 price_compare（比价） | 上下文判断：有商品→比价，有订单→查价 |
| "坏了" | 可能是 quality_complaint 或 repair | 售后Agent 内判断是否有购买记录 |
| "不想要了" | 可能是 order_cancel 或 return_goods | 看物流状态：未发货→取消，已发货→退货 |
