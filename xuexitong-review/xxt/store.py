"""本地数据的位置和读写。所有资料都只存在 data/ 里，不会进 git。"""
import hashlib
import json
import os
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = Path(os.environ.get("XXT_DATA") or ROOT / "data")
IMG = re.compile(r"\[\[img:(.+?)\]\]")  # 正文里的图片占位符：[[img:相对 data/ 的路径]]


def digest(*parts):
    h = hashlib.sha256()
    for p in parts:
        b = p if isinstance(p, bytes) else str(p).encode()
        h.update(len(b).to_bytes(8, "big") + b)
    return h.hexdigest()[:16]


def write_json(path, obj):
    """先写临时文件再替换，中途中断不会弄坏旧数据。"""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(obj, ensure_ascii=False, indent=1), encoding="utf-8")
    tmp.replace(path)


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))
