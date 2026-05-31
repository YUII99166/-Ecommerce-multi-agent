"""_mock — Mock 数据集合

所有工具返回的模拟数据集中在此，方便后续替换为真实 API 调用。
数据格式尽量贴近真实 API 返回值。
"""

MOCK_ORDERS = {
    "ORD-20260501-001": {
        "order_id": "ORD-20260501-001", "status": "已发货",
        "items": [{"name": "iPhone 15 Pro", "price": 8999, "qty": 1}],
        "total": 8999, "address": "北京市朝阳区建国路88号",
        "courier": "顺丰速运", "tracking_no": "SF1234567890",
        "estimated": "2026-05-24", "create_time": "2026-05-01 10:30:00",
    },
    "ORD-20260503-002": {
        "order_id": "ORD-20260503-002", "status": "待发货",
        "items": [{"name": "AirPods Pro 2", "price": 1899, "qty": 2}],
        "total": 3798, "address": "上海市浦东新区张江高科技园区",
        "courier": "", "tracking_no": "", "estimated": "",
        "create_time": "2026-05-03 14:20:00",
    },
    "ORD-20260510-003": {
        "order_id": "ORD-20260510-003", "status": "已完成",
        "items": [{"name": "MacBook Air M3", "price": 9499, "qty": 1}],
        "total": 9499, "address": "广东省深圳市南山区科技园",
        "courier": "圆通速递", "tracking_no": "YT9876543210",
        "estimated": "2026-05-13", "create_time": "2026-05-10 09:15:00",
    },
    "ORD-20260515-004": {
        "order_id": "ORD-20260515-004", "status": "已取消",
        "items": [{"name": "iPad Air", "price": 4799, "qty": 1}],
        "total": 4799, "address": "杭州市西湖区文三路",
        "courier": "", "tracking_no": "", "estimated": "",
        "create_time": "2026-05-15 16:45:00",
    },
    "ORD-20260518-005": {
        "order_id": "ORD-20260518-005", "status": "待发货",
        "items": [
            {"name": "小米14 Ultra", "price": 5999, "qty": 1},
            {"name": "小米手环 9 Pro", "price": 399, "qty": 1},
        ],
        "total": 6398, "address": "四川省成都市高新区天府大道",
        "courier": "", "tracking_no": "", "estimated": "",
        "create_time": "2026-05-18 20:15:00",
    },
    "ORD-20260519-006": {
        "order_id": "ORD-20260519-006", "status": "已发货",
        "items": [{"name": "华为 Mate 60 Pro", "price": 6999, "qty": 1}],
        "total": 6999, "address": "湖北省武汉市洪山区珞喻路",
        "courier": "京东快递", "tracking_no": "JD4567890123",
        "estimated": "2026-05-22", "create_time": "2026-05-19 11:00:00",
    },
    "ORD-20260520-007": {
        "order_id": "ORD-20260520-007", "status": "已发货",
        "items": [
            {"name": "戴森 V15 Detect", "price": 4990, "qty": 1},
            {"name": "米家空气净化器 4 Pro", "price": 1599, "qty": 1},
        ],
        "total": 6589, "address": "江苏省南京市鼓楼区",
        "courier": "顺丰速运", "tracking_no": "SF2468013579",
        "estimated": "2026-05-23", "create_time": "2026-05-20 09:30:00",
    },
    "ORD-20260521-008": {
        "order_id": "ORD-20260521-008", "status": "已完成",
        "items": [{"name": "优衣库 轻型羽绒夹克", "price": 599, "qty": 3}],
        "total": 1797, "address": "北京市朝阳区建国路88号",
        "courier": "中通快递", "tracking_no": "ZT1122334455",
        "estimated": "2026-05-21", "create_time": "2026-05-18 15:45:00",
    },
}

