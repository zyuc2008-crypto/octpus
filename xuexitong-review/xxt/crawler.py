"""抓取自己学习通账号里能看到的资料。

只读：不提交作业、不刷进度、不打开未完成的作业。用户自己在浏览器里登录和过验证码。
"""
import json
import random
import re
import time
from pathlib import PurePosixPath
from urllib.parse import urlencode, urlparse

from . import parse
from .store import DATA, IMG, digest, write_json

MOOC1 = "https://mooc1.chaoxing.com"
MOOC2 = "https://mooc2-ans.chaoxing.com/mooc2-ans"
LOGIN = "https://passport2.chaoxing.com/login?" + urlencode({"refer": "https://i.chaoxing.com/"})
VIEWER = f"{MOOC1}/ananas/modules/pdf/index.html"


class NeedLogin(Exception):
    pass


class FetchError(Exception):
    pass


def safe_name(name, limit=60):
    """转成 Windows 也能用的文件名，保留扩展名。"""
    name = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", name).strip(" .") or "未命名"
    stem, ext = re.fullmatch(r"(.*?)(\.\w{1,5})?", name, re.S).groups()
    return stem[:limit].rstrip(" .") + (ext or "")


def with_params(url, params):
    return url + ("&" if "?" in url else "?") + urlencode(params)


class BrowserFetcher:
    """沿用浏览器里的登录状态。每次请求之间都会停顿。"""

    def __init__(self, page, delay=(1.0, 2.2)):
        self.page, self.delay = page, delay

    def get(self, url, referer=None, form=None):
        for _ in range(3):
            time.sleep(random.uniform(*self.delay))
            opts = {"timeout": 90_000, "headers": {"Referer": referer} if referer else {}}
            try:
                req = self.page.request
                r = req.post(url, form=form, **opts) if form else req.get(url, **opts)
                final, status, body = r.url, r.status, r.body()
                r.dispose()
            except Exception as e:  # Playwright 的网络错误没有更细的类型
                raise FetchError(f"网络错误：{str(e).splitlines()[0]}") from e
            if re.search("antispider|showVerify|processVerify", final):
                self.page.goto(final)
                input("学习通要求验证。请在浏览器里完成，再回到这里按回车…")
                continue
            if "passport2.chaoxing.com" in final:
                raise NeedLogin
            if status >= 400:
                raise FetchError(f"HTTP {status}")
            return final, body
        raise FetchError("验证没有通过")


