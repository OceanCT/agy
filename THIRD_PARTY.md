# Third-party components

This repository is an unofficial packaging and compatibility project. It is not affiliated with or endorsed by Google.

- **Antigravity CLI 1.5.18**: the release contains the unmodified macOS arm64 executable downloaded from Google's public distribution endpoint. Google and the respective upstream authors retain their rights. No license to the original binary is granted by this repository. Refer to [Antigravity](https://antigravity.google/) and its [official documentation](https://antigravity.google/docs/getting-started?tab=cli) for the applicable terms and service requirements. Exact download URL and checksums are recorded in `upstream.json`.
- **Antigravity-Manager** is an optional, separately installed upstream service: https://github.com/lbjlaq/Antigravity-Manager . No Manager binary, account database, or credentials are included.
- **Chrome DevTools MCP** is downloaded by npm when browser support is used: https://github.com/ChromeDevTools/chrome-devtools-mcp . Version 1.14.0 is selected by the compatibility launcher. It is not embedded in the release archive.
- Python dependencies are installed from their published distributions by pip: FastAPI, HTTPX and Uvicorn, with their dependencies. Their original licenses apply.

The added launcher and compatibility source may be used, copied, modified, and redistributed with this notice. It is provided as is, without warranty. This permission covers only the added source, not third-party binaries, trademarks, services, or dependencies.
