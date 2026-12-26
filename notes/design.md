# 小华的设计与开发记录

## 设计比较

| 参考 | 前端与交互 | 后端与运行方式 | 在遇见华工中的取舍 |
|---|---|---|---|
| [LiveTalking](https://github.com/lipku/LiveTalking) | 浏览器发文字或音频，接收人物视频，可编排动作 | 可选大模型、语音合成、唇形驱动、WebRTC 等输出 | 保留声音驱动和打断控制。课程单机版用本地 HTTP 传短音频，在客户端播放动作 |
| [OpenAvatarChat](https://github.com/HumanAIGC-Engineering/OpenAvatarChat/blob/main/docs/guide/how-it-works.md) | 前端采集麦克风，通过 WebRTC 交换媒体 | 识别、语言、语音和人物等处理器可替换 | 识别、讲解、发声和表现层各自独立，可单测，便于定位听错和答错 |
| [电子科技大学 AI 数字辅导员](https://news.uestc.edu.cn/info/1098/34126.htm) | 通过数字化人物讲校史、校园和学业安排 | 校方报道介绍了采集人物外观、声音和表情的过程，未公开完整部署架构 | 使用原创人物和模型自带女声，不采集真实学生脸部或声纹 |
| [华小鲤](https://www2.scut.edu.cn/student/Aiagent/) | 面向学生的分角色咨询入口 | 公开页面展示了角色职责，未据此推断私有后端 | 把小华的任务限定在校园导览，回答下方附出处及后续问题 |

上述资料用于方案比较。项目独立实现页面和本地服务，不需要启动以上项目。小华的外观和声音没有使用豆包素材。


## V2 的一次通话

1. 麦克风音频由 AudioWorklet 切成约 20 ms 小段。动态阈值区分语音和底噪，播放参考信号帮助排除扬声器回声。正在说话时显示阶段性转录，约 500 ms 静音后定稿。前端取消旧轮次后，新请求直接接管界面。详见 [插话与回声](mic.md)。
2. POST /api/hear 接收 16 kHz 单声道 PCM16 WAV。Zipformer CTC 在本机转录，speech.py 校正校园词汇。文字和最终转录向 POST /api/chat 提交同一种结构。GET /api/start 提供初始欢迎词和目录，GET /api/state 显示本机模型加载状态。
3. 对按钮和手册的选择，程序直接返回有来源的文字，减少等待。自由问答依次经过别名归一、上下文定位、[BGE 检索和 Qwen 生成](brain.md)。开放式问题可由模型基于选中的资料重述。对预约、交通等精确信息优先使用审校过的内容。最近的生成回答在内存中关联来源 ID，避免用户说“那边呢”时丢失校区。
4. POST /api/voice 返回四字节小端 JSON 长度、UTF-8 时标和 WAV。54 条固定声音在磁盘上按全文摘要索引，新的回答由 CPU 执行 MeloTTS。模型输出各音素时长。前端收到第一段后开始播放，同时请求下一段。以音频时钟驱动字幕和嘴形。调速使用波形相似重叠相加法，以减小音高变化。详见 [音素时间线](voice2.md)。
5. 预训练的专用人物网络在浏览器 WebGL2 中运行。随机视线、眨眼、轻微点头与鼠标位置、聆听、思考和讲述状态共同决定姿态。每 20 ms 提供一组下颌、圆唇和嘴角目标，渲染时按音频时间插值。原始表情、音素、对话情绪各有贡献，没有摄像头或面部身份识别功能。
6. 仅监听 127.0.0.1，校验 Host 和 Origin，静态目录按白名单开放。除校园照片与主动打开的来源链接，模型、检索、语音和画面皆在本地完成。单人本机使用不需要媒体中继服务。3 张实景照片及断网示意图见 [场景说明](scenes.md)。

## 人物训练与实测

原创虚拟成年学姐见 web/xiaohua.png。使用 [LivePortrait](https://github.com/KwaiVGI/LivePortrait) 推理模块，表情控制参考 [AdvancedLivePortrait](https://github.com/PowerHouseMan/ComfyUI-AdvancedLivePortrait) 对隐式关键点的解释。portrait/src 为带本地调整的上游模块子集，许可保留在 [LivePortrait-LICENSE.txt](LivePortrait-LICENSE.txt)。未使用 InsightFace 检测权重。

- 在 RTX 4070 Laptop 8 GB 上，将源人像的外观特征、姿态和关键点缓存。基于半精度卷积、单独 CUDA 流和图重放计算教师画面。100 帧含 JPEG 编码的开发测试均值约 10.26 帧/秒，峰值预留显存约 780 MB。电源模式和后台负载会影响这个数值。
- 用固定种子的 Sobol 序列采样俯仰、偏航、侧倾、闭眼、微笑、张口、圆唇、水平和垂直视线、眉部动作。生成 2,304 张有标签的 512×512 图像。前 2,240 张用于训练，最后 64 张保留作验证。控制矩阵保存在 portrait/signals.npy。
- 小模型由两层全连接网络和直接控制量共同计算 64 个系数，合成 72×72 的六通道场。三个分量在六层可训练 RGB 体纹理中指定连续采样位置，其余三个分量修正颜色。训练对嘴部和眼部加密采样，兼顾全图误差与邻近位置的平滑性。训练 10,500 步，记录耗时 69.39 秒，不含教师样本生成或初始化。见 [训练进度](fit.json) 和 [独立验证](metrics.json)。
- 导出 web/actor.bin 后由 web/live.js 的两次 WebGL 绘制完成推理。64 个留出姿态对教师画面的平均峰值信噪比为 36.875 dB，口部区域平均为 38.273 dB。该指标只衡量静态姿态对教师的复现，不能证明唇音同步或真人感。实测 Chrome 在 1440×900 窗口下讲解五山时，7.304 秒调用渲染 241 次，约每秒 33 次。渲染调用不等于屏幕呈现帧数。见 [导出验证](browser.json)。
- WebGL2 不可用或上下文丢失时，页面使用 V1 的 240 张图集作为兼容模式，仍用新音素时标。默认路径无需图集，不依赖本机 PyTorch。项目不提供三维自由视角、情感识别或真人身份替换。

## 复现步骤

日常使用只需 Start.bat。以下命令仅供开发者重新生成权重。请在副本中运行。开发环境使用 Python 3.12、PyTorch 2.6 CUDA 12.4、NumPy 1.26、Pillow、PyYAML。浏览器核对脚本另需 Chrome 和 Playwright。预处理已经完成，压缩包内含 portrait/weights。如要更换源图，请先将 [基础模型](https://huggingface.co/KwaiVGI/LivePortrait/tree/82a4fa6735ca58432b6ce39301b4b9ee066dea47/liveportrait/base_models) 四个权重放到单独目录，然后运行第一行。样本目录需为新目录，脚本会跳过已有样本。

```powershell
python portrait/prepare.py C:\dev\base_models
python portrait/samples.py C:\dev\poses 2304
python portrait/distill.py C:\dev\poses 10500
python portrait/export.py C:\dev\poses\checkpoint.pt
python tests/export_check.py C:\dev\poses
```

数值精度、驱动和 GPU 原子运算会导致重训与发布模型略有差异。若替换权重，需要同步更新 notes/browser.json 中的模型校验值。开发测试、案例修订、依赖与模型许可分别见 [测试记录](test-log.txt)、[本地问答](brain.md) 和 [语音组件](../voice/README.md)。Windows 便携版使用 [CPython 3.12.10](https://www.python.org/ftp/python/3.12.10/python-3.12.10-embed-amd64.zip)，运行许可保留在 runtime/LICENSE.txt。

