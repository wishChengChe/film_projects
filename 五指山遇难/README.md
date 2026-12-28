# 本作品的制作入口

打开本目录作为独立 Codex 项目，首条消息可以写「请读取作品规则、记忆和当前状态，复述我的创意，再和我讨论第一场戏。先不生成素材。」不同对话通过 memory/ 交接，不依赖完整历史。不要在两个对话里同时改同一集。当前工具快照见 studio.lock.json，专属要求写 PROJECT.md。目录名与 project.json 的 name 保持一致。

## 本地命令

默认第一集。python3 film.py -e S01E01 inspect 只读检查，status 刷新看板和进度。feedback 加一句反馈只写本作品。doctor 查询本机工具。新集用 -e S01E02 new 加创意原文。制作文件位于 episodes/对应集号。

status 每行末尾为该阶段版本号。看完对应文件，再把下方 VERSION 换成完整版本号。版本不符、上游未通过时无法登记。
```sh
python3 film.py -e S01E01 review story VERSION 通过 '已核对结尾与人物动机'
```
退回用「退回」替换「通过」，写明问题。逐阶段签核顺序为 story → design → shots → assets → clips → final。final 表示合成输入可用，成片仍需实际观看。

| 子命令 | 条件 | 结果 |
|---|---|---|
| preview | assets 通过，混音表有效 | previews/时间/animatic.mp4 |
| package | assets 通过 | packages/时间/tasks.json，本地即梦任务清单 |
| assemble | final 通过 | exports/时间/film.mp4、timeline.json，有字幕时另存 zh.srt |

## 本地合成约定

storyboard.json 的数组顺序就是剪辑顺序。镜号如 SH001，seconds 建议整数，refs 填 images 内的文件名，第一张用于静帧预演。每镜一句 subtitle 允许空字符串。视频文件名为 clips/SH001.mp4，长于计划时从开头裁切，太短会停止。使用本地可信媒体，建议先把有效段裁好。

固定输出 1280×720、24 fps、横屏、硬切、等比补边、可切换软字幕。**视频片段原声默认不进成片**。需要对白或原声时提前拆轨，放进 audio，再在 mix.json 写相对整集开头的秒数和分贝增益。例如：

```json
[{"file":"voice.wav","start":1.0,"db":-2},{"file":"room.wav","start":0,"db":-16}]
```

空数组 [] 导出无声视频。多音轨会混合为一条 AAC，有简单限幅，按影片时长截断。没有自动对口型、自动生成配乐或多句精确校时。试听后再定稿。


## 即梦真实制作

预演确认后，在本项目对话中明确指定进入即梦询价。video-render 技能交接给本机官方 CLI，分开处理绑定、上传、报价和提交。project.json 中的 canvas_id 初始为空，预算初始 0。任何一次批准仅适用于确认的范围。CLI 账本是人工或 Agent 记账，不是平台硬限额。film.py 不自动联网。不要把授权凭据写入本地项目。