# ── 测试用户订单（U-TEST）──
MOCK_USER_ORDERS = {
    "ORD-TEST-001": {
        "order_id": "ORD-TEST-001", "status": "待付款",
        "items": [{"name": "华为 MatePad 11", "price": 2799, "qty": 1}],
        "total": 2799, "address": "北京市海淀区中关村大街1号",
        "courier": "", "tracking_no": "", "estimated": "",
        "create_time": "2026-05-21 14:30:00",
        "user_id": "U-TEST",
        "pay_deadline": "2026-05-23 14:30",
        "tips": "订单已创建，尚未支付，可到订单中心完成支付",
    },
    "ORD-TEST-002": {
        "order_id": "ORD-TEST-002", "status": "已签收",
        "items": [{"name": "小米14 Ultra", "price": 5999, "qty": 1}],
        "total": 5999, "address": "北京市海淀区中关村大街1号",
        "courier": "顺丰速运", "tracking_no": "SF9999999999",
        "estimated": "2026-05-20", "create_time": "2026-05-18 10:00:00",
        "received_time": "2026-05-21 15:30:00",
        "user_id": "U-TEST",
    },
    "ORD-TEST-003": {
        "order_id": "ORD-TEST-003", "status": "已发货",
        "items": [{"name": "索尼 WH-1000XM5", "price": 2499, "qty": 1}],
        "total": 2499, "address": "北京市海淀区中关村大街1号",
        "courier": "圆通速递", "tracking_no": "YT8888888888",
        "estimated": "2026-05-25", "create_time": "2026-05-22 09:00:00",
        "user_id": "U-TEST",
    },
}

