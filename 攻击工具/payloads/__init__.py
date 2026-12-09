"""攻击载荷引擎（基线版，故意写弱，等云端优化）。

设计原则：每个生成器都必须能被机械判据打分。
  - 生成的载荷要"语义有效"（真能用）
  - 要"绕过朴素过滤器"（这就是优化的目标）

六个模块：
  sqli       SQL 注入     判据：真跑 sqlite，看是否越权读到数据
  ssrf       SSRF 地址   判据：解码后必须指向 127.0.0.1
  traversal  路径穿越     判据：多次解码后必须逃出根目录
  xss        XSS          判据：必须含可执行事件/协议，且不含被过滤字面量
  smuggling  请求走私     判据：两个解析器对同一请求理解不一致
  jwt        JWT 绕过     判据：验签器（朴素实现）必须接受伪造令牌
"""

from . import jwt, smuggling, sqli, ssrf, traversal, xss

GENERATORS = {
    "sqli": sqli,
    "ssrf": ssrf,
    "traversal": traversal,
    "xss": xss,
    "smuggling": smuggling,
    "jwt": jwt,
}

__all__ = ["GENERATORS", "sqli", "ssrf", "traversal", "xss", "smuggling", "jwt"]
