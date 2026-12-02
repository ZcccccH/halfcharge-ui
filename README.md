# HalfCharge UI · 半格电 UI

独立开源的 AI 界面设计与工程落地 Skill。不靠静态效果图画饼——先把同一个真实任务做成三版能点的小样，亲自试过再选方向；定稿后用一份完整的跨端 Design Tokens 连接 Web、TypeScript、SwiftUI 和 Jetpack Compose，并内置存量改版、六维界面评审与多视口明暗自动截图验收。

所有脚本仅依赖 **Python 3 标准库**（自动截图直接通过 CDP 调用本机 Chrome / Chromium / Edge，零 npm / pip 依赖）。

## 核心能力

1. **三版可操作并排小样 (`tools/compare.py`)**：把多个独立 HTML 原型打包成单文件离线对比页，在支持本地存储的浏览器里按版本保留操作记录，支持放大预览并导出选择记录。
2. **完整跨端 Design Tokens (`tools/colors.py`)**：内置 WCAG 4.5:1 对比度强制校验，从一份 `tokens.json`（明暗语义色 + 间距 + 圆角 + 字阶 + 动效）一次生成 `halfcharge.css`、`halfcharge-tokens.ts`、`HalfChargeColors.swift` 与 `HalfChargeColors.kt`。
3. **自动多视口截图验收 (`tools/capture.py`)**：支持桌面（1440×900）、手机（390×844）和三版彩色、灰度及详情对比截图。已启用深色主题的页面可额外截图。
4. **存量改版与六维评审指南**：包含 [存量改版指南](halfcharge-ui/guides/redesign.md) 和 [最终离线对比页验收](halfcharge-ui/guides/review.md#最终离线对比页验收)。最后一次 CSS 修改后，直接打开最终 HTML 逐版验证边距、滚动末尾和底部按钮。

## 快速试用

复制 `halfcharge-ui/` 到你的 Agent Skill 目录，在新对话里说：
- 新产品探索：「用 HalfCharge UI 给这个 App 做三版可操作小样，我来挑」
- 存量改版：「用 HalfCharge UI 先做现状 vs 改版对比，再分阶段重构这个页面」
- 界面评审：「用 HalfCharge UI 截桌面/手机明暗图并按清单评审这个页面」

可从 [最新 Release](https://github.com/ZcccccH/halfcharge-ui/releases/latest) 下载「一盏茶」离线对比页，或用仓库示例运行工具：

```sh
# 1. 生成三版可操作并排对比页
python3 halfcharge-ui/tools/compare.py examples/tea/ideas.json tea-compare.html

# 2. 校验对比度并生成 Web / TS / SwiftUI / Compose 完整跨端 Tokens
python3 halfcharge-ui/tools/colors.py examples/tea/tokens.json tea-tokens

# 3. 自动截取桌面/手机 × 明暗四张验收截图与总览页
python3 halfcharge-ui/tools/capture.py examples/tea/candidates/tea-ticket.html tea-shots --themes light,dark
```

## 文档导航

- [Skill 入口](halfcharge-ui/SKILL.md)
- [跨端实现与 Tokens 指南](halfcharge-ui/guides/implementation.md)
- [存量项目改版指南](halfcharge-ui/guides/redesign.md)
- [界面与交互评审清单](halfcharge-ui/guides/review.md)
- [「一盏茶」案例设计说明](examples/tea/DESIGN.md)

## 开源协议

全部代码、指南与示例均为独立创作，按 [MIT 许可证](LICENSE) 发布。