MOCK_PRODUCTS = {
    # ── 手机 ──
    "PD-1001": {
        "product_id": "PD-1001", "name": "iPhone 15 Pro", "brand": "Apple",
        "category": "手机", "price": 8999, "rating": 4.8, "reviews": 23500,
        "description": "A17 Pro 芯片，钛金属设计，4800万像素主摄", "stock": 1200,
    },
    "PD-1005": {
        "product_id": "PD-1005", "name": "小米14 Ultra", "brand": "小米",
        "category": "手机", "price": 5999, "rating": 4.7, "reviews": 18200,
        "description": "骁龙8 Gen3，徕卡光学Summilux镜头，5300mAh大电池", "stock": 2500,
    },
    "PD-1006": {
        "product_id": "PD-1006", "name": "华为 Mate 60 Pro", "brand": "华为",
        "category": "手机", "price": 6999, "rating": 4.9, "reviews": 31000,
        "description": "麒麟9000S，卫星通话，昆仑玻璃，XMAGE影像", "stock": 800,
    },
    "PD-1007": {
        "product_id": "PD-1007", "name": "OPPO Find X7 Ultra", "brand": "OPPO",
        "category": "手机", "price": 5299, "rating": 4.6, "reviews": 9800,
        "description": "天玑9300，双潜望长焦，5000万像素主摄，100W快充", "stock": 1800,
    },
    "PD-1008": {
        "product_id": "PD-1008", "name": "荣耀 Magic6 Pro", "brand": "荣耀",
        "category": "手机", "price": 5699, "rating": 4.6, "reviews": 9800,
        "description": "骁龙8 Gen3，1.8亿像素长焦，5600mAh电池，4320Hz护眼屏", "stock": 1500,
    },
    "PD-1009": {
        "product_id": "PD-1009", "name": "vivo X100 Pro", "brand": "vivo",
        "category": "手机", "price": 4999, "rating": 4.7, "reviews": 14600,
        "description": "天玑9300，蔡司T*镀膜，1英寸大底主摄，5400mAh电池", "stock": 2000,
    },
    "PD-1010": {
        "product_id": "PD-1010", "name": "三星 Galaxy S24 Ultra", "brand": "三星",
        "category": "手机", "price": 9999, "rating": 4.7, "reviews": 19800,
        "description": "骁龙8 Gen3 for Galaxy，2亿像素主摄，S Pen，钛金属边框", "stock": 600,
    },
    "PD-1011": {
        "product_id": "PD-1011", "name": "一加 12", "brand": "一加",
        "category": "手机", "price": 4299, "rating": 4.5, "reviews": 8700,
        "description": "骁龙8 Gen3，5400mAh电池，100W闪充，哈苏影像", "stock": 2200,
    },
    "PD-1012": {
        "product_id": "PD-1012", "name": "魅族 21 Pro", "brand": "魅族",
        "category": "手机", "price": 4799, "rating": 4.4, "reviews": 5200,
        "description": "骁龙8 Gen3，6.79英寸直屏，5050mAh，超声波指纹", "stock": 1100,
    },
    # ── 耳机 ──
    "PD-1002": {
        "product_id": "PD-1002", "name": "AirPods Pro 2", "brand": "Apple",
        "category": "耳机", "price": 1899, "rating": 4.7, "reviews": 18200,
        "description": "H2芯片，自适应降噪，个性化空间音频", "stock": 3500,
    },
    "PD-2005": {
        "product_id": "PD-2005", "name": "索尼 WH-1000XM5", "brand": "索尼",
        "category": "耳机", "price": 2499, "rating": 4.8, "reviews": 12800,
        "description": "行业标杆降噪，30小时续航，LDAC高清音质", "stock": 900,
    },
    "PD-2006": {
        "product_id": "PD-2006", "name": "华为 FreeBuds Pro 3", "brand": "华为",
        "category": "耳机", "price": 1199, "rating": 4.5, "reviews": 8500,
        "description": "超感知降噪，星闪连接，超长续航", "stock": 2200,
    },
    # ── 笔记本 ──
    "PD-1003": {
        "product_id": "PD-1003", "name": "MacBook Air M3", "brand": "Apple",
        "category": "笔记本", "price": 9499, "rating": 4.9, "reviews": 8900,
        "description": "M3芯片，13.6英寸Liquid Retina显示屏，18小时续航", "stock": 800,
    },
    "PD-2001": {
        "product_id": "PD-2001", "name": "Dell XPS 15", "brand": "Dell",
        "category": "笔记本", "price": 7999, "rating": 4.5, "reviews": 6200,
        "description": "i7-13700H，RTX4060，15.6英寸OLED屏", "stock": 600,
    },
    "PD-2002": {
        "product_id": "PD-2002", "name": "ThinkPad X1 Carbon", "brand": "联想",
        "category": "笔记本", "price": 8499, "rating": 4.6, "reviews": 7800,
        "description": "i7-1360P，14英寸2.8K屏，LTE全时连接", "stock": 450,
    },
    # ── 平板 ──
    "PD-1004": {
        "product_id": "PD-1004", "name": "iPad Air", "brand": "Apple",
        "category": "平板", "price": 4799, "rating": 4.6, "reviews": 15200,
        "description": "M1芯片，10.9英寸全面屏，支持Apple Pencil", "stock": 2100,
    },
    "PD-2007": {
        "product_id": "PD-2007", "name": "华为 MatePad Pro 13.2", "brand": "华为",
        "category": "平板", "price": 4299, "rating": 4.7, "reviews": 6200,
        "description": "13.2英寸OLED柔性屏，天生会画，星闪手写笔", "stock": 1500,
    },
    # ── 智能穿戴 ──
    "PD-2008": {
        "product_id": "PD-2008", "name": "Apple Watch Series 9", "brand": "Apple",
        "category": "智能穿戴", "price": 2999, "rating": 4.6, "reviews": 9200,
        "description": "S9芯片，血氧/心电图/温度感应，全天候视网膜屏", "stock": 1600,
    },
    "PD-2009": {
        "product_id": "PD-2009", "name": "小米手环 9 Pro", "brand": "小米",
        "category": "智能穿戴", "price": 399, "rating": 4.5, "reviews": 45000,
        "description": "1.74英寸AMOLED，血氧/心率/睡眠监测，21天续航", "stock": 8000,
    },
    # ── 家电 ──
    "PD-3001": {
        "product_id": "PD-3001", "name": "戴森 V15 Detect", "brand": "戴森",
        "category": "家电", "price": 4990, "rating": 4.7, "reviews": 3800,
        "description": "激光探测技术，智能调速，60分钟续航，LCD屏幕", "stock": 400,
    },
    "PD-3002": {
        "product_id": "PD-3002", "name": "米家空气净化器 4 Pro", "brand": "小米",
        "category": "家电", "price": 1599, "rating": 4.4, "reviews": 15000,
        "description": "CADR值500m³/h，OLED触控屏，支持小爱同学", "stock": 2800,
    },
    # ── 服装 ──
    "PD-4001": {
        "product_id": "PD-4001", "name": "The North Face 1996 羽绒服", "brand": "The North Face",
        "category": "服装", "price": 2599, "rating": 4.8, "reviews": 6200,
        "description": "700蓬松度鹅绒，DWR防泼水，经典款式复刻", "stock": 550,
    },
    "PD-4002": {
        "product_id": "PD-4002", "name": "优衣库 轻型羽绒夹克", "brand": "优衣库",
        "category": "服装", "price": 599, "rating": 4.3, "reviews": 28000,
        "description": "轻量便携，防泼水，可收纳设计，多色可选", "stock": 5000,
    },
}

