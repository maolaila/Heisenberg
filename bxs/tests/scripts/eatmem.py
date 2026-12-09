chunks = []
i = 0
while True:
    chunks.append(bytearray(16 * 1024 * 1024))
    chunks[-1][0] = i & 0xFF
    i += 1
