# Third-party software

paperflow does not include or vendor any of these. It calls them as separate programs or reads
their public APIs.

| Project | Licence | How paperflow uses it |
|---|---|---|
| [Claude Code](https://docs.claude.com/en/docs/claude-code) | Anthropic terms | runs `claude -p` |
| [DeepPaperNote](https://github.com/917Dhj/DeepPaperNote) | MIT | Claude Code skill invoked through `claude -p` |
| [pdf2zh-next / PDFMathTranslate-next](https://github.com/PDFMathTranslate/PDFMathTranslate-next) | AGPL-3.0 | separate command-line program, installed by the user |
| [zotero-mcp](https://github.com/54yyyu/zotero-mcp) | MIT | its `zotero-cli` command adds arXiv papers |
| [fastembed](https://github.com/qdrant/fastembed) | Apache-2.0 | optional Python dependency for similarity ranking |
| [OpenCC (opencc-python-reimplemented)](https://github.com/yichen0831/opencc-python) | Apache-2.0 | optional Simplified → Traditional Chinese |
| [zotero-arxiv-daily](https://github.com/TideDra/zotero-arxiv-daily) | AGPL-3.0 | idea only (recency-weighted similarity ranking); no code copied |
| Hugging Face Daily Papers API, arXiv API, Telegram Bot API | service terms | HTTP requests |
