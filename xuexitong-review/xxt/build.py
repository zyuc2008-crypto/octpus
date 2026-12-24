"""把所有内容合成一个可以直接双击打开的本地网站。"""
import json
import shutil
from datetime import datetime
from pathlib import Path

from . import generate
from .store import DATA, digest

WEB = Path(__file__).parent / "web"


def bundle(courses, data=DATA):
    out = []
    for c in courses:
        questions = {}
        for q in c["questions"]:
            qid = f"{c['id']}:{q['id']}"
            questions[qid] = {**q, "id": qid, "from": "学习通"}
        chapters = []
        for ch in c["chapters"]:
            jobs = generate.jobs_for(ch, data, log=lambda *_: None)
            packs = [p for p in (generate.cached(key, data) for key, _, _ in jobs) if p]
            cid = f"{c['id']}:{ch['id']}"
            cards = {digest(cid, k["front"]): k for p in packs for k in p["cards"]}
            for q in (q for p in packs for q in p["questions"]):
                qid = f"{cid}:{digest(q['stem'], *q['options'])}"
                questions[qid] = {
                    "id": qid, "from": "AI", "source": ch["title"], "kind": q["kind"], "stem": q["stem"],
                    "options": q["options"], "answer": q["answer"], "mine": "", "correct": None,
                    "analysis": q["explanation"]}
            chapters.append({
                "id": cid, "title": ch["title"], "text": ch["full"], "files": ch["files"],
                "outline": [s for p in packs for s in p["outline"]],
                "cards": [{"id": i, **k} for i, k in cards.items()]})
        out.append({"id": c["id"], "name": c["name"], "chapters": chapters, "questions": list(questions.values())})
    return {"built": datetime.now().strftime("%Y-%m-%d %H:%M"), "courses": out}


def run(courses, data=DATA):
    site = data / "site"
    site.mkdir(parents=True, exist_ok=True)
    for f in WEB.iterdir():
        shutil.copyfile(f, site / f.name)
    # 写成 JS 而不是 JSON：双击打开的网页不能读取本地 JSON
    payload = json.dumps(bundle(courses, data), ensure_ascii=False)
    (site / "data.js").write_text(f"window.REVIEW = {payload};\n", encoding="utf-8")
    return site / "index.html"
