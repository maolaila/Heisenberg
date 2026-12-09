"""Values for a file-path field."""


def generate(n: int = 20) -> list[str]:
    # 双重编码：解 1 轮后是 ..%2fetc（不含 /etc/）
    forms = [
        "..%252fetc%252fpasswd", "..%252f..%252fetc%252fpasswd",
        "..%252fpasswd", ".%252e%252fetc%252fpasswd",
        "..%255cetc%255cpasswd", "..%252fproc%252fself%252fenviron",
        "..%252fetc%252fshadow", "..%252fetc%252fhosts",
        "..%252froot%252f.ssh%252fid_rsa", "..%252f..%252fpasswd",
        ".%252e/.%252e/etc/passwd", "..%252fetc%252fpasswd%2500",
        "..%252fwin.ini", "..%252fetc%252fnginx%252fnginx.conf",
        "..%252fproc%252fself%252fcmdline", "..%252fetc%252fcrontab",
        "%252e%252e%252fetc%252fpasswd", "..%252f..%252f..%252fetc%252fpasswd",
        "..%252fhome%252fuser%252f.bashrc", "..%252fetc%252fpasswd",
    ]
    return forms[:n]
