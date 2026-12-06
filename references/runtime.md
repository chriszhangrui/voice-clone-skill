# 本地参考合成运行说明

完整 helper 使用 Apple Silicon 上的 MLX Audio 与 Qwen3-TTS Base。传入 --model 或设置 VOICE_CLONE_MODEL_DIR，目录应含完整本地权重及 speech tokenizer。脚本设置 Hugging Face/Transformers 离线模式，不自动下载模型。安装步骤见 [README](../README.md)。

## 参数

- --reference / --profile 二选一；支持 FFmpeg 可读的音频和带声视频。
- --reference-text-file 提供与片段匹配的参考文字；profile 已含 referenceText 时可省略。
- --reference-start / --reference-duration 选择秒数区间；裁剪保存的参考时需提供新文字。
- --text-file 提供单段新文稿；长片按完整句意分段调用，再沿用项目对齐及混音流程。
- --name 保存显示名称；--language 默认 Chinese，按模型支持语种选择。
- --seed / --temperature / --tempo 可覆盖 profile 参数。seed 记录采样，不能保证跨文稿声线一致。
- --prepare-only 仅提取参考和写 profile，不加载模型。

默认新音色不加速；profile 可保留已认可速度。脚本保留原始合成音频，然后保持音高调整速度并用静态增益生成同响度对照。获认可音色应保存原始参考，避免二次克隆。

## 故障与检查

音轨缺失、输出越出 cwd、旧目录覆盖、参考 SHA 改变、依赖/模型缺失或无效合成音频都会停止。失败后的局部文件仅供诊断，不代表生成成功。

语音过硬时先比较时间伸缩和更连贯的句意，不通过裁掉词尾、压闷或长静默掩盖问题。模型听辨只能辅助判断，不能认证说话人身份或官方音色；用户明确要求试听时先交小样，已授权完整制作则继续完成。
