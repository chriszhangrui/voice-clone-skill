# Voice Clone Skill

从用户提供的音频或带声音的录屏中复用参考声线，合成新台词，并保存可命名、可复用的音色配置。

An agent skill for reference-conditioned speech, listening comparisons, and reusable voice profiles. The bundled helper uses Qwen3-TTS Base through MLX Audio on Apple Silicon.

## 功能与边界

- 提取 FFmpeg 支持的音频/视频中的目标声音片段。
- 根据参考原声和精确参考文字，合成不同的新台词。
- 输出新旁白、原声/新声同响度对照和来源记录。
- 保存命名 profile，后续新文稿无需重复录制参考声音。

效果属于近似声线复用，不承诺任意声音一比一还原。嘈杂、多人、过短或失真的录音需要先选择干净片段。脚本不自动分离说话人、不猜参考文字、不把普通变调当克隆，也不自动下载模型或上传录音。

## 安装为 Agent Skill

在项目目录运行：

~~~sh
git clone https://github.com/chriszhangrui/voice-clone-skill.git .agents/skills/voice-clone
~~~

适用于读取 SKILL.md 的 agent；其他客户端可使用各自的技能目录。让 agent 读取 [SKILL.md](SKILL.md)，然后说：

> 复制这段录音的声线，用它读我的新文稿，先做一段试听。
>
> 把认可的声音保存为“我的旁白”，以后复用它。

技能说明是工作流程；实际生成仍需下面的引擎、依赖和模型。

## 本地环境

完整合成 helper 适用于 Apple Silicon macOS，需 Python 3.12、FFmpeg/FFprobe、MLX Audio。Windows/Linux 不支持此 MLX helper；agent 可将技能流程适配到其他已可用的参考合成引擎。

~~~sh
brew install ffmpeg
python3.12 -m venv .venv-voice
.venv-voice/bin/pip install -r .agents/skills/voice-clone/requirements.txt
~~~

模型不随仓库附送。下面是用户明确执行的下载步骤，合成脚本本身强制离线加载：

~~~sh
.venv-voice/bin/python -c 'from huggingface_hub import snapshot_download; snapshot_download(repo_id="mlx-community/Qwen3-TTS-12Hz-1.7B-Base-4bit", local_dir="./models/voice-clone-base")'
~~~

也可以使用你已经下载好的 Qwen3-TTS Base 权重目录。

## 生成新旁白

准备参考文件、精确参考文字和新文稿，再运行以下命令。文件名有空格时保留引号：

~~~sh
.venv-voice/bin/python .agents/skills/voice-clone/scripts/clone_voice.py --reference 'input/reference recording.mov' --reference-text-file input/reference.txt --text-file input/narration.txt --model models/voice-clone-base --out-dir output/voice-trial --name '我的旁白'
~~~

输出目录须是当前工作目录内的新目录，已有结果不会被覆盖。--reference-start 和 --reference-duration 可以选择秒数区间，参考文字必须匹配所选片段。

--prepare-only 只提取参考、保存 profile，不运行模型；此模式只需 Python 3.9+ 和 FFmpeg，不需 MLX，不代表声音合成已完成。

## 复用命名音色

~~~sh
.venv-voice/bin/python .agents/skills/voice-clone/scripts/clone_voice.py --profile output/voice-trial/profile.json --text-file input/next-narration.txt --model models/voice-clone-base --out-dir output/next-voice
~~~

也可用 VOICE_CLONE_MODEL_DIR 指定权重目录。完整参数见[运行说明](references/runtime.md)及脚本 --help。

输出包括 reference.wav、profile.json、generated-raw.wav、新旁白 generated.wav/MP3、comparison.mp3 和 manifest.json。对照先播参考原声，再播新声。认可后应将原始参考、精确文字、认可小样和 profile 保存到稳定目录；不要用合成小样再次克隆。

## 质量检查与已验证范围

先听不同于参考文本的小样，分别检查音色相似度、完整字尾、缩写、节奏和失真。用户实际试听优先，ASR 转写不能替代听感。脚本不会自动将生成内容标记为已审听通过。长文按句意分段生成，再更新字幕和视频时序。

已在 Apple Silicon、MLX Audio 0.6.9 上实际验证：带空格路径的手机录屏提取、命名 profile 复用、新文稿生成、试听对照及输出路径范围检查。没有承诺其他平台或任意模型的效果。

## 来源与许可

仓库只包含技能说明和 helper 代码，不包含个人录音、音色样本、模型权重、账号凭据或专属声音库。代码采用 [MIT License](LICENSE)；模型和依赖各自许可独立适用。

请使用你有权使用的参考声音。代码/模型许可不自动赋予第三方声线商用权利；合成结果不应冒充本人真实发言、身份认证或供应商官方输出。具体来源与授权范围记录在项目自己的 profile/manifest 中。
