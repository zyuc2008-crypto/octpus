import json

import pytest

from xxt import build, crawler, library, parse

OID, VID = "a" * 32, "b" * 32
HOST = "https://mooc1.chaoxing.com"

QUESTIONS = """
<div class="questionLi"><h3 class="mark_name">1. <span>(单选题, 5分)</span> 利率上升时现值？<img src="/f.png"></h3>
<ul class="mark_letter"><li>A. 上升</li><li>B. 下降</li></ul>
<div><span>我的答案: A:上升</span></div><div><span>正确答案: B:下降</span></div>
<div>答案解析：折现更多</div><span class="marking_cuo"></span></div>
<div class="TiMu"><div class="Zy_TItle">2 【判断题】年金都有期限。</div>
<div>我的答案：×</div><div class="marking_dui"></div></div>
<div class="questionLi"><h3 class="mark_name">3. (简答题) 解释久期</h3><div>我的答案：<p>第一行</p><p>第二行</p></div><div>正确答案：价格敏感度</div></div>"""

CARD = "<body><p>正文&nbsp;内容</p><script>mArg = ''; mArg = %s;</script></body>" % json.dumps({
    "defaults": {"ktoken": "k"}, "attachments": [
        {"type": "document", "property": {"module": "insertdoc", "objectid": OID, "name": "讲义.pptx"}},
        {"type": "video", "property": {"module": "insertvideo", "objectid": VID, "name": "v.mp4"}},
        {"type": "workid", "jobid": "work-11", "isPassed": True, "property": {"module": "work"}},
        {"type": "workid", "jobid": "work-22", "property": {"module": "work"}}]})


class Fake:
    def __init__(self):
        self.urls = []

    def get(self, url, referer=None, form=None):
        self.urls.append(url)
        for part, body in [
            ("courselistdata", '<div class="course"><a href="/visit/c?courseid=9&clazzid=8&cpi=7"><span class="course-name" title="利息理论"></span></a></div>'),
            ("/visit/c?", '<input id="workEnc" value="WE"><input id="enc" value="E">'),
            ("studentcourse", '<div id="cur5"><a class="clicktitle">1.1 年金</a></div>'),
            ("num=0", CARD), ("num=1", "<p>没有了</p>"),
            ("stu-datalist", f'<ul dataname="复习.pdf" type="pdf" oid="{OID}"></ul><ul dataname="录像.mp4" type="mp4" oid="{VID}"></ul>'),
            ("work/list", '<ul><li data="/work/view?id=1"><p class="overHidden2">作业一</p><p class="status">已完成</p></li>'
                          '<li data="/work/view?id=2"><p class="overHidden2">作业二</p><p class="status">未交</p></li>'
                          '<li data="/work/view?id=3"><p class="overHidden2">作业三</p><p class="status">待批阅</p></li></ul>'),
            ("/work/view?id=1", QUESTIONS), ("workId=11", '<a class="btnSubmit"></a>' + QUESTIONS),
            ("ananas/status", json.dumps({"pdf": "https://s3.cldisk.com/x.pdf", "filename": "讲义.pptx"})),
            ("x.pdf", "%PDF-1.4 x"), ("f.png", "png"),
        ]:
            if part in url:
                return url if url.startswith("http") else HOST + url, body.encode()
        raise AssertionError("不该访问 " + url)


def test_whole_course(tmp_path):
    fake = Fake()
    c = crawler.Crawler(fake, tmp_path, log=lambda *_: None)
    c.course(c.courses()[0])
    assert c.problems == []
    # 未完成、待批阅的作业和测验从未被打开；视频没有下载
    assert not any(x in u for u in fake.urls for x in ("id=2", "id=3", "workId=22", VID))
    saved = json.loads(next(tmp_path.glob("courses/*/course.json")).read_text("utf-8"))
    assert saved["chapters"][0]["text"] == "正文 内容"
    assert [len(ch["files"]) for ch in saved["chapters"]] == [1, 1]
    assert sum("x.pdf" in u for u in fake.urls) == 1  # 同一份文件只下载一次
    a, b, d = saved["questions"]
    assert (a["kind"], a["options"], a["answer"], a["mine"], a["correct"]) == ("single", ["上升", "下降"], "B", "A", False)
    assert a["stem"].startswith("利率上升时现值？[[img:courses/") and a["analysis"] == "折现更多"
    assert (b["kind"], b["stem"], b["answer"]) == ("judge", "年金都有期限。", "错")
    assert (d["mine"], d["answer"], d["correct"]) == ("第一行\n第二行", "价格敏感度", None)
    bundle = build.bundle(library.load(tmp_path, log=lambda *_: None), tmp_path)
    assert len(bundle["courses"][0]["questions"]) == 3


def test_unknown_page_is_saved_for_debugging(tmp_path):
    class Odd:
        def get(self, url, **kw): return url, b"<p>new layout</p>"
    c = crawler.Crawler(Odd(), tmp_path, log=lambda *_: None)
    assert c.courses() == [] and c.problems and list((tmp_path / "debug").glob("*.html"))


def test_answerable_pages():
    assert parse.answerable("", HOST + "/mooc-ans/mooc2/work/dowork?x=1")
    assert not parse.answerable(QUESTIONS, HOST + "/mooc2/work/view?x=1")


def test_choose_and_names():
    assert crawler.choose(list("abcd"), "1,3-4") == ["a", "c", "d"] and crawler.choose([1], "") == [1]
    for bad in ("0", "5", "x", "3-1"):
        with pytest.raises(ValueError):
            crawler.choose(list("abcd"), bad)
    assert crawler.safe_name('a/b:c?.pdf') == "a_b_c_.pdf" and len(crawler.safe_name("长" * 200 + ".pdf")) == 64
