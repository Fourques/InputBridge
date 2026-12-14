# 工作台设计

主界面依次展示屏幕图和键鼠控制、已配对设备及文件同步。排列和启用都在图上方，设备操作贴近设备列表。屏幕图与设备列表共享选择状态，连线表示可跨屏的边缘。

## 参考与取舍

- 借鉴各系统排列显示器的直接操作。拽动屏幕修改布局，摆放到已有位置时交换，拖动结束后可以继续调整。应用和取消都在同一页。方向键和「移动」菜单也可完成排列。[macOS 显示器设置](https://support.apple.com/guide/mac-help/mh40768/mac) · [GNOME 显示器排列](https://help.gnome.org/gnome-help/display-dual-monitors.html.en) · [Windows 显示器排列](https://support.microsoft.com/en-gb/windows/hardware/display-graphics/how-to-use-multiple-monitors-in-windows)
- 把可交互的屏幕图放在视觉中心，字号和对齐表达信息层次。白底、黑字和灰色分隔线组成主界面，红色标记主要动作及拖放目标。[Frontend Design](https://github.com/anthropics/skills/blob/main/skills/frontend-design/SKILL.md) · [Less Is More UI](https://github.com/Mendiak/less-is-more-ui/blob/main/SKILL.md)
- 首次启动只显示本机和一个添加动作。网格、移动和应用控件只在排列时显示，布局有更改并通过校验后才启用应用按钮。[Baseline UI](https://github.com/ibelick/skills/blob/main/skills/baseline-ui/SKILL.md)
- 设备名随窗口宽度截断，工具提示和辅助功能保留完整名称。屏幕移动同时提供拖放、方向键和菜单，图标菜单有可读名称。[Vercel Web Interface Guidelines](https://vercel.com/design/guidelines)
- 文件进度只在传输时出现。松手后可从拖放明细查看每项的落盘和原件状态。进度窗口继续保持被动，适合挂在后台。[GNOME Warp](https://apps.gnome.org/Warp/)

Fable、Carbon 和 Astra 分别研究了界面参考并交叉复核。三方最后都支持以屏幕图为主、保持同页操作和显式应用。对窗口宽度、是否实时应用和连接指示的初稿有分歧。最终选择可调整窗口、先编辑后应用、按文件通道和原生键鼠分别显示真实状态。