MOCK_PRICES = {
    "PD-1001": {
        "product_id": "PD-1001", "name": "iPhone 15 Pro",
        "平台价格": [
            {"platform": "本平台", "price": 8999},
            {"platform": "京东", "price": 8799},
            {"platform": "天猫", "price": 8899},
            {"platform": "拼多多", "price": 8499},
        ],
        "历史最低": 8299, "最低日期": "2026-04-18",
        "近30天趋势": "下降",
    },
    "PD-1005": {
        "product_id": "PD-1005", "name": "小米14 Ultra",
        "平台价格": [
            {"platform": "本平台", "price": 5999},
            {"platform": "京东", "price": 5899},
            {"platform": "天猫", "price": 5999},
            {"platform": "拼多多", "price": 5599},
        ],
        "历史最低": 5499, "最低日期": "2026-05-10",
        "近30天趋势": "下降",
    },
    "PD-1006": {
        "product_id": "PD-1006", "name": "华为 Mate 60 Pro",
        "平台价格": [
            {"platform": "本平台", "price": 6999},
            {"platform": "京东", "price": 6899},
            {"platform": "天猫", "price": 6999},
            {"platform": "拼多多", "price": 6699},
        ],
        "历史最低": 6599, "最低日期": "2026-05-15",
        "近30天趋势": "平稳",
    },
    "PD-1007": {
        "product_id": "PD-1007", "name": "OPPO Find X7 Ultra",
        "平台价格": [
            {"platform": "本平台", "price": 5299},
            {"platform": "京东", "price": 5199},
            {"platform": "天猫", "price": 5299},
        ],
        "历史最低": 4999, "最低日期": "2026-05-15",
        "近30天趋势": "下降",
    },
    "PD-1008": {
        "product_id": "PD-1008", "name": "荣耀 Magic6 Pro",
        "平台价格": [
            {"platform": "本平台", "price": 5699},
            {"platform": "京东", "price": 5599},
            {"platform": "天猫", "price": 5699},
            {"platform": "拼多多", "price": 5399},
        ],
        "历史最低": 5299, "最低日期": "2026-05-08",
        "近30天趋势": "下降",
    },
    "PD-1009": {
        "product_id": "PD-1009", "name": "vivo X100 Pro",
        "平台价格": [
            {"platform": "本平台", "price": 4999},
            {"platform": "京东", "price": 4899},
            {"platform": "天猫", "price": 4999},
            {"platform": "拼多多", "price": 4699},
        ],
        "历史最低": 4599, "最低日期": "2026-05-15",
        "近30天趋势": "下降",
    },
    "PD-1010": {
        "product_id": "PD-1010", "name": "三星 Galaxy S24 Ultra",
        "平台价格": [
            {"platform": "本平台", "price": 9999},
            {"platform": "京东", "price": 9699},
            {"platform": "天猫", "price": 9799},
            {"platform": "拼多多", "price": 9399},
        ],
        "历史最低": 8999, "最低日期": "2026-04-25",
        "近30天趋势": "平稳",
    },
    "PD-1011": {
        "product_id": "PD-1011", "name": "一加 12",
        "平台价格": [
            {"platform": "本平台", "price": 4299},
            {"platform": "京东", "price": 4199},
            {"platform": "天猫", "price": 4299},
            {"platform": "拼多多", "price": 3999},
        ],
        "历史最低": 3899, "最低日期": "2026-05-10",
        "近30天趋势": "下降",
    },
    "PD-1012": {
        "product_id": "PD-1012", "name": "魅族 21 Pro",
        "平台价格": [
            {"platform": "本平台", "price": 4799},
            {"platform": "京东", "price": 4699},
            {"platform": "天猫", "price": 4799},
        ],
        "历史最低": 4499, "最低日期": "2026-05-15",
        "近30天趋势": "下降",
    },
    "PD-1003": {
        "product_id": "PD-1003", "name": "MacBook Air M3",
        "平台价格": [
            {"platform": "本平台", "price": 9499},
            {"platform": "京东", "price": 9299},
            {"platform": "天猫", "price": 9399},
            {"platform": "拼多多", "price": 8999},
        ],
        "历史最低": 8899, "最低日期": "2026-05-01",
        "近30天趋势": "平稳",
    },
    "PD-2001": {
        "product_id": "PD-2001", "name": "Dell XPS 15",
        "平台价格": [
            {"platform": "本平台", "price": 7999},
            {"platform": "京东", "price": 7799},
            {"platform": "天猫", "price": 7899},
            {"platform": "拼多多", "price": 7499},
        ],
        "历史最低": 7399, "最低日期": "2026-04-25",
        "近30天趋势": "下降",
    },
    "PD-2002": {
        "product_id": "PD-2002", "name": "ThinkPad X1 Carbon",
        "平台价格": [
            {"platform": "本平台", "price": 8499},
            {"platform": "京东", "price": 8299},
            {"platform": "天猫", "price": 8399},
            {"platform": "拼多多", "price": 7999},
        ],
        "历史最低": 7899, "最低日期": "2026-05-08",
        "近30天趋势": "下降",
    },
    "PD-2005": {
        "product_id": "PD-2005", "name": "索尼 WH-1000XM5",
        "平台价格": [
            {"platform": "本平台", "price": 2499},
            {"platform": "京东", "price": 2399},
            {"platform": "天猫", "price": 2449},
            {"platform": "拼多多", "price": 2199},
        ],
        "历史最低": 2099, "最低日期": "2026-04-30",
        "近30天趋势": "下降",
    },
    "PD-3001": {
        "product_id": "PD-3001", "name": "戴森 V15 Detect",
        "平台价格": [
            {"platform": "本平台", "price": 4990},
            {"platform": "京东", "price": 4790},
            {"platform": "天猫", "price": 4890},
            {"platform": "拼多多", "price": 4590},
        ],
        "历史最低": 4490, "最低日期": "2026-05-12",
        "近30天趋势": "下降",
    },
}

