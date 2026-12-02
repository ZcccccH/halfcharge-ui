# 从选定小样到项目

在 `DESIGN.md` 写明代表场景、用户动作、需要立即反馈的状态以及选中方向的理由。记录布局和组件共识，并注明键盘、无障碍字号、错误与空态怎样处理。实现过程中回到同一组内容对照。

## 语义配色

在项目里建立 `tokens.json`，包含 `light`、`dark` 两个对象。每个对象写入以下六个 #RRGGBB 色值。

| 角色 | 用途 |
| --- | --- |
| `background` | 页面背景 |
| `foreground` | 正文 |
| `surface` | 内容容器背景 |
| `surfaceText` | 内容容器正文 |
| `accent` | 主操作背景 |
| `accentText` | 主操作文字 |

运行 `python3 tools/colors.py <tokens.json> <输出目录>`。工具以 WCAG 的相对亮度算法检查三组文字与背景，在两个主题下都达到 4.5:1 后输出以下文件。

- **Web**。加载 `halfcharge.css`，用 `var(--hc-background)` 等变量。默认跟随系统主题，手动切换时在根元素设置 `data-theme="light"` 或 `data-theme="dark"`。
- **SwiftUI（iOS）**。将 `HalfChargeColors.swift` 加入 App target，按语义引用 `HalfChargeColors.background` 等角色，系统切换明暗时会更新。
- **Jetpack Compose**。把 `HalfChargeColors.kt` 纳入 app module，命令可用 `--android-package` 指定已有包名。用 `isSystemInDarkTheme()` 或项目当前主题状态选择 `HalfChargeColors.dark` 或 `HalfChargeColors.light`。

## 原生核对

以茶计时为例，先对照空闲、冲泡中和完成三种截图，再走一遍开始、切后台、回来查看、重置。计时以真实截止时刻推导剩余值，状态文字在按钮旁反馈。检查大字号时按钮是否还能操作，并按平台的返回和焦点行为核对。Android 在连接真机后验收。
