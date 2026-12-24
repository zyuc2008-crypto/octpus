"""读出所有课程并提取文件文字。

课程有两个来源：data/manual/<课程名>/ 下手动放入的文件，和 data/courses/*/course.json。
"""
import re

from .store import DATA, digest, read_json

READABLE = {".pdf", ".pptx", ".docx", ".txt", ".md"}


def extract(path):
    """返回 (文字, 是否为扫描版 PDF)。"""
    ext = path.suffix.lower()
    if ext == ".pdf":
        from pypdf import PdfReader
        pages = [(p.extract_text() or "").strip() for p in PdfReader(path).pages]
        text = "\n\n".join(p for p in pages if p)
        return text, len(re.sub(r"\s", "", text)) < 30 * max(len(pages), 1)
    if ext == ".pptx":
        from pptx import Presentation
        out = []
        for i, slide in enumerate(Presentation(path).slides, 1):
            parts = list(_shapes(slide.shapes))
            if slide.has_notes_slide and slide.notes_slide.notes_text_frame:
                parts.append(slide.notes_slide.notes_text_frame.text)
            parts = [p.strip() for p in parts if p.strip()]
            if parts:
                out.append(f"第 {i} 页\n" + "\n".join(parts))
        return "\n\n".join(out), False
    if ext == ".docx":
        from docx import Document
        out = []
        for block in Document(path).iter_inner_content():
            if hasattr(block, "rows"):
                out += [" | ".join(c.text.strip() for c in row.cells) for row in block.rows]
            else:
                out.append(block.text)
        return "\n".join(t for t in out if t.strip()), False
    raw = path.read_bytes()
    for enc in ("utf-8-sig", "gb18030"):
        try:
            return raw.decode(enc), False
        except UnicodeDecodeError:
            pass
    return raw.decode("utf-8", "replace"), False


def _shapes(shapes):
    for s in shapes:
        if s.shape_type == 6:  # 组合图形
            yield from _shapes(s.shapes)
        elif getattr(s, "has_table", False) and s.has_table:
            for row in s.table.rows:
                yield " | ".join(c.text for c in row.cells)
        elif s.has_text_frame:
            yield s.text_frame.text


def load(data=DATA, log=print):
    """每个章节补上 full（正文 + 文件文字）和 scans（要按图片阅读的 PDF）。"""
    courses = [read_json(p) for p in sorted((data / "courses").glob("*/course.json"))]
    manual = data / "manual"
    for folder in sorted(p for p in manual.glob("*") if p.is_dir()):
        chapters = []
        for f in sorted(folder.rglob("*")):
            if not f.is_file() or f.name.startswith(("~", ".")):
                continue
            if f.suffix.lower() not in READABLE:
                log(f"  ! 不支持 {f.name}，请先另存为 PDF、PPTX 或 DOCX")
                continue
            rel = f.relative_to(data).as_posix()
            chapters.append({"id": "f" + digest(rel), "title": f.relative_to(folder).with_suffix("").as_posix(),
                             "text": "", "files": [{"name": f.name, "path": rel}]})
        same = next((c for c in courses if c["name"] == folder.name), None)
        if same:
            same["chapters"] += chapters
        elif chapters:
            courses.append({"id": "manual-" + digest(folder.name), "name": folder.name,
                            "chapters": chapters, "questions": []})
    for ch in (ch for c in courses for ch in c["chapters"]):
        parts, ch["scans"] = [ch["text"]], []
        for f in ch["files"]:
            path = data / f["path"]
            if path.suffix.lower() not in READABLE:
                continue
            try:
                text, scan = extract(path)
            except Exception as e:  # 解析库遇到坏文件会抛各种错误，只跳过这一个
                log(f"  ! 读不了 {f['name']}：{type(e).__name__}: {e}")
                continue
            if text.strip():
                parts.append(f"【{f['name']}】\n{text}")
            if scan:
                ch["scans"].append(f["path"])
            elif not text.strip():
                log(f"  ! {f['name']} 里没有可读的文字")
        ch["full"] = "\n\n".join(p for p in parts if p.strip())
    return courses