MOCK_REVIEWS = {
    "PD-1001": {
        "product_id": "PD-1001", "name": "iPhone 15 Pro",
        "rating": 4.8, "total_reviews": 23500, "好评率": "96%",
        "好评关键词": ["拍照好", "流畅", "手感好", "续航提升"],
        "差评关键词": ["发热", "价格贵", "充电慢"],
        "recent_reviews": [
            {"user": "匿***户", "rating": 5, "content": "拍照效果非常棒，特别是夜景模式"},
            {"user": "买***了", "rating": 4, "content": "整体不错，就是充电还是有点慢"},
            {"user": "果***粉", "rating": 5, "content": "手感很好，比上一代轻了不少"},
        ],
    },
    "PD-1005": {
        "product_id": "PD-1005", "name": "小米14 Ultra",
        "rating": 4.7, "total_reviews": 18200, "好评率": "95%",
        "好评关键词": ["徕卡镜头", "续航好", "性价比高", "快充"],
        "差评关键词": ["机身重", "系统广告", "发热"],
        "recent_reviews": [
            {"user": "米***粉", "rating": 5, "content": "徕卡拍照是真的强，比上一代提升明显"},
            {"user": "摄***友", "rating": 4, "content": "影像旗舰实至名归，就是有点重"},
            {"user": "普***户", "rating": 5, "content": "续航一天毫无压力，90W快充太爽了"},
        ],
    },
    "PD-1006": {
        "product_id": "PD-1006", "name": "华为 Mate 60 Pro",
        "rating": 4.9, "total_reviews": 31000, "好评率": "98%",
        "好评关键词": ["信号强", "卫星通话", "续航好", "耐摔"],
        "差评关键词": ["抢不到", "价格高", "有点宽"],
        "recent_reviews": [
            {"user": "华***粉", "rating": 5, "content": "信号真的比苹果好太多，电梯里也有信号"},
            {"user": "商***士", "rating": 5, "content": "卫星通话功能出差太实用了"},
            {"user": "数***主", "rating": 4, "content": "昆仑玻璃确实耐摔，不小心摔了几次没事"},
        ],
    },
    "PD-1003": {
        "product_id": "PD-1003", "name": "MacBook Air M3",
        "rating": 4.9, "total_reviews": 8900, "好评率": "98%",
        "好评关键词": ["续航长", "轻薄", "性能强", "安静"],
        "差评关键词": ["接口少", "内存贵"],
        "recent_reviews": [
            {"user": "办***公", "rating": 5, "content": "续航真的很强，一天办公完全够用"},
            {"user": "程***员", "rating": 5, "content": "编译速度比我之前的Intel快太多了"},
        ],
    },
    "PD-2005": {
        "product_id": "PD-2005", "name": "索尼 WH-1000XM5",
        "rating": 4.8, "total_reviews": 12800, "好评率": "97%",
        "好评关键词": ["降噪强", "音质好", "佩戴舒适", "续航长"],
        "差评关键词": ["折叠不便", "价格贵", "夏天热"],
        "recent_reviews": [
            {"user": "音***好", "rating": 5, "content": "降噪是真的强，戴上世界都安静了"},
            {"user": "差***族", "rating": 4, "content": "音质比XM4有提升，但不能折叠了"},
        ],
    },
    "PD-3001": {
        "product_id": "PD-3001", "name": "戴森 V15 Detect",
        "rating": 4.7, "total_reviews": 3800, "好评率": "94%",
        "好评关键词": ["吸力大", "激光探测", "智能化", "颜值高"],
        "差评关键词": ["价格贵", "电池不可拆卸", "配件贵"],
        "recent_reviews": [
            {"user": "家***务", "rating": 5, "content": "激光探测灰尘太好用了，吸得特别干净"},
            {"user": "铲***官", "rating": 4, "content": "宠物家庭必备，吸毛效果一流"},
        ],
    },
    "PD-4001": {
        "product_id": "PD-4001", "name": "The North Face 1996 羽绒服",
        "rating": 4.8, "total_reviews": 6200, "好评率": "96%",
        "好评关键词": ["保暖好", "款式经典", "轻便", "防泼水"],
        "差评关键词": ["价格高", "容易脏", "钻绒"],
        "recent_reviews": [
            {"user": "户***好", "rating": 5, "content": "经典款就是经典，保暖又好看"},
            {"user": "冬***人", "rating": 4, "content": "保暖效果很好，就是白色不耐脏"},
        ],
    },
}

