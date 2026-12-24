# 学习通复习助手

把课程资料整理成一个只在你电脑上的复习网站：提纲搜索、刷题、错题本、记忆卡片、考试倒计时和进度。

## 使用（Windows）

1. 安装 [Python 3.10 或更高版本](https://www.python.org/downloads/)，安装时勾选 “Add python.exe to PATH”。
2. 双击 `start.bat`。第一次会自动安装依赖。
3. 选 1 抓取。程序会打开 Edge（或 Chrome），你自己登录学习通，再回到黑色窗口按回车并选课。
4. 选 2 用 Claude 整理，再选 3 打开网站。不整理也能直接选 3，这时有原文、搜索和抓到的作业题。

也可以手动导入：在 `data\manual` 里按课程名建文件夹，放入课件，例如 `data\manual\利息理论\第1章.pdf`。
支持 PDF、PPTX、DOCX、TXT、MD。旧版 `.ppt`、`.doc` 请先另存为新格式。

## 抓取范围

- 会抓：章节正文、课件文档、资料区文件、标为已完成或已批阅的作业和章节测验。
- 不抓：视频、考试、未完成或待批阅的作业。程序不会提交任何内容，也不刷进度。
- 只能抓到你的账号本来就能看的内容。遇到验证码时由你自己在浏览器里完成。
- 请求之间会停顿 1–2 秒，课多时会比较慢。下载过的文件不会重复下载。
- 自动抓取可能不符合学习通的用户协议，也可能触发平台的访问限制，请自行判断，不要频繁运行。
- 学习通改版后可能识别不到内容。程序会把当时的页面存到 `data\debug`，可据此修改 `xxt/parse.py`。这些页面可能含有姓名等个人信息，发给别人前请先检查。

## Claude API

- 需要 [Claude Console](https://platform.claude.com/) 账号，和 claude.ai 的账号分开，按用量付费。部分地区不提供服务，请先确认你所在的地区可用。
- 登录：`ant auth login`（[ant 命令行工具](https://platform.claude.com/docs/en/cli-sdks-libraries/cli/quickstart)），或设置环境变量 `ANTHROPIC_API_KEY`，或在程序提示时粘贴 key（不会保存）。
- 每次都会先估价并询问预算。预算在每段开始前检查，所以最后一段可能略微超出。
- 整理时，课件内容会发送给 Anthropic。整理过且没有改动的章节不会重复收费。
- 默认模型是 `claude-opus-5-6`，可用环境变量 `XXT_MODEL` 更换，例如 `claude-sonnet-5-6` 单价是一半。
- AI 整理的内容可能有错，重要结论请对照原文。

## 数据

所有资料都在 `data/` 里，已被 git 忽略。课件通常有版权，请只供自己复习，不要把 `data/` 上传或公开。`data/browser` 里有学习通的登录状态，不要发给别人。学习记录存在浏览器里，换电脑或清理浏览器前，请在“进度”页导出。

## 开发

`pip install -r requirements.txt pytest`，然后运行 `python -m pytest`。
