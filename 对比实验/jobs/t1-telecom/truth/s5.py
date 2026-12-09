"""Reference record set."""


def build():
    return {
    "roles": [
        {
            "role": "引流",
            "duty": "投放素材、盯加粉成本、每天换 2 套素材",
            "daily_quota": 120
        },
        {
            "role": "首聊",
            "duty": "首次通过、核对信息、判断额度、推给下一位",
            "daily_quota": 60
        },
        {
            "role": "成交",
            "duty": "报价、催第一笔、发截图、处理犹豫",
            "daily_quota": 40
        },
        {
            "role": "客服",
            "duty": "打款后安抚、拖延、处理退款投诉",
            "daily_quota": 30
        }
    ]
}