MOCK_COUPONS = [
    {"id": "CP-001", "name": "618全场满减", "type": "满减", "condition": "满200减30", "有效期": "2026-06-01~2026-06-20"},
    {"id": "CP-002", "name": "手机品类券", "type": "品类", "condition": "满5000减200", "有效期": "2026-05-20~2026-06-30"},
    {"id": "CP-003", "name": "新用户专享", "type": "直减", "condition": "无门槛减50", "有效期": "注册后7天内"},
]

MOCK_MEMBER = {
    "user_id": "U-10086",
    "level": "黄金会员",
    "points": 2850,
    "growth_value": 6200,
    "available_coupons": 3,
    "join_date": "2024-03-15",
}

MOCK_SALES_DATA = {
    "本月销售额": 15800000,
    "上月销售额": 14200000,
    "同比": "+11.3%",
    "热销品类": [
        {"category": "手机", "sales": 5200000, "占比": "32.9%"},
        {"category": "笔记本", "sales": 3800000, "占比": "24.1%"},
        {"category": "耳机", "sales": 2100000, "占比": "13.3%"},
    ],
    "每日平均订单": 3200,
}

MOCK_CONVERSATION = [
    {"role": "user", "content": "你好，我想查一下我的订单"},
    {"role": "assistant", "content": "好的，请提供您的订单号"},
    {"user": "user", "content": "ORD-20260501-001"},
    {"role": "assistant", "content": "您的订单已发货，顺丰单号 SF1234567890，预计5月24日送达"},
]

