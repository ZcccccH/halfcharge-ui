# HalfCharge UI · 半格电 UI

给 AI 编程助手用的界面设计 Skill。先把同一个任务做成三版能点的界面，亲自试过再选方向。定稿后用一份语义配色连接 Web、SwiftUI 和 Jetpack Compose。

## 试用

复制 `halfcharge-ui/` 到宿主的 Skill 目录，在新对话里说「用 HalfCharge UI 给这个 App 做三版可操作小样，我来挑」。

想先看效果，可在 [Release](https://github.com/ZcccccH/halfcharge-ui/releases/latest) 下载「一盏茶」对比页，双击 HTML 离线体验。也可以用 Python 3 在本地生成。

```sh
python3 halfcharge-ui/tools/compare.py examples/tea/ideas.json tea-compare.html
python3 halfcharge-ui/tools/colors.py examples/tea/tokens.json tea-colors
```

三个小样共用同一组茶和计时规则。打开详情可以单独完整预览，选择方向后可以下载选择记录交给 Agent。示例里可切换到 5 秒试跑，方便检查完成状态。

- [Skill 入口](halfcharge-ui/SKILL.md)
- [跨端实现指南](halfcharge-ui/guides/implementation.md)
- [案例设计说明](examples/tea/DESIGN.md)

代码和示例按 [MIT 许可证](LICENSE) 发布。
