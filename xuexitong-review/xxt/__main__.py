import argparse
import sys
import webbrowser

from .store import DATA


def crawl():
    from . import crawler
    crawler.run()


def loaded():
    from . import library
    courses = library.load()
    if not courses:
        print(f"还没有资料。请在 {DATA / 'manual'} 里按课程名建文件夹，把课件放进去。")
    return courses


def generate():
    from . import generate as g
    if courses := loaded():
        g.run(courses)


def build(show=True):
    from . import build as b
    if courses := loaded():
        path = b.run(courses)
        print(f"网站已生成：{path}")
        if show:
            webbrowser.open(path.resolve().as_uri())


ACTIONS = [
    ("crawl", "抓取学习通资料", crawl),
    ("generate", "用 Claude 整理提纲、卡片和练习题（付费，会先估价）", generate),
    ("build", "生成并打开复习网站", build),
]


def main():
    for s in (sys.stdout, sys.stderr):
        s.reconfigure(errors="replace")
    ap = argparse.ArgumentParser(prog="xxt", description="学习通复习助手，不带参数时显示菜单")
    ap.add_argument("action", nargs="?", choices=[a[0] for a in ACTIONS])
    ap.add_argument("--no-open", action="store_true", help="生成网站后不自动打开")
    args = ap.parse_args()
    (DATA / "manual").mkdir(parents=True, exist_ok=True)
    try:
        if args.action == "build":
            build(show=not args.no_open)
        elif args.action:
            next(a[2] for a in ACTIONS if a[0] == args.action)()
        else:
            while True:
                print("\n学习通复习助手")
                for i, a in enumerate(ACTIONS, 1):
                    print(f"  {i}. {a[1]}")
                print("  0. 退出")
                pick = input("请选择：").strip()
                if pick == "0":
                    return
                if pick in [str(i) for i in range(1, len(ACTIONS) + 1)]:
                    ACTIONS[int(pick) - 1][2]()
                else:
                    print("没有这个选项。")
    except (KeyboardInterrupt, EOFError):
        print("\n已停止，已整理好的内容都保留着。")


if __name__ == "__main__":
    main()
