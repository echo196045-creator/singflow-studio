# 清唱手记 · SingFlow

Windows 本地清唱工作台。导入 MP4 / MOV，提取音高，识别歌词，按歌词时间定位谱面并转调，试听钢琴或木吉他，编辑封面、碎碎念和字幕，导出 MP4 和 JPG。默认模板为温柔钢琴。没有附带私人项目。

## 新电脑安装

用能访问这个私有仓库的 GitHub 账号克隆，或下载 ZIP 后完整解压。推荐 Windows 10/11 x64 + 64 位 Python 3.13。需有中文字体。首次安装需要网络，预留约 2 GB 空间以及视频处理空间。

~~~powershell
git clone https://github.com/echo196045-creator/singflow-studio.git
cd singflow-studio
.\setup.cmd
.\start.cmd
~~~

首次安装下载 Python 依赖和官方 SenseVoice 模型，校验模型及词表。FFmpeg 随 imageio-ffmpeg 提供。下载中断可重新运行 setup.cmd。若网络不通，可将旧机的 sherpa-onnx-sense-voice-zh-en-ja-ko-yue-2024-07-17 目录复制到仓库根目录，再运行安装命令。

启动后打开 http://127.0.0.1:18796/ 。保留服务窗口，关闭窗口结束服务。新标签页为空白工作台，默认歌名、歌手均可修改。刷新同一标签页恢复已生成工程，未保存的编辑需先保存。工作台数据在 renders/live/workspace。查看命令行生成的项目可运行 env\Scripts\python.exe studio.py --open，使用单独的工程库 renders/projects。

## 给其他 Agent

把这段话发给有本地终端权限的 Agent：

> 阅读 AGENTS.md，按说明安装并运行 agent.py。对我指定的本地文件使用温柔钢琴，保留演唱速度。返回生成的视频、封面、工程路径和谱面匹配状态，不要上传素材。

~~~powershell
.\env\Scripts\python.exe agent.py "D:\Videos\clip.mp4" --song "趁早" --artist "张惠妹" --lang zh --style piano --notes "今天唱一小段\n留住这一刻"
~~~

支持 --lang auto / zh / yue / en / off，--style piano / nylon，--voice 100 --band 100（各 0 到 150）。命令行默认离线估算和弦，追加 --online 可按歌名搜谱，--score-url 可指定 Polygon 或 Chords Haven 的曲谱页面。网页的联网找谱开关默认打开，可取消。网页与 CLI 不调用云端大语言模型。联网查询会向谱站发送查询或页面请求，视频及识别文本在本机处理。

## 范围与已知限制

- 单段最多 150 MiB，仅读取前 90 秒。适合单声部清唱。视频重新编码为 H.264，字幕按竖屏设计。
- 谱站覆盖、访问状态及网页结构会影响解析。文字匹配低于 65% 时保留本地草稿。文字匹配率不等于和弦准确率。复杂和弦会简化，重复段、拖音和粤语可能需要手工校对。
- 标准 CLI 每次创建独立项目。保存、导出、识别和缓存均写入本地 renders，默认不纳入版本库。不要将本地服务暴露至公网。
- 重新测试：env\Scripts\python.exe -m unittest。其他平台未验证，字体、启动器及繁简转换依赖 Windows。

## 素材与模型

assets/tones 中的 18 个钢琴与尼龙吉他 MP3 选自 [nbrosowsky/tonejs-instruments](https://github.com/nbrosowsky/tonejs-instruments) 的 samples/piano 和 samples/guitar-nylon，按 [CC BY 3.0](https://creativecommons.org/licenses/by/3.0/) 使用。文件名添加乐器前缀，运行时变调、滤波与重新编排。请保留署名。

语音模型单独下载自 [sherpa-onnx](https://github.com/k2-fsa/sherpa-onnx/releases/tag/asr-models)，使用前请查看 [SenseVoice](https://github.com/FunAudioLLM/SenseVoice) 与 [FunASR](https://github.com/modelscope/FunASR#license) 的适用许可。使用曲谱和发布翻唱前请确认相应授权。
