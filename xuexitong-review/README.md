# 学习通复习助手

把课程资料整理成一个只在你电脑上的复习网站：提纲搜索、刷题、错题本、记忆卡片、考试倒计时和进度。

> 目前需要先从学习通手动下载课件。自动抓取还没有加入。

## 使用（Windows）

1. 安装 [Python 3.10 或更高版本](https://www.python.org/downloads/)，安装时勾选 “Add python.exe to PATH”。
2. 双击 `start.bat`。第一次会自动安装依赖。
3. 在 `data\manual` 里按课程名建文件夹，放入课件，例如 `data\manual\利息理论\第1章.pdf`。
4. 选 1 用 Claude 整理，再选 2 打开网站。不整理也能直接选 2，这时只有原文和搜索。

支持 PDF、PPTX、DOCX、TXT、MD。旧版 `.ppt`、`.doc` 请先另存为新格式。

## Claude API

- 需要 [Claude Console](https://platform.claude.com/) 账号，和 claude.ai 的账号分开，按用量付费。部分地区不提供服务，请先确认你所在的地区可用。
- 登录：`ant auth login`（[ant 命令行工具](https://platform.claude.com/docs/en/cli-sdks-libraries/cli/quickstart)），或设置环境变量 `ANTHROPIC_API_KEY`，或在程序提示时粘贴 key（不会保存）。
- 每次都会先估价并询问预算。预算在每段开始前检查，所以最后一段可能略微超出。
- 整理时，课件内容会发送给 Anthropic。整理过且没有改动的章节不会重复收费。
- 默认模型是 `claude-opus-5-6`，可用环境变量 `XXT_MODEL` 更换，例如 `claude-sonnet-5-6` 单价是一半。
- AI 整理的内容可能有错，重要结论请对照原文。

## 数据

所有资料都在 `data/` 里，已被 git 忽略。课件通常有版权，请只供自己复习，不要把 `data/` 上传或公开。学习记录存在浏览器里，换电脑或清理浏览器前，请在“进度”页导出。

## 开发

`pip install -r requirements.txt pytest`，然后运行 `python -m pytest`。
