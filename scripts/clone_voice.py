#!/usr/bin/env python3
"""Local reference-conditioned speech; no remote downloads or uploads."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time


def digest(path):
    h = hashlib.sha256()
    with path.open('rb') as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b''):
            h.update(chunk)
    return h.hexdigest()


def run(args):
    return subprocess.run(args, check=True, capture_output=True, text=True)


def probe(path):
    d = json.loads(run(['ffprobe', '-v', 'error', '-show_entries',
                       'stream=codec_type,sample_rate,channels:format=duration',
                       '-of', 'json', str(path)]).stdout)
    if not any(s.get('codec_type') == 'audio' for s in d['streams']):
        raise ValueError('Reference has no audio stream')
    return d


def loudness(path):
    s = run(['ffmpeg', '-hide_banner', '-nostats', '-i', str(path), '-af',
             'loudnorm=I=-20:TP=-1:LRA=7:print_format=json', '-f', 'null', '-']).stderr
    return json.loads(s[s.rfind('{'):s.rfind('}') + 1])


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    src = ap.add_mutually_exclusive_group(required=True)
    src.add_argument('--reference', type=Path)
    src.add_argument('--profile', type=Path)
    ap.add_argument('--reference-text-file', type=Path)
    ap.add_argument('--reference-start', type=float, default=0)
    ap.add_argument('--reference-duration', type=float)
    ap.add_argument('--text-file', type=Path)
    ap.add_argument('--out-dir', type=Path, required=True)
    ap.add_argument('--name')
    ap.add_argument('--model', type=Path)
    ap.add_argument('--language')
    ap.add_argument('--seed', type=int)
    ap.add_argument('--temperature', type=float)
    ap.add_argument('--tempo', type=float)
    ap.add_argument('--prepare-only', action='store_true')
    a = ap.parse_args()
    cwd = Path.cwd().resolve()
    out = a.out_dir.resolve()
    if out == cwd or not out.is_relative_to(cwd):
        raise ValueError('Output must be a new subdirectory inside current cwd')
    if out.exists():
        raise ValueError('Output directory exists; choose a new directory to retain old files')
    if not all(shutil.which(x) for x in ['ffmpeg', 'ffprobe']):
        raise ValueError('FFmpeg and FFprobe must be installed')
    saved = json.loads(a.profile.read_text()) if a.profile else {}
    reference = ((a.profile.resolve().parent / saved['referenceAudio']).resolve()
                 if a.profile else a.reference.resolve())
    transcript = (a.reference_text_file.read_text().strip() if a.reference_text_file
                  else saved.get('referenceText', '').strip())
    if not transcript:
        raise ValueError('Provide exact reference transcript with --reference-text-file')
    if a.reference_start < 0 or (a.reference_duration is not None and a.reference_duration <= 0):
        raise ValueError('Invalid reference interval')
    if a.profile and (a.reference_start or a.reference_duration is not None) and not a.reference_text_file:
        raise ValueError('A cropped saved reference needs a matching new transcript')
    if saved.get('referenceSHA256') and digest(reference) != saved['referenceSHA256']:
        raise ValueError('Saved reference checksum changed')
    source_info = probe(reference)
    text = a.text_file.read_text().strip() if a.text_file else ''
    if not a.prepare_only and not text:
        raise ValueError('Provide new narration with --text-file')
    gen = saved.get('generation', {})
    tempo = a.tempo if a.tempo is not None else saved.get('processing', {}).get('atempo', 1.0)
    if not .5 <= tempo <= 2:
        raise ValueError('Tempo must be between 0.5 and 2')
    params = {'seed': a.seed if a.seed is not None else gen.get('seed', 627),
              'temperature': a.temperature if a.temperature is not None else gen.get('temperature', .7),
              'top_p': gen.get('top_p', .95), 'top_k': gen.get('top_k', 50),
              'max_tokens': gen.get('max_tokens', 1500),
              'language': a.language or gen.get('language', 'Chinese')}
    if not 0 < params['temperature'] <= 2:
        raise ValueError('Temperature must be greater than 0 and at most 2')
    model_arg = a.model or os.environ.get('VOICE_CLONE_MODEL_DIR')
    if not a.prepare_only and not model_arg:
        raise ValueError('Pass --model or set VOICE_CLONE_MODEL_DIR to existing Base weights')
    model = Path(model_arg).expanduser().resolve() if model_arg else None
    if not a.prepare_only and not model.is_dir():
        raise ValueError('No local model weights; pass --model to an existing model directory')
    if not a.prepare_only:
        os.environ['HF_HUB_OFFLINE'] = '1'
        os.environ['TRANSFORMERS_OFFLINE'] = '1'
        try:
            import mlx.core as mx
            import numpy as np
            from scipy.io.wavfile import read, write
            from mlx_audio.tts.utils import load_model
        except ImportError as e:
            raise ValueError('Run with an existing MLX Audio/NumPy/SciPy Python environment') from e
    out.mkdir(parents=True)
    ref = out / 'reference.wav'
    cmd = ['ffmpeg', '-y', '-v', 'error', '-i', str(reference), '-ss', str(a.reference_start)]
    if a.reference_duration is not None:
        cmd += ['-t', str(a.reference_duration)]
    cmd += ['-map', '0:a:0', '-vn', '-ar', '24000', '-ac', '1', '-c:a', 'pcm_s16le', str(ref)]
    run(cmd)
    reference_info = probe(ref)
    if float(reference_info['format']['duration']) <= 0:
        raise ValueError('Reference interval contains no samples')
    profile = {'name': a.name or saved.get('name', '参考音色'),
               'referenceAudio': 'reference.wav', 'referenceText': transcript,
               'referenceSHA256': digest(ref),
               'approvedByUser': saved.get('approvedByUser', False) if not (a.reference_start or a.reference_duration is not None) else False,
               'model': saved.get('model', 'Qwen3-TTS Base, local weights'),
               'generation': params, 'processing': {'atempo': tempo, 'pitchFactor': 1.0},
               'source': saved.get('source', 'User-supplied reference media; local approximate synthesis')}
    (out / 'profile.json').write_text(json.dumps(profile, ensure_ascii=False, indent=2))
    manifest = {'source': str(reference), 'sourceSHA256': digest(reference),
                'sourceMedia': source_info, 'referenceMedia': reference_info,
                'referenceStart': a.reference_start, 'referenceDuration': a.reference_duration,
                'profile': profile, 'generatedText': text,
                'mode': 'reference-preparation' if a.prepare_only else 'local-reference-synthesis'}
    if not a.prepare_only:
        mx.random.seed(params['seed'])
        m = load_model(model)
        if getattr(m.config, 'tts_model_type', None) != 'base':
            raise ValueError('This helper requires Qwen3-TTS Base reference synthesis weights')
        started = time.time()
        parts = list(m.generate(text=text, ref_audio=str(ref), ref_text=transcript,
                               lang_code=params['language'], temperature=params['temperature'],
                               top_p=params['top_p'], top_k=params['top_k'],
                               max_tokens=params['max_tokens']))
        if not parts:
            raise ValueError('Model returned no audio')
        audio = np.concatenate([np.asarray(x.audio).reshape(-1) for x in parts]).astype(np.float32)
        if not len(audio) or not np.isfinite(audio).all() or not np.any(audio):
            raise ValueError('Model returned empty, silent or invalid audio')
        raw = out / 'generated-raw.wav'
        write(raw, parts[0].sample_rate, audio)
        paced = out / 'generated-paced.wav'
        run(['ffmpeg', '-y', '-v', 'error', '-i', str(raw), '-af', f'atempo={tempo}',
             '-c:a', 'pcm_f32le', str(paced)])
        measurements = [loudness(p) for p in [ref, paced]]
        if any(not np.isfinite(float(d['input_i'])) for d in measurements):
            raise ValueError('Cannot normalize silent reference or generated audio')
        target = min([-20.0] + [float(d['input_i']) - float(d['input_tp']) - 1.2
                               for d in measurements])
        listening = []
        for name, source, d in zip(['reference-listen', 'generated'], [ref, paced], measurements):
            wav = out / (name + '.wav')
            run(['ffmpeg', '-y', '-v', 'error', '-i', str(source), '-af',
                 'volume=' + str(target - float(d['input_i'])) + 'dB', '-ar', '24000', '-ac', '1',
                 '-c:a', 'pcm_s16le', str(wav)])
            run(['ffmpeg', '-y', '-v', 'error', '-i', str(wav), '-c:a', 'libmp3lame',
                 '-b:a', '192k', str(wav.with_suffix('.mp3'))])
            listening.append(wav)
        sr, original = read(listening[0])
        sr2, synthesized = read(listening[1])
        if sr != sr2:
            raise ValueError('Comparison sample rates differ')
        comparison = out / 'comparison.wav'
        write(comparison, sr, np.concatenate([original, np.zeros(round(sr * .8), dtype=original.dtype), synthesized]))
        run(['ffmpeg', '-y', '-v', 'error', '-i', str(comparison), '-c:a', 'libmp3lame',
             '-b:a', '192k', str(out / 'comparison.mp3')])
        manifest.update({'modelPath': str(model), 'generationSeconds': time.time() - started,
                         'commonLoudnessTargetLUFS': target, 'generatedMedia': probe(listening[1]),
                         'generatedSHA256': digest(listening[1]),
                         'contentAndSimilarityReviewed': False})
    (out / 'manifest.json').write_text(json.dumps(manifest, ensure_ascii=False, indent=2))
    print(json.dumps({'output': str(out), 'mode': manifest['mode']}, ensure_ascii=False))


if __name__ == '__main__':
    try:
        main()
    except (ValueError, KeyError, FileNotFoundError, subprocess.CalledProcessError) as e:
        print(f'voice-clone: {e}', file=sys.stderr)
        sys.exit(1)
