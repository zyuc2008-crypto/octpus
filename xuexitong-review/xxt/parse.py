"""把学习通网页解析成普通数据。这里不联网；学习通改版时通常只需要改这个文件。"""
import copy
import json
import re
from urllib.parse import parse_qs, urljoin, urlparse

from bs4 import BeautifulSoup

from .store import digest

MEDIA = re.compile(r"\.(mp4|flv|avi|mov|wmv|mkv|mp3|wav|m4a)$", re.I)
OBJECT_ID = re.compile(r"^[0-9a-f]{32}$")


def soup_of(html):
    return BeautifulSoup(html, "html.parser")


def text_of(el, base=""):
    """取出文字，图片换成 [[img:绝对地址]]。"""
    el = copy.copy(el)
    for junk in el.select("script, style, iframe, input, textarea"):
        junk.decompose()
    for img in el.select("img"):
        src = img.get("data-original") or img.get("src") or ""
        img.replace_with(f"[[img:{urljoin(base, src)}]]" if src and not src.startswith("data:") else "")
    for br in el.select("br"):
        br.replace_with("\n")
    for block in el.select("p, div, li, tr, h1, h2, h3, h4, h5, h6"):
        block.append("\n")
    text = el.get_text().replace("\xa0", " ").replace("\u200b", "")
    lines = (re.sub(r"[ \t\r]+", " ", ln).strip() for ln in text.split("\n"))
    return "\n".join(ln for ln in lines if ln)


def courses(html, base):
    out = []
    for el in soup_of(html).select("div.course, li.course"):
        link = el.select_one("a[href*='courseid'], a[href*='courseId']")
        name = el.select_one(".course-name")
        if not link or not name:
            continue
        url = urljoin(base, link["href"])
        q = {k.lower(): v[0] for k, v in parse_qs(urlparse(url).query).items()}
        if q.get("courseid") and q.get("clazzid"):
            out.append({"id": q["courseid"], "clazz": q["clazzid"], "cpi": q.get("cpi", ""),
                        "name": name.get("title") or name.get_text(strip=True), "url": url})
    return out


def course_page(html, base):
    """课程首页的隐藏参数和左侧导航地址。"""
    soup = soup_of(html)
    values = {i["id"]: i.get("value", "") for i in soup.select("input[id]")}
    nav = {a.get("title") or a.get_text(strip=True): urljoin(base, a["data-url"])
           for a in soup.select("a[data-url]")}
    return values, nav


def chapters(html):
    out = {}
    for el in soup_of(html).select("[id^=cur]"):
        m = re.fullmatch(r"cur(\d+)", el["id"])
        if m and m[1] not in out:
            t = el.select_one(".clicktitle, .catalog_name, [title]")
            name = (t.get("title") or t.get_text(" ", strip=True)) if t else ""
            out[m[1]] = {"id": m[1], "title": " ".join(name.split()) or f"章节 {m[1]}"}
    return list(out.values())


def card(html, base):
    """章节里的一个标签页：正文、文档、已完成的测验。"""
    marg = {}
    for m in re.finditer(r"mArg\s*=\s*(?=\{)", html):
        try:
            marg, _ = json.JSONDecoder().raw_decode(html, m.end())
            break
        except ValueError:
            continue
    docs, quizzes = {}, []
    for att in marg.get("attachments") or []:
        prop = att.get("property") or {}
        module = str(prop.get("module") or "")
        oid = prop.get("objectid") or att.get("objectId")
        if module == "work" or att.get("type") == "workid":
            if att.get("isPassed") is True:
                quizzes.append(att)
        elif oid and "doc" in f"{module} {att.get('type')}":
            docs[oid] = prop.get("name") or oid
    return {"text": text_of(soup_of(html), base), "quizzes": quizzes,
            "docs": [{"object": k, "name": v} for k, v in docs.items()],
            "ktoken": (marg.get("defaults") or {}).get("ktoken", ""), "exists": bool(marg)}


