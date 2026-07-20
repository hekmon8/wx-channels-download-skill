# Upstream notes

- Project: <https://github.com/ltaoo/wx_channels_download>
- Default binary: `wx_video_download`
- Supported release targets: macOS, Windows, and Linux on the architectures published in GitHub Releases.
- Interactive mode starts a local API (default `127.0.0.1:2022`) and interception proxy (default `127.0.0.1:2023`). It injects download controls into the desktop WeChat Channels UI.
- Direct mode is `wx_video_download download --url URL [--key NUMBER] [--filename NAME]` and writes to the user's Downloads directory.
- Long videos should use direct mode once the injected UI has exposed the generated command.
- System proxy, VPN, Clash, Surge, and TUN configurations can conflict. Stop and inspect upstream proxy documentation rather than changing unrelated network tools.
- The upstream license is MIT with Commons Clause and prohibits selling the software. This skill's MIT license does not replace or relax the upstream license.
- Never commit or disclose captured media URLs, tokens, cookies, decryption keys, root certificates, or logs.