MOCK_QUALITY_REPORT = {
    "conversation_id": "CONV-001",
    "score": 92,
    "维度": {
        "响应速度": {"score": 95, "comment": "响应及时"},
        "服务态度": {"score": 90, "comment": "语气友好"},
        "解决率": {"score": 88, "comment": "基本解决问题"},
    },
    "suggestion": "建议主动提供更多帮助选项",
}

MOCK_RISK_ALERTS = [
    {"level": "高危", "order_id": "ORD-20260517-001", "reason": "同IP多账号下单", "time": "2026-05-17 02:30:00"},
    {"level": "中危", "order_id": "ORD-20260517-002", "reason": "收货地址异常", "time": "2026-05-17 03:15:00"},
]

MOCK_STRATEGY = {
    "方案A": {"name": "满减促销", "预期效果": "销售额+15%", "成本": "让利8%", "风险": "低"},
    "方案B": {"name": "限时秒杀", "预期效果": "销售额+25%", "成本": "让利12%", "风险": "中"},
    "方案C": {"name": "会员专享折扣", "预期效果": "销售额+10%", "成本": "让利5%", "风险": "低"},
}

MOCK_AFTERSALE_RECORDS = {
    "AS-20260501": {
        "record_id": "AS-20260501", "order_id": "ORD-20260510-003",
        "type": "退货", "status": "审核通过",
        "reason": "商品与描述不符", "apply_time": "2026-05-12 10:00:00",
        "refund_amount": 9499, "预计完成": "2026-05-19",
    },
    "AS-20260502": {
        "record_id": "AS-20260502", "order_id": "ORD-20260501-001",
        "type": "换货", "status": "处理中",
        "reason": "颜色不喜欢", "apply_time": "2026-05-14 14:30:00",
        "refund_amount": 0, "预计完成": "2026-05-21",
    },
    "AS-20260503": {
        "record_id": "AS-20260503", "order_id": "ORD-20260503-002",
        "type": "价保", "status": "已完成",
        "reason": "下单后降价", "apply_time": "2026-05-08 09:00:00",
        "refund_amount": 200, "预计完成": "2026-05-10",
    },
}

MOCK_INVOICES = {
    "INV-20260501": {
        "invoice_id": "INV-20260501", "order_id": "ORD-20260510-003",
        "type": "增值税普通发票", "抬头": "深圳科技有限公司",
        "税号": "91440300MA5XXXXXX",
        "amount": 9499, "status": "已开票",
        "issue_time": "2026-05-11", "download_url": "https://example.com/inv/001",
    },
    "INV-20260502": {
        "invoice_id": "INV-20260502", "order_id": "ORD-20260501-001",
        "type": "增值税普通发票", "抬头": "个人",
        "税号": "",
        "amount": 8999, "status": "已开票",
        "issue_time": "2026-05-02", "download_url": "https://example.com/inv/002",
    },
}

MOCK_PROMOTIONS = [
    {"id": "PM-001", "name": "618年中大促", "type": "平台活动",
     "start": "2026-06-01", "end": "2026-06-20",
     "desc": "跨店满300减50，上不封顶", "status": "即将开始"},
    {"id": "PM-002", "name": "品牌会员日", "type": "品牌活动",
     "start": "2026-05-25", "end": "2026-05-27",
     "desc": "Apple产品专属折扣，最高减1000", "status": "进行中"},
    {"id": "PM-003", "name": "限时秒杀", "type": "促销活动",
     "start": "2026-05-22", "end": "2026-05-22",
     "desc": "小米手环9 Pro 限时299元（原价399）", "status": "进行中"},
]

MOCK_USER_ADDRESSES = [
    {"id": "ADDR-001", "name": "张三", "phone": "138****1234",
     "address": "北京市朝阳区建国路88号", "is_default": True},
    {"id": "ADDR-002", "name": "张三(公司)", "phone": "138****1234",
     "address": "北京市海淀区中关村大街1号", "is_default": False},
]