def materials(html):
    """资料区列表，返回 (文件, 文件夹)。"""
    files, folders = [], []
    for el in soup_of(html).select("[dataname]"):
        if "folder" in (el.get("type") or "").lower():
            folders.append({"id": el.get("id", ""), "name": el["dataname"]})
            continue
        if MEDIA.search(el["dataname"]):
            continue
        oid = next((v for v in el.attrs.values() if isinstance(v, str) and OBJECT_ID.match(v)), "")
        if oid:
            files.append({"object": oid, "name": el["dataname"]})
    return files, folders


def homework(html, base):
    """作业列表。只有平台明确标为已完成/已批阅时 done 才为真。"""
    out = []
    for li in soup_of(html).select("li[data]"):
        title, status = li.select_one(".overHidden2, .title, p"), li.select_one(".status")
        state = status.get_text(strip=True) if status else ""
        out.append({"url": urljoin(base, li["data"]),
                    "title": title.get_text(strip=True) if title else "作业",
                    "done": bool(re.search("已完成|已批阅|已批改", state))})
    return out


def answerable(html, url):
    """页面还能作答时返回真，这种页面一律不收录。"""
    return "/dowork" in url.lower() or bool(
        soup_of(html).select_one("#submitForm, .btnSubmit, a[onclick*='submitWork'], a[onclick*='btnBlueSubmit']"))


KINDS = {"单选题": "single", "多选题": "multiple", "判断题": "judge"}
_END = r"(?=\n?\s*(?:正确答案|我的答案|学生答案|答案解析|解析|知识点|得分|本题得分|难度|批语)\s*[:：]|\Z)"


def _field(labels, text):
    m = re.search(rf"(?:{labels})\s*[:：]\s*(.*?){_END}", text, re.S)
    return m[1].strip() if m else ""


def normalize(kind, answer):
    if kind in ("single", "multiple"):
        m = re.match(r"[A-Z](?:[\s,，、;；]*[A-Z])*(?![a-z])", answer)
        return "".join(sorted(set(re.findall("[A-Z]", m[0])))) if m else ""
    if kind == "judge":
        return ("对" if re.match(r"对|正确|√|true", answer, re.I)
                else "错" if re.match(r"错|×|false", answer, re.I) else "")
    return answer


def questions(html, base, source):
    out = []
    for box in soup_of(html).select(".questionLi, .TiMu"):
        stem_el = box.select_one(".mark_name, .Zy_TItle")
        if not stem_el:
            continue
        stem = text_of(stem_el, base)
        kind = "short"
        label = re.search(r"[(（【\[]\s*([^()（）【】\[\]]{1,8}题)[^()（）【】\[\]]{0,20}[)）】\]]", stem)
        if label:
            kind = KINDS.get(label[1], "short")
            stem = re.sub(r"^\s*\d+\s*[.、．]?\s*", "", stem[:label.start()]) + stem[label.end():]
        stem = stem.strip()
        options = [text_of(li, base) for li in box.select(".mark_letter li, .Zy_ulTop li")]
        options = [re.sub(rf"^{chr(65 + i)}(?:\s*[.、．:：]\s*|\s+)", "", o) for i, o in enumerate(options)]
        rest = copy.copy(box)
        for el in rest.select(".mark_name, .Zy_TItle, .mark_letter, .Zy_ulTop"):
            el.decompose()
        text = text_of(rest, base)
        if kind in ("single", "multiple") and not options:
            kind = "short"
        answer = normalize(kind, _field("正确答案", text))
        mine = normalize(kind, _field("我的答案|学生答案", text))
        correct = (True if box.select_one(".marking_dui") else
                   False if box.select_one(".marking_cuo, .marking_bandui") else
                   answer == mine if answer and mine and kind != "short" else None)
        if stem:
            out.append({"id": digest(stem, *options), "source": source, "kind": kind, "stem": stem,
                        "options": options, "answer": answer or (mine if correct else ""), "mine": mine,
                        "correct": correct, "analysis": _field("答案解析|解析", text)})
    return out
