import json
from types import SimpleNamespace as NS

import anthropic
from docx import Document
from pptx import Presentation

from xxt import build, generate, library

PACK = {
    "outline": [{"heading": "年金", "points": ["期末付年金在每期末支付"]}],
    "cards": [{"front": "什么是现值？", "back": "未来金额折算到现在的价值"}],
    "questions": [
        {"kind": "single", "stem": "利率上升，现值如何变化？", "options": ["上升", "下降"], "answer": "B", "explanation": "折现更多"},
        {"kind": "single", "stem": "坏题", "options": ["甲", "乙"], "answer": "D", "explanation": ""},
    ],
}


class FakeClient:
    def __init__(self, stops=()):
        self.stops, self.calls = list(stops), 0
        self.messages = NS(count_tokens=lambda **k: NS(input_tokens=1000))
        self.beta = NS(messages=NS(stream=self.stream))

    def stream(self, **kw):
        self.calls += 1
        stop = self.stops.pop(0) if self.stops else "end_turn"
        reply = NS(model=kw["model"], stop_reason=stop, usage=NS(input_tokens=1000, output_tokens=2000),
                   content=[NS(type="text", text=json.dumps(PACK) if stop == "end_turn" else "")])

        class Ctx:
            def __enter__(self): return NS(get_final_message=lambda: reply)
            def __exit__(self, *a): return False
        return Ctx()


def library_with(tmp_path, n=1):
    folder = tmp_path / "manual" / "利息理论"
    folder.mkdir(parents=True)
    for i in range(n):
        (folder / f"第{i}章.txt").write_text(f"第{i}章 年金的现值。" * 20, encoding="utf-8")
    return library.load(tmp_path, log=lambda *_: None)


def test_extracts_office_and_gbk(tmp_path):
    folder = tmp_path / "manual" / "课"
    folder.mkdir(parents=True)
    d = Document(); d.add_paragraph("段落一"); t = d.add_table(1, 2)
    t.cell(0, 0).text, t.cell(0, 1).text = "甲", "乙"; d.add_paragraph("段落二"); d.save(folder / "a.docx")
    p = Presentation(); s = p.slides.add_slide(p.slide_layouts[5]); s.shapes.title.text = "标题页"; p.save(folder / "b.pptx")
    (folder / "c.txt").write_bytes("国标编码".encode("gb18030"))
    (folder / "d.pdf").write_bytes(b"broken")
    logs = []
    texts = [c["full"] for c in library.load(tmp_path, logs.append)[0]["chapters"]]
    assert "段落一\n甲 | 乙\n段落二" in texts[0]
    assert "标题页" in texts[1] and "国标编码" in texts[2] and texts[3] == ""
    assert any("d.pdf" in x for x in logs)


def test_split_keeps_everything():
    text = "短行\n" * 50 + "长" * 95 + "\n尾"
    parts = generate.split(text, 20)
    assert "".join(parts) == text and all(0 < len(p) <= 20 for p in parts)


def test_generate_caches_and_drops_bad_questions(tmp_path):
    courses, client = library_with(tmp_path), FakeClient()
    assert generate.run(courses, tmp_path, client, lambda _: "")
    assert generate.run(courses, tmp_path, client, lambda _: "")
    assert client.calls == 1
    c = build.bundle(courses, tmp_path)["courses"][0]
    assert [q["answer"] for q in c["questions"]] == ["B"]
    assert len(c["chapters"][0]["cards"]) == 1


def test_retry_budget_and_cancel(tmp_path):
    courses = library_with(tmp_path, 3)
    client = FakeClient(["schema_enforcement_failed"])
    generate.run(courses, tmp_path, client, lambda _: "n")
    assert client.calls == 0
    generate.run(courses, tmp_path, client, lambda _: "0.08")  # 每次 0.044，第一段重试后就到上限
    assert client.calls == 2 and len(list((tmp_path / "generated").iterdir())) == 1


def test_schema_is_strict():
    schema = anthropic.transform_schema(generate.Pack)
    assert schema["additionalProperties"] is False and set(schema["required"]) == {"outline", "cards", "questions"}