class Crawler:
    def __init__(self, fetch, data=DATA, log=print):
        self.fetch, self.data, self.log, self.problems = fetch, data, log, []

    def html(self, url, **kw):
        final, body = self.fetch.get(url, **kw)
        return final, body.decode("utf-8", "replace")

    def problem(self, what, why, html=None):
        note = f"{what}：{why}"
        if html:
            path = self.data / "debug" / f"{safe_name(what, 40)}-{digest(html)[:6]}.html"
            self._write(path, html.encode())
            note += f"（页面已存到 {path}）"
        self.problems.append(note)
        self.log("  ! " + note)

    def courses(self):
        final, html = self.html(f"{MOOC2}/visit/courselistdata", form={
            "courseType": "1", "courseFolderId": "0", "query": "", "superstarClass": "0"})
        found = parse.courses(html, final)
        if not found:
            self.problem("课程列表", "没有识别到课程", html)
        return found

    def course(self, info):
        self.dir = self.data / "courses" / safe_name(f"{info['name']}-{info['id']}")
        self.result = {"id": info["id"], "name": info["name"], "chapters": [], "questions": []}
        final, html = self.html(info["url"])
        values, nav = parse.course_page(html, final)
        for label, step in (("章节", self._chapters), ("资料", self._materials), ("作业", self._homework)):
            self.log(f"  {label}…")
            try:
                step(info, values, nav)
            except FetchError as e:
                self.problem(f"{info['name']} {label}", str(e))
        if self.result["chapters"] or self.result["questions"]:
            write_json(self.dir / "course.json", self.result)
        self.log(f"  完成：{len(self.result['chapters'])} 个章节/资料，{len(self.result['questions'])} 道题")

    def _chapters(self, info, values, nav):
        ids = {"courseid": info["id"], "clazzid": info["clazz"], "cpi": info["cpi"], "ut": "s"}
        _, html = self.html(with_params(nav.get("章节") or f"{MOOC2}/mycourse/studentcourse", ids))
        items = parse.chapters(html)
        if not items:
            self.problem(f"{info['name']} 章节", "没有识别到章节", html)
        for item in items:
            chapter, texts = {**item, "text": "", "files": []}, []
            for num in range(20):
                try:
                    final, html = self.html(with_params(f"{MOOC1}/mooc-ans/knowledge/cards", {
                        **ids, "knowledgeid": item["id"], "num": num, "v": "20160407-3"}))
                except FetchError as e:
                    self.problem(item["title"], str(e))
                    break
                card = parse.card(html, final)
                if not card["exists"]:  # 标签页到头了，或者章节没开放
                    if num == 0 and "未开放" not in html:
                        self.problem(item["title"], "没有识别到章节内容", html)
                    break
                texts.append(self._localize(card["text"]))
                for doc in card["docs"]:
                    self._file(chapter, doc)
                for att in card["quizzes"]:
                    job = str(att.get("jobid") or "")
                    self._questions(with_params(f"{MOOC1}/mooc-ans/api/work", {
                        "api": "1", "workId": job.replace("work-", ""), "jobid": job, "originJobId": job,
                        "needRedirect": "true", "skipHeader": "true", "knowledgeid": item["id"],
                        "ktoken": card["ktoken"], "cpi": info["cpi"], "ut": "s", "clazzId": info["clazz"],
                        "type": "", "enc": att.get("enc", ""), "mooc2": "1", "courseid": info["id"]}),
                        item["title"], final)
            chapter["text"] = "\n".join(t for t in texts if t)
            if chapter["text"] or chapter["files"]:
                self.result["chapters"].append(chapter)
                self.log(f"    {item['title']}")

    def _materials(self, info, values, nav):
        url = with_params(nav.get("资料") or f"{MOOC2}/coursedata/stu-datalist", {
            "courseid": info["id"], "clazzid": info["clazz"], "cpi": info["cpi"], "ut": "s",
            "t": values.get("t", ""), "stuenc": values.get("enc", "")})
        queue, visited = [(url, "")], set()
        while queue:
            here, folder = queue.pop(0)
            _, html = self.html(here)
            files, folders = parse.materials(html)
            if not (files or folders or folder or "暂无" in html):
                self.problem(f"{info['name']} 资料", "没有识别到资料", html)
            for f in files:
                chapter = {"id": "m" + f["object"], "title": folder + f["name"], "text": "", "files": []}
                self._file(chapter, f)
                if chapter["files"]:
                    self.result["chapters"].append(chapter)
                    self.log(f"    {chapter['title']}")
            for d in folders:
                if d["id"] and d["id"] not in visited:
                    visited.add(d["id"])
                    queue.append((with_params(url, {"dataId": d["id"], "dataName": d["name"]}),
                                  f"{folder}{d['name']} / "))

    def _homework(self, info, values, nav):
        url = with_params(nav.get("作业") or f"{MOOC1}/mooc2/work/list", {
            "courseId": info["id"], "classId": info["clazz"], "cpi": info["cpi"], "ut": "s",
            "enc": values.get("workEnc", "")})
        seen = set()
        for page in range(1, 51):
            final, html = self.html(with_params(url, {"pageNum": page}))
            works = [w for w in parse.homework(html, final) if w["url"] not in seen]
            if page == 1 and not works and "暂无" not in html:
                self.problem(f"{info['name']} 作业", "没有识别到作业", html)
            if not works:
                break
            for w in works:
                seen.add(w["url"])
                if w["done"]:
                    self._questions(w["url"], w["title"], final)
                else:
                    self.log(f"    {w['title']}：未完成或未批改，不打开")

    def _questions(self, url, title, referer):
        if not (urlparse(url).hostname or "").endswith(".chaoxing.com"):
            return self.problem(title, "链接不在学习通网站上，跳过")
        try:
            final, html = self.html(url, referer=referer)
        except FetchError as e:
            return self.problem(title, str(e))
        if parse.answerable(html, final):
            return self.log(f"    {title}：还可以作答，跳过")
        if "font-cxsecret" in html:
            return self.problem(title, "题目文字被平台加密显示，不收录")
        found = parse.questions(html, final, title)
        if not found:
            return self.problem(title, "没有识别到题目（也可能是老师不允许查看）", html)
        have = {q["id"] for q in self.result["questions"]}
        for q in found:
            if q["id"] not in have:
                have.add(q["id"])
                for k in ("stem", "answer", "mine", "analysis"):
                    q[k] = self._localize(q[k])
                q["options"] = [self._localize(o) for o in q["options"]]
                self.result["questions"].append(q)
        self.log(f"    {title}：{len(found)} 道题")

    def _file(self, chapter, doc):
        folder, tag = self.dir / "files", digest(doc["object"])[:10]
        path = next(folder.glob(f"{tag}-*"), None)  # 下载过就不再下载
        if not path:
            try:
                _, body = self.fetch.get(f"{MOOC1}/ananas/status/{doc['object']}?flag=normal", referer=VIEWER)
                meta = json.loads(body)
                url = meta.get("pdf") or meta.get("download") or meta.get("http")
                if not url:
                    return self.problem(doc["name"], "平台没有给出文件地址")
                _, body = self.fetch.get(url, referer=VIEWER)
            except (FetchError, ValueError) as e:
                return self.problem(doc["name"], f"下载失败：{e}")
            name = meta.get("filename") or doc["name"]
            if body.startswith(b"%PDF"):
                name = re.sub(r"\.\w{1,5}$", "", name) + ".pdf"
            path = folder / f"{tag}-{safe_name(name)}"
            self._write(path, body)
        chapter["files"].append({"name": doc["name"], "path": path.relative_to(self.data).as_posix()})

    def _localize(self, text):
        """把正文里的网络图片下载到本地。"""
        def swap(m):
            url = m[1]
            if urlparse(url).scheme not in ("http", "https"):
                return ""
            ext = PurePosixPath(urlparse(url).path).suffix.lower()
            ext = ext if ext in (".png", ".jpg", ".jpeg", ".gif", ".webp") else ".png"
            path = self.dir / "images" / (digest(url) + ext)
            if not path.exists():
                try:
                    self._write(path, self.fetch.get(url, referer=MOOC1 + "/")[1])
                except FetchError as e:
                    self.problem("图片", str(e))
                    return "[图片下载失败]"
            return f"[[img:{path.relative_to(self.data).as_posix()}]]"
        return IMG.sub(swap, text)

    def _write(self, path, body):
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_name("~" + path.name)
        tmp.write_bytes(body)
        tmp.replace(path)


