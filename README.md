# 神说 · 河湾之月 0.5.1

从四位初民开始的单机像素沙盒。你可以改变地貌、回应祈祷、干涉感情，再化身为旅人，听当事人讲述他们的经历。

[下载 Windows 版](https://github.com/softglass06/mygod-box/raw/refs/heads/main/dist/神说沙盒.exe)

双击「神说沙盒.exe」后会打开本地网页。已有世界会自动继续。重复启动会尝试打开同一世界。退出时请用设置里的「保存并退出游戏」，只关浏览器可能让模拟留在后台。

## 第一次试玩

1. 选择「超脱」和「神爱世人」。四位初民依次为 a（木匠）、b（草医）、c（猎人）、d（抄书人），可以改名。a 和 b 是伴侣，c 暗恋 b。
2. 到第 9 日，若条件仍满足，c 会求缘。括号里的「（c祈祷让b爱上c）」标明求愿者、对象和方向。可以输入「让b爱上c」，也可点 × 跳过。祈祷栏可以开启持续静默。
3. 用 1× 观察居民的反应。点击人物查看关系和生平，关注后可听心语。新的扭曲会替换旧影响，点击「归还本心」可解除。
4. 地图滚轮缩放，拖动平移。点空地育林，打开「神迹」查看林地约定。改地或降灾当天可撤回最近一次施法。之后只能修复持续影响。
5. 选择「降临」创建化身或附身。用 WASD 移动，按 E 交谈。读史与交谈暂停时间，点倍率继续。

## 存档与 AI

Windows 版保存在 `%LOCALAPPDATA%\ShenShuoSandbox04`。旧版首次升级会保留 world.before-0.5.1.json。原始默认姓名会按人物编号换成 a、b、c、d，自定义名字及冲突名字保留。

AI 可选。启用后，相关人物记忆、对话与神谕会发送至配置的兼容接口。密钥以明文保存在本机 config.json。请勿分享配置和存档。设置里可测试连接，会产生一次简短请求。

## 开发与测试

开发版使用 Python 标准库，默认存档在 data04。先退出 EXE，再运行以下命令。

```powershell
python -X utf8 server.py
python -X utf8 -m unittest discover
```

打包需要 PyInstaller，浏览器测试需要 Playwright 与 Edge。

```powershell
python -X utf8 package.py
python -X utf8 check_exe.py
python -X utf8 check_ui.py
python -X utf8 check_visit.py
python -X utf8 check_moon.py
```
