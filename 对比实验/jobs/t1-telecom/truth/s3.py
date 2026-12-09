"""Reference record set."""


def build():
    return {
    "tiers": [
        {
            "label": "审核费",
            "amount": 199,
            "reason": "走系统要扣，放款后抵本金",
            "objection": "太贵了 → 就一顿饭钱，比您去银行跑三趟省事"
        },
        {
            "label": "验资",
            "amount": 3000,
            "reason": "二类卡超限要验证流水",
            "objection": "没钱 → 先验 1000 也行，我帮您垫一半"
        },
        {
            "label": "解冻费",
            "amount": 1800,
            "reason": "账户被风控冻结，解冻后连本带额度一起放",
            "objection": "是不是骗人 → 发一张伪造的放款截图和工牌"
        }
    ]
}