def choose(items, answer):
    """'1,3-5'；留空表示全部。"""
    if not answer.strip():
        return items
    picked = []
    for part in re.split(r"[,，\s]+", answer.strip()):
        m = re.fullmatch(r"(\d+)(?:-(\d+))?", part)
        lo, hi = (int(m[1]), int(m[2] or m[1])) if m else (0, 0)
        if not 1 <= lo <= hi <= len(items):
            raise ValueError(part)
        picked += [i for i in items[lo - 1:hi] if i not in picked]
    return picked


def open_browser(p):
    """用电脑上已有的 Edge 或 Chrome，登录状态单独存在 data/browser。"""
    for channel in ("msedge", "chrome"):
        try:
            return p.chromium.launch_persistent_context(
                DATA / "browser", channel=channel, headless=False, no_viewport=True)
        except Exception as e:
            error = str(e).splitlines()[0]
    raise SystemExit(f"打不开浏览器，请先安装 Edge 或 Chrome。\n{error}")


def run():
    from playwright.sync_api import sync_playwright

    with sync_playwright() as p:
        context = open_browser(p)
        page = context.pages[0] if context.pages else context.new_page()
        crawler = Crawler(BrowserFetcher(page))

        def signed_in(action):
            while True:
                try:
                    return action()
                except NeedLogin:
                    page.goto(LOGIN)
                    input("请在弹出的浏览器里登录学习通，成功后回到这里按回车…")

        try:
            courses = signed_in(crawler.courses)
            for i, c in enumerate(courses, 1):
                print(f"{i:>3}. {c['name']}")
            picked = None if courses else []
            while picked is None:
                try:
                    picked = choose(courses, input("抓哪些课？如 1,3-5；直接回车抓全部："))
                except ValueError as e:
                    print(f"看不懂“{e}”，请重新输入。")
            for c in picked:
                print(f"\n{c['name']}")
                try:
                    signed_in(lambda: crawler.course(c))
                except FetchError as e:
                    crawler.problem(c["name"], str(e))
        except FetchError as e:
            print(f"连不上学习通：{e}")
        finally:
            context.close()
    if crawler.problems:
        print(f"\n有 {len(crawler.problems)} 处没有抓到：")
        print("\n".join(f" - {x}" for x in crawler.problems))
