# 遇见华工 · Meet SCUT

小华是一位虚构的校园讲解员。你可以和她用普通话聊华南理工大学的三个校区，听她讲百步梯的故事，也可以在讲解途中插话，换一个地点继续逛。本项目为《元宇宙导论与实践》课程作品，与学校官方服务无关。

**[下载 Windows x64 完整运行包（1.12 GiB）](https://github.com/wrq123456789/Meet-SCUT/releases/download/v2.0.0/MeetSCUT2.zip)** · [观看演示](https://github.com/wrq123456789/Meet-SCUT/raw/refs/heads/main/Results/Demo.mp4) · [英文报告](Report.docx) · [实现与测试](notes/design.md)

![小华与五山、大学城、广州国际三校区的导览界面](Results/01-Meet-SCUT.png)

> 直接体验请下载上方的 **MeetSCUT2.zip**。GitHub 的 **Code → Download ZIP** 只含源码和部分资源。通过 Git 克隆的开发者可按下方说明补齐运行环境。

## 快速启动

1. 使用 Windows 10/11 x64，将 **整个 ZIP** 解压到普通文件夹。建议使用近期的 Chrome 或 Edge 并开启硬件加速。已在 Windows 11 x64、Chrome 测试。无需安装 Python、CUDA、微信插件或配置模型密钥。
2. 双击 **Start.bat**，保留启动窗口。如未自动打开页面，复制启动窗口里的完整 `http://127.0.0.1:端口/` 地址到浏览器。不要直接双击 HTML，也不要在压缩包里启动。
3. 等待右上角显示“本地 AI”。可以先点“听讲解”或“自动导览”。点“语音对话”并允许麦克风，说完停顿约半秒，默认可以在讲解中直接插话。无需摄像头。点击“退出语音”释放麦克风。
4. 红色方块或 Esc 打断讲解。空闲时点击红色话筒图标挂断。右上角可以切换单次/连续提问、字幕和语速，也可看到渲染模式和近一秒帧率。点校区后可以在“看实景”和“看学姐”之间切换。
5. 关闭启动窗口或在其中按 Ctrl+C 退出服务。重开时本机端口可能改变，请使用新地址。浏览器也可能重新询问麦克风权限。

## 试用路线

- 先问“华工的三个校区分别叫什么”，接着说“带我去五山校区”。小华讲到一半时，可以直接说“带我去大学城校区”。
- 追问“那边图书馆呢？”再问“那国际校区呢？”或“食堂呢？”。
- 试试“我记得有栋楼的轮廓很像一顶帽子”。打开回答下方的出处核对内容。也可以问“百步梯有什么来头？”“一共多少级？”。
- [实际运行录屏](Results/Demo.mp4) 展示了本地运行、三校区和问答。录屏中用合成测试语音作为虚拟麦克风输入，回答来自应用自身。请另用真实麦克风检查所在环境的表现。

## 离线能力和注意事项

- 使用 BGE 中文语义检索和 Qwen3-0.6B 本地生成，模型随包提供。本版不连接付费接口。资料覆盖 20 个学校公开页面，包含 50 条可溯源讲解和 4 条常用对话。导览手册与校区按钮直接播放标准内容。自由提问可生成简短回答，数字、关键事实或格式未通过检查会回到原文。模型仍可能理解错误，不提供实时校务信息。预约、交通与招生政策请核对最新公告。
- 语音识别、讲解、检索、生成、表情和口型均可离线使用。三个校区的照片由浏览器直接请求华工网站，点击来源也会联网。断网时显示校区示意插画。校区代表照片供导览参考，不对应每一处讲解的现场。
- 录音仅提交本机服务。语音交互通过静音断句和回声抑制判断何时插话。嘈杂房间或大音量外放可能误触，建议佩戴耳机或使用单次提问。浏览器保留当前对话，可自行导出；服务在内存中缓存近期答句和声音，关闭服务后释放。
- 人物由专门训练的神经网络生成。正常运行时在 WebGL2 中逐帧计算，画面为 512×512。若 WebGL2 或浮点纹理不可用，自动使用第一版的动作图集。系统未使用真人视频或真人克隆声纹。表情范围有限，遮挡、口齿和语调偶尔不自然。
- 若首次启动出现 MSVCP140 系列动态库缺失，请安装微软 Visual C++ 2015–2022 x64 运行库。语音模块首次加载需要几秒钟。若语音不可用，检查浏览器录音权限和系统输入设备；若模型未加载，检查 brain、runtime、voice、web 是否已完整解压。请不要把两个版本的文件混在同一目录。

## 从源码运行

在 Windows x64 上克隆仓库，下载 [v2.0.0 完整运行包](https://github.com/wrq123456789/Meet-SCUT/releases/tag/v2.0.0)，再用 Python 3.12 在仓库根目录执行以下命令。脚本先校验整个 ZIP 的 SHA-256，再解压缺少的依赖、模型、讲解音频和兼容模式图集。已存在的文件会保留。

```powershell
python tools/restore.py "$HOME/Downloads/MeetSCUT2.zip"
.\Start.bat
```

应用由本机 Python 服务和浏览器页面组成。浏览器用 WebGL2 渲染人物，后端用 Zipformer 识别语音、BGE 检索校园资料、Qwen3 生成回答、MeloTTS 合成带时间标记的声音。模型与第三方组件的来源和许可见[本地问答](notes/brain.md)、[语音组件](voice/README.md)和[人物训练](notes/design.md)。校园实景来自[学校公开页面](notes/scenes.md)，图片权利归各自权利人。

## 项目材料与测试

[英文报告](Report.docx) · [实现与复现](notes/design.md) · [本地问答](notes/brain.md) · [声学时标](notes/voice2.md) · [插话测试](notes/mic.md) · [实景来源](notes/scenes.md) · [单元测试](notes/test-log.txt)

从项目文件夹的 PowerShell 执行。后两项会调用本机模型，第一项对项目数据、模型及功能进行回归测试。

```powershell
.\runtime\python.exe -B -X utf8 -m unittest discover -s tests -v
.\runtime\python.exe -B -X utf8 tests\test_brain.py --eval
.\runtime\python.exe -B -X utf8 tests\test_speech.py --benchmark
```

浏览器开发测试需要额外安装 Python、Playwright 和 Chrome。实际地址以启动窗口为准。第一个测试包含官网照片切换和断网降级，第二个仅访问本机。

```powershell
python tests/browser.py http://127.0.0.1:17424/ tests/ask.wav
python tests/mic_turns.py http://127.0.0.1:17424/
```

维护知识库时同时核查 data/scut.json、data/phrases.json、data/second_visit.json、guide.py 及 brain.py。重启后会建立新的检索索引。运行 `runtime\python.exe -B tools\narrate.py` 可以重建变化后的音频。
