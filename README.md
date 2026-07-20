# download-wechat-channels

An agent skill for installing and operating [ltaoo/wx_channels_download](https://github.com/ltaoo/wx_channels_download) to save WeChat Channels videos you are authorized to download.

The skill wraps the upstream release instead of vendoring or redistributing it. It verifies release checksums, supports direct URL/key downloads, and requires explicit consent before starting the certificate-installing, system-proxy workflow.

## Install the skill

Copy or symlink `skills/download-wechat-channels` into your agent's skills directory, then invoke `$download-wechat-channels`.

## License

The skill and wrapper are MIT licensed. The downloaded upstream program has its own MIT + Commons Clause license, including a prohibition on selling the software.
