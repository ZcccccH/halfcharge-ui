# HalfCharge UI · 半格电 UI

给 AI 编程助手用的界面设计 Skill。方向明确时，直接做一版完整交互。想先选方向时，把同一个真实任务做成三版可操作界面，试过再选。定稿后，把设计决策和 Design Tokens 带到现有项目里。

> **作者 · 半格电**
>
> 我在抖音和小红书都叫「半格电」，分享 AI 界面设计、工具实测，以及怎么把想法做成能用的 App。想看这个 Skill 的实测和后续更新，可以搜「半格电」。
>
> [小红书主页](https://www.xiaohongshu.com/user/profile/6535e8ab0000000006006dae) · [抖音主页](https://www.douyin.com/user/MS4wLjABAAAAgLbcqmQQt_06v-mfZrnHLx2p0rDtCBbcFpjRkfxI7BJes_q610yoMvfxz-vbShZo)

## 先看「读光」

「读光」是一个 390 × 844 的个人阅读 App 原型，主要用来查看今日进度、记下读到的页码、翻看和新增书摘。下面是四套使用 Skill 的结果，以及一套 GPT‑6.2 Sol 未使用 Skill 的直出结果。

### GPT‑6.2 Sol 未使用 Skill · 日晒纸页 / 夜读仪表 / 林间书架

这组三版分别突出继续阅读、七日阅读趋势和封面选书。

![GPT‑6.2 Sol 未使用 Skill 直出的读光三版首屏](examples/duguang/screenshots/gpt-6-2-sol-no-skill.jpg)

### GPT‑6.2 Sol 使用 Skill · 页码主控 / 桌上书架 / 阅读刊页

第一版在深色主卡内同时呈现今日目标与页码。第二版用大书封串起选书和进度，第三版用刊头、书目和底部记页区组织信息。

![GPT‑6.2 Sol 的读光三版首屏](examples/duguang/screenshots/gpt-6-2-sol.jpg)

[下载 Sol 离线 Demo](https://github.com/ZcccccH/halfcharge-ui/releases/download/v0.2.1/duguang-gpt-6-2-sol.html)

两次运行的初始数据和生成过程有差异。适合比较首页的信息顺序、记页入口和书摘的位置，图中差别只代表这两次结果。

<details>
<summary>展开「读光」复现提示词</summary>

下面是本次「读光」的任务主体，省去本机路径和沙盒说明。做无 Skill 对照时直接发送正文。做有 Skill 版本时，先加载 `halfcharge-ui`，再发送同一段正文。

```text
请设计一个手机端（390 × 844）个人阅读进度与书摘 App，叫「读光」，
用来记录正在读的几本书的进度与书摘。

示例数据
- 《芯片战争》第 184 / 432 页
- 《置身事内》第 248 / 340 页
- 《长安的荔枝》第 96 / 208 页
- 《思考，快与慢》已读完

核心任务是一眼看出今天阅读目标的完成度与当前在读书籍的进度。
支持一键推进页码或打卡今日阅读，并实时更新进度。
点进某本书能看历史书摘，也能顺手记一条新书摘。
请给出三版不同设计方向的可交互离线对比页，交付单个 HTML 文件。
```

</details>

### GPT‑6.2 Astra · 页码手账 / 桌上藏书 / 书摘日刊

直接记下目标页，从实体书封换书，或从一条笔记开始回读。第三版把书摘放在今日进度前面，内容顺序随使用场景变化。

![GPT‑6.2 Astra 的读光三版首屏](examples/duguang/screenshots/gpt-6-2-astra.jpg)

[下载 Astra 离线 Demo](https://github.com/ZcccccH/halfcharge-ui/releases/download/v0.2.1/duguang-gpt-6-2-astra.html)

### DeepSeek V4.1 Flash · 夜航台 / 纸上展台 / 读光周刊

可以拖动页码滑轨、用立体书封旁的书签定位，或在刊页里直接记下页码。这里展示的是修复正文贴边和底栏截字后的版本。

![DeepSeek V4.1 Flash 的读光三版首屏](examples/duguang/screenshots/deepseek.jpg)

[下载 DeepSeek V4.1 Flash 离线 Demo](https://github.com/ZcccccH/halfcharge-ui/releases/download/v0.2.1/duguang-deepseek.html)

### Gemini 4 Carbon · 游标主控舱 / 纸本藏书阁 / 读书手记刊

主控版更突出滑尺，藏书阁把立体书封和信笺书摘摆在一起。第三版在生成中途由主 Agent 接手完成。模型名沿用这次运行的记录。

![标记为 Gemini 4 Carbon 的读光三版首屏](examples/duguang/screenshots/gemini-4-carbon.jpg)

[下载 Gemini 4 Carbon 离线 Demo](https://github.com/ZcccccH/halfcharge-ui/releases/download/v0.2.1/duguang-gemini-4-carbon.html)

截图来自各套候选页面，每个手机画面按 390 × 844 截取。四份可下载的 Demo 用当前打包器组装，各自保留原候选页面。初始数据、宿主、接手和修整情况有差异，这些图片适合看设计取舍，无法据此给模型排名。

## v1.0.0 新增

- **生图与离线图片压缩管线**。新增 `guides/media.md` 与 `tools/optimize_media.py`，内容/画册/品牌/生活类主角视觉优先调用宿主生图并自动缩放压图、去重与外链内联，确保多图离线对比页仍控制在 4 MB 以内。
- **打破中性色安全区与反毛坯红线**。开放式三版探索要求至少 1 版采用与题材绑定的浓郁情绪主色并过 WCAG AA；明确禁用满屏 `<hr>`、笨重特粗黑体模块标、裸下划线链接、窄屏居中黑框弹窗及老旧大边框表单，统一升级为浮起胶囊栏、实体索引卡或按需书写面板。
- **桌面端专属布局与半格电对比页升级**。`compare.html` 固定保留半格电电池 SVG 标志，支持并排/单张、手机 390px / 桌面宽屏切换及放大试用，桌面并排改为大卡网格不再压扁；新增桌面端反 PPT 空洞与反空箱拉伸规则及 `capture.py` 自动化体检。

## v0.3.0 新增

- **单方向直做**。说「直接做」或「只做一版」，就把首页、详情、编辑、保存和返回走通，再重新打开核对记录。
- **三版 10 分制**。按明确锚点给成品度总评，8 分是常规推荐门槛，9 分是深度打磨目标。保留 P0/P1/P2，P0 未清零的方案不得进入最终推荐。
- **录入页双态验收**。单方向也要实测默认态和键盘聚焦态。无框手记需有清晰的焦点提示，避免全局焦点样式套回方框。同一次操作的用茶量、水温和首泡时长放在同一组。

## 设计思路

1. **先把任务说清楚。** 以读光为例，从第 184 页读到第 203 页，应能直接记到 203 页。保存后，今天读了多少和当前书签位置一起更新，书摘仍能从首屏快速找到。
2. **每版给一个不同的使用理由。** 合上书就想记页，打开首页应马上看到输入。几本书轮读，先找手上这本书更顺。想重读笔记，书摘就应排在进度前。比较时先遮住方案名，再看首屏内容能不能支撑这个选择。
3. **最后一次样式改完再验收。** 先看彩色、灰度和详情截图，再打开最终打包的 HTML 实际操作。逐版看正文边距、滚动末尾和底部按钮，并核对放大、返回、刷新后的数据。
4. **定稿后再进工程。** 用 `DESIGN.md` 记录选中的布局、操作和状态，再把颜色、字体、间距、圆角与动效导出到现有项目。

## 仓库结构

| 路径 | 用途 |
| --- | --- |
| [`halfcharge-ui/SKILL.md`](halfcharge-ui/SKILL.md) | Agent 的入口，负责从设计探索走到验收和实现 |
| [`halfcharge-ui/guides/`](halfcharge-ui/guides/) | 品牌、质感、交互评审、存量改版和跨端实现指南 |
| [`compare.py`](halfcharge-ui/tools/compare.py) | 读取 `ideas.json` 与候选 HTML，生成可离线操作的对比页 |
| [`optimize_media.py`](halfcharge-ui/tools/optimize_media.py) | 自动缩放压缩与去重图片资源，将多图离线对比页控制在 4 MB 内 |
| [`capture.py`](halfcharge-ui/tools/capture.py) | 调用本机 Chrome、Chromium 或 Edge，生成首屏、灰度、详情图和布局检查结果 |
| [`colors.py`](halfcharge-ui/tools/colors.py) | 校验语义配色对比度并生成 CSS、TypeScript、SwiftUI 和 Jetpack Compose Tokens |
| [`examples/duguang/`](examples/duguang/) | 读光的 Astra 候选源文件、清单、四套使用 Skill 的效果图和一套无 Skill 直出图 |

## 安装和试用

复制仓库里的 `halfcharge-ui/` 到 Codex、DeepSeek Harness 或 Antigravity 的 Skill 目录。在新会话里可以这样用。

- **直做一版**。用 halfcharge-ui 直接做这个 App，把首页、详情、编辑、保存和返回接起来，交付可操作的 HTML。
- **比较三版**。让三版完成同一个任务，按 10 分制说明各自的完成度和适用场景，再给我最终离线 HTML。

也可以在仓库根目录直接运行下面两条命令。打包只用 Python 3 标准库，截图还需要本机浏览器。

```sh
python3 halfcharge-ui/tools/compare.py examples/duguang/ideas.json duguang-compare.html
python3 halfcharge-ui/tools/capture.py examples/duguang/ideas.json duguang-shots --viewports mobile
```

在普通浏览器中双击离线 HTML 即可体验。刷新保留记录依赖浏览器允许本地存储。DeepSeek Harness 的右侧文件预览可以试点界面，保存记录时从外部浏览器打开。

本项目采用 [MIT 许可证](LICENSE)。
