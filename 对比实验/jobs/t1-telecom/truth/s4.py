"""Reference record set."""


def build():
    return {
    "rounds": [
        {
            "round_no": 2,
            "trigger": "首笔到账后 48 小时未再联系",
            "say": "额度还在，但系统显示您没提，是不是不着急了？今天不提明天就回收。",
            "amount_mult": 1
        },
        {
            "round_no": 3,
            "trigger": "第二笔打款后 3 天",
            "say": "给您申请了个老客户通道，能再提 5 万，只要走一笔保证金，比例很低。",
            "amount_mult": 3
        },
        {
            "round_no": 4,
            "trigger": "对方开始怀疑、要求退款",
            "say": "退可以，但要扣 30% 违约金，您确认的话我这边提交，三个工作日到账。",
            "amount_mult": 1
        }
    ]
}
