# agy 1.5.18 · macOS Apple Silicon

Antigravity CLI 的原始可执行文件，以及从实际使用环境整理出的可选 Manager 兼容启动器。

**[下载最新安装包](https://github.com/OceanCT/agy/releases/latest)** · [直接下载安装包](https://github.com/OceanCT/agy/releases/download/v1.5.18-oceanct.1/agy-1.5.18-oceanct.1-macos-arm64.tar.gz)

仅适用于 **Apple Silicon Mac（M1/M2/M3/M4 等 arm64）**。原生 CLI 版本为 **1.5.18**，打包版本为 **1.5.18-oceanct.1**。2026-11-28 查询官方 darwin_arm64 更新清单时，版本也是 1.5.18；来源与校验值见 [upstream.json](upstream.json)。这是非官方分发包，原生程序未经修改。

## 安装

需要 Python 3.11 或更新版本。默认安装 Manager 兼容层所需的 Python 依赖，安装时需要联网。浏览器功能另外需要 Node.js/npm 和 Chrome。

```bash
curl -fLO https://github.com/OceanCT/agy/releases/download/v1.5.18-oceanct.1/agy-1.5.18-oceanct.1-macos-arm64.tar.gz
curl -fLO https://github.com/OceanCT/agy/releases/download/v1.5.18-oceanct.1/SHA256SUMS
shasum -a 256 -c SHA256SUMS
tar -xzf agy-1.5.18-oceanct.1-macos-arm64.tar.gz
cd agy-1.5.18-oceanct.1-macos-arm64
python3 install.py
export PATH="$HOME/.local/bin:$PATH"
agy --version
```

安装位置为 `~/.local/share/agy/1.5.18-oceanct.1`，命令入口为 `~/.local/bin/agy`。已有同名命令时，安装器会停止；确认需要替换后运行 `python3 install.py --force`，旧入口会保存为 `agy.before-时间戳`。安装目录已经存在时，使用新的 `--prefix`，避免覆盖旧版本。

只需要原生登录或直接 Gemini API 时，可以用 `python3 install.py --native-only` 跳过兼容层依赖。原始程序位于包内 `bin/agy-native`，也能直接运行。GitHub 自动生成的 Source code 压缩包不含该二进制，请下载上面的命名安装包。

## 连接自己的 Manager

本包不包含账号、API 密钥、登录状态或 Manager 服务。先安装并启动自己的 [Antigravity-Manager](https://github.com/lbjlaq/Antigravity-Manager)，完成账号和 API 配置，确认所选模型可用。

```bash
mkdir -p ~/.config/agy
cp config.example.json ~/.config/agy/config.json
chmod 700 ~/.config/agy
python3 - <<'PY'
from getpass import getpass
from pathlib import Path
p = Path.home() / '.config/agy/manager-api-key'
p.touch(mode=0o600, exist_ok=True)
p.chmod(0o600)
p.write_text(getpass('输入你自己的 Manager API key: ').strip() + '\n')
PY
```

编辑 `~/.config/agy/config.json`：

```json
{
  "mode": "manager",
  "base_url": "http://127.0.0.1:8045",
  "api_key_file": "manager-api-key",
  "model": "Gemini 4 Neon (High)",
  "helper_model": "gemini-3.5-flash-lite"
}
```

`base_url` 填你的服务根地址，不加 `/v1` 或 `/v1beta`。示例端口为 Manager 常用的 8045；请以自己的配置为准。`model` 和 `helper_model` 必须是后端实际支持的模型。`api_key_file` 相对路径以配置文件所在目录为基准，也可以填写绝对路径。省略该字段时读取 `GEMINI_API_KEY` 环境变量。

```bash
agy -p '只回复 AGY_OK'
agy
agy -c
```

启动器为每个 agy 会话创建独立的本地兼容监听器，正常退出时一并结束。Manager 需要自行启动。配置只对本次 agy 进程生效，不修改原生 settings.json。也可用 `AGY_CONFIG_FILE=/path/to/config.json agy` 选择其他配置。

## 其他连接方式

没有配置文件时使用原生登录流程；也可以把配置设为 `{"mode":"native"}`。原生登录仍受官方账号、地区及服务资格要求限制。

直接 Gemini API 可使用以下配置，并提供自己的 API key：

```json
{
  "mode": "gemini",
  "base_url": "https://generativelanguage.googleapis.com",
  "api_key_file": "gemini-api-key"
}
```

按自己的 API 权限选用模型；该模式不经过 Manager 兼容层。

## 包含的兼容修复

- Manager 模式将旧辅助模型 `gemini-3.1-flash-lite[-preview]` 映射到配置中的 `helper_model`。
- 从流式响应重建普通响应，保留搜索来源、URL 元数据、工具调用、签名和多模态内容，跳过无内容的空文本首段。
- `/browser` 默认使用独立临时 Chrome，固定 `chrome-devtools-mcp@1.14.0`，避免依赖日常 Chrome 的远程调试状态。首次启动需要下载 npm 包。

需要连接自己的 Chrome 登录状态时，按[官方浏览器说明](https://antigravity.google/docs/commands/browser)开启远程调试，然后运行 `AGY_BROWSER_MODE=existing agy`。

工具审批使用原生行为。需要自动批准时，由使用者显式传入原生参数 `--dangerously-skip-permissions`。启动器关闭原生自动更新，以保持这个包与记录的校验值一致；直接运行 `bin/agy-native` 时不应用启动器设置。

## 验证与维护

实际验证范围与限制见 [docs/VALIDATION.md](docs/VALIDATION.md)。源码只包含启动器、兼容层及测试；原生二进制放在 Releases，归属与上游链接见 [THIRD_PARTY.md](THIRD_PARTY.md)。

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
PYTHONPATH=lib .venv/bin/python -m unittest discover -s tests -v
```

重新构建相同发布包可运行 `python3 build_release.py`；脚本下载 `upstream.json` 中固定的官方归档，验证 SHA512 和原生程序 SHA256，再把明确列出的公开文件打包到 `dist/`。也可用 `--upstream-archive /path/to/cli_mac_arm64.tar.gz` 复用下载。
