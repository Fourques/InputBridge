# Security and privacy · 安全与隐私

Use InputBridge only with computers you trust. **A paired computer may receive a copied file or image before you paste it.** File sharing and input sharing have separate switches. The input core can also synchronize text. Turn off both channels or quit the app to stop all sharing.

请只与可信设备配对。文件共享开启后，直接配对的设备可能在粘贴前就收到文件或图片。关闭「文件共享」后，键鼠核心仍可能同步文字。需要停止全部共享时，请关闭两个开关或退出应用。

## Local data

| Launch method | Default profile |
| --- | --- |
| Source checkout | `local/profile` |
| macOS app | `~/Library/Application Support/InputBridge` |
| Packaged Linux launcher | `${XDG_DATA_HOME:-$HOME/.local/share}/inputbridge` |

Keep the entire profile private. It contains identity keys, pairing credentials, settings, diagnostic data and received files. A different `--profile` changes that location. Invitations are single-use secrets valid for ten minutes. Share them privately. Remove devices that you no longer trust.

The file service listens on all IPv4 interfaces, by default TCP 24820. The input controller uses TCP 24830. Restrict access to intended peers on a private network. Do not forward these ports to the internet. File transfers use paired TLS certificate fingerprints. Local cache files rely on OS account and disk protections.

The desktop app periodically checks registered, completed cache entries. Eligible entries expire after seven days or under a 4 GiB soft budget after the first 24 hours. Clipboard references, unresolved receipts and modified or untracked files can keep usage above that target. Paste files you want to keep into a permanent folder.

## Report privately

When private reporting is available, use [GitHub Security](https://github.com/Fourques/InputBridge/security) → **Report a vulnerability**. Otherwise open a minimal issue requesting a private contact route. Omit exploit details and personal information. Include the affected version and platform in your private report. Do not upload private keys, invitations, full logs or personal files.

请通过仓库的安全页面私下报告漏洞。如果没有私密报告入口，请仅在议题中请求私密联系方式，勿公开漏洞细节、邀请、日志或个人资料。
