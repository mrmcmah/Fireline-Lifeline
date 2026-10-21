import os
import re
import site
import sys

site_packages = site.getsitepackages()[0]
targets = ["opentakserver/app.py", "opentakserver/cot_parser/cot_parser.py"]

# Matches:  "amqp://" + app.config.get("OTS_RABBITMQ_SERVER_ADDRESS")
# (either quote style, flexible whitespace). This covers both the
# `message_queue=...,` and `SocketIO(message_queue=...)` forms.
pattern = re.compile(
    r"""(["'])amqp://\1\s*\+\s*app\.config\.get\(\s*["']OTS_RABBITMQ_SERVER_ADDRESS["']\s*\)"""
)

quote = '__import__("urllib.parse").parse.quote_plus'
replacement = (
    '"amqp://"'
    f' + {quote}(str(app.config.get("OTS_RABBITMQ_USERNAME", "guest")))'
    ' + ":"'
    f' + {quote}(str(app.config.get("OTS_RABBITMQ_PASSWORD", "guest")))'
    ' + "@"'
    ' + str(app.config.get("OTS_RABBITMQ_SERVER_ADDRESS", "127.0.0.1"))'
)

total = 0
for rel in targets:
    path = os.path.join(site_packages, rel)
    if not os.path.exists(path):
        print(f"skip (missing): {path}")
        continue
    with open(path) as f:
        src = f.read()
    new_src, n = pattern.subn(lambda m: replacement, src)
    if n == 0:
        print(f"WARNING: no match in {path}")
        continue
    with open(path, "w") as f:
        f.write(new_src)
    print(f"patched {n} occurrence(s) in {path}")
    total += n

if total == 0:
    sys.exit("ERROR: nothing was patched; upstream source likely changed")