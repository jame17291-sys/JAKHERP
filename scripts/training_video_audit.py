#!/usr/bin/env python3
"""Read-only audit of JAKH training videos. Needs only Python 3.9+ and ffmpeg/ffprobe.

It never changes a video. For each video.mp4 under ROOT it reports:
  * format: codec, profile, pixel format, level, size, frame rate, audio, whether the
    index is at the front (faststart), and anything an iPhone is likely to refuse;
  * replays: places where the picture jumps back and repeats footage already shown
    (the same moving sequence appears twice), with both times;
  * returns: places where the picture cuts straight back to a still frame shown earlier
    (weaker signal; often a deliberate return to a list page).

Usage:
  python3 video_audit.py ROOT [--out report.json] [--only SUBSTRING] [--ffmpeg PATH] [--fps 4]
  python3 video_audit.py --sheet VIDEO --times 12.5,40 --out sheet.jpg   # frames for a human look
  python3 video_audit.py ROOT --captions --out captions.md [--only SUBSTRING]   # narration as text
"""
import argparse
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

W, H = 32, 18          # analysis frame size (grey)
PIX = W * H


def run(cmd):
    return subprocess.run(cmd, capture_output=True, check=False)


def probe(ffprobe, path):
    res = run([ffprobe, '-v', 'error', '-show_streams', '-show_format', '-of', 'json', str(path)])
    if res.returncode:
        return {'error': res.stderr.decode(errors='replace')[-400:]}
    data = json.loads(res.stdout)
    out = {'duration': float(data.get('format', {}).get('duration') or 0), 'bytes': path.stat().st_size}
    for s in data.get('streams', []):
        if s.get('codec_type') == 'video' and 'video' not in out:
            out['video'] = {k: s.get(k) for k in ('codec_name', 'codec_tag_string', 'profile', 'pix_fmt',
                                                  'level', 'width', 'height', 'avg_frame_rate', 'bit_rate')}
        elif s.get('codec_type') == 'audio' and 'audio' not in out:
            out['audio'] = {k: s.get(k) for k in ('codec_name', 'profile', 'sample_rate', 'channels')}
    out['faststart'] = moov_first(path)
    out['iphone_risks'] = iphone_risks(out)
    return out


def moov_first(path):
    """True when the MP4 index (moov) comes before the media data (mdat)."""
    try:
        with open(path, 'rb') as f:
            pos = 0
            for _ in range(64):
                f.seek(pos)
                head = f.read(16)
                if len(head) < 8:
                    return None
                size = int.from_bytes(head[:4], 'big')
                kind = head[4:8]
                if kind == b'moov':
                    return True
                if kind == b'mdat':
                    return False
                if size == 1:
                    size = int.from_bytes(head[8:16], 'big')
                if size < 8:
                    return None
                pos += size
    except OSError:
        return None
    return None


def iphone_risks(info):
    v, a, risks = info.get('video') or {}, info.get('audio') or {}, []
    if not v:
        return ['no video stream']
    codec = v.get('codec_name')
    if codec == 'h264':
        if v.get('pix_fmt') not in ('yuv420p', 'yuvj420p'):
            risks.append('pixel format %s (iPhone plays H.264 only as 4:2:0)' % v.get('pix_fmt'))
        if 'High 4:4:4' in (v.get('profile') or '') or 'High 10' in (v.get('profile') or '') \
                or 'High 4:2:2' in (v.get('profile') or ''):
            risks.append('H.264 profile %s' % v.get('profile'))
        if (v.get('level') or 0) > 52:
            risks.append('H.264 level %s' % v.get('level'))
    elif codec == 'hevc':
        if v.get('codec_tag_string') != 'hvc1':
            risks.append('HEVC tagged %s, Safari needs hvc1' % v.get('codec_tag_string'))
    else:
        risks.append('video codec %s' % codec)
    if a and a.get('codec_name') not in ('aac', 'mp3', 'alac', 'ac3', 'eac3'):
        risks.append('audio codec %s' % a.get('codec_name'))
    return risks


def frames(ffmpeg, path, fps):
    cmd = [ffmpeg, '-v', 'error', '-nostdin', '-i', str(path), '-an', '-vf',
           'fps=%s,scale=%d:%d:flags=area,format=gray' % (fps, W, H), '-f', 'rawvideo', '-']
    proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    out = []
    while True:
        buf = proc.stdout.read(PIX)
        if len(buf) < PIX:
            break
        out.append(buf)
    proc.wait()
    return out


def mad(a, b):
    return sum(abs(x - y) for x, y in zip(a, b)) / PIX


def ahash(buf):
    mean = sum(buf) / PIX
    bits = 0
    for x in buf:
        bits = (bits << 1) | (x > mean)
    return bits


def analyse(fr, fps, min_gap=3.0, seq=2.0, cut=10.0, same=4.0):
    """Find cuts that jump back to earlier footage. Times are seconds."""
    n = len(fr)
    if n < 3:
        return [], []
    hashes = [ahash(f) for f in fr]
    diff = [0.0] + [mad(fr[i - 1], fr[i]) for i in range(1, n)]
    gap, k = int(min_gap * fps), max(2, int(seq * fps))
    replays, returns = [], []
    skip_until = 0
    for t in range(1, n):
        if diff[t] < cut or t <= skip_until:
            continue
        best = None
        for s in range(0, t - gap):
            if bin(hashes[s] ^ hashes[t]).count("1") > 40:
                continue
            if mad(fr[s], fr[t]) > same:
                continue
            # how long does the footage keep matching after the jump?
            m = 0
            while t + m + 1 < n and s + m + 1 < t and mad(fr[s + m + 1], fr[t + m + 1]) <= same:
                m += 1
            motion = sum(diff[s + 1:s + m + 1])
            cand = (m, motion, s)
            if best is None or cand > best:
                best = cand
        if best is None:
            continue
        m, motion, s = best
        item = {'at': round(t / fps, 2), 'back_to': round(s / fps, 2), 'jump_back_s': round((t - s) / fps, 2),
                'matching_s': round((m + 1) / fps, 2), 'motion': round(motion, 1)}
        if m + 1 >= k and motion >= cut:
            replays.append(item)
            skip_until = t + m
        else:
            returns.append(item)
    return replays, returns


def sheet(ffmpeg, video, times, out):
    """Contact sheet: one frame at each time, labelled, 4 per row."""
    tmp = Path(out).with_suffix('.parts')
    tmp.mkdir(exist_ok=True)
    parts = []
    for i, t in enumerate(times):
        p = tmp / ('%03d.jpg' % i)
        run([ffmpeg, '-v', 'error', '-y', '-ss', str(max(0, t)), '-i', str(video), '-frames:v', '1',
             '-vf', "scale=640:-2,drawtext=text='%.1fs':x=10:y=10:fontsize=28:fontcolor=yellow:box=1:boxcolor=black" % t,
             str(p)])
        if p.exists():
            parts.append(p)
    if not parts:
        return False
    cols = min(4, len(parts))
    rows = (len(parts) + cols - 1) // cols
    inputs = []
    for p in parts:
        inputs += ['-i', str(p)]
    layout = '|'.join('%s_%s' % ('+'.join(['w0'] * (i % cols)) or '0', '+'.join(['h0'] * (i // cols)) or '0')
                      for i in range(len(parts)))
    flt = ''.join('[%d:v]' % i for i in range(len(parts))) + \
        'xstack=inputs=%d:layout=%s:fill=black' % (len(parts), layout) if len(parts) > 1 else 'null'
    res = run([ffmpeg, '-v', 'error', '-y'] + inputs + ['-filter_complex', flt, '-frames:v', '1', str(out)])
    shutil.rmtree(tmp, ignore_errors=True)
    return res.returncode == 0


def cues(path):
    """Parse a WebVTT file into (start, end, text) in seconds."""
    def sec(stamp):
        parts = stamp.strip().split(':')
        return sum(float(x) * 60 ** i for i, x in enumerate(reversed(parts)))
    out, block = [], []
    for line in list(Path(path).read_text(encoding='utf-8-sig').splitlines()) + ['']:
        if line.strip():
            block.append(line)
            continue
        for i, row in enumerate(block):
            if '-->' in row:
                start, end = row.split('-->')
                out.append((sec(start), sec(end.split()[0]), ' '.join(block[i + 1:]).strip()))
                break
        block = []
    return out


def captions(root, only, out):
    lines = []
    for ar in sorted(root.rglob('ar.vtt')):
        if only not in str(ar):
            continue
        en = ar.with_name('en.vtt')
        ar_c, en_c = cues(ar), (cues(en) if en.exists() else [])
        lines.append('\n## %s (%d Arabic cues, %d English cues)\n' % (ar.parent.relative_to(root), len(ar_c), len(en_c)))
        for start, end, text in ar_c:
            eng = ' / '.join(t for s, e, t in en_c if s < end and e > start)
            lines.append('- %d:%05.2f  %s  \u2014 %s' % (start // 60, start % 60, text, eng))
    Path(out).write_text('\n'.join(lines) + '\n', encoding='utf-8')
    print('captions written', out)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('root', nargs='?')
    ap.add_argument('--out', default='video-audit.json')
    ap.add_argument('--only', default='')
    ap.add_argument('--ffmpeg', default=shutil.which('ffmpeg') or 'ffmpeg')
    ap.add_argument('--ffprobe', default='')
    ap.add_argument('--fps', type=float, default=4.0)
    ap.add_argument('--format-only', action='store_true')
    ap.add_argument('--captions', action='store_true')
    ap.add_argument('--sheet')
    ap.add_argument('--times', default='')
    args = ap.parse_args()
    ffprobe = args.ffprobe or str(Path(args.ffmpeg).with_name('ffprobe'))
    if not Path(ffprobe).exists():
        ffprobe = shutil.which('ffprobe') or 'ffprobe'
    if args.sheet:
        times = [float(x) for x in args.times.split(',') if x]
        ok = sheet(args.ffmpeg, args.sheet, times, args.out)
        print('sheet', 'written' if ok else 'FAILED', args.out)
        return
    root = Path(args.root).expanduser()
    if args.captions:
        captions(root, args.only, args.out)
        return
    videos = sorted(p for p in root.rglob('*.mp4') if args.only in str(p))
    report, started = [], time.time()
    for i, path in enumerate(videos, 1):
        item = {'path': str(path.relative_to(root))}
        item.update(probe(ffprobe, path))
        if not args.format_only and 'error' not in item:
            replays, returns = analyse(frames(args.ffmpeg, path, args.fps), args.fps)
            item['replays'], item['returns'] = replays, returns
        report.append(item)
        print('%d/%d %s replays=%s returns=%s risks=%s' % (
            i, len(videos), item['path'], len(item.get('replays', [])), len(item.get('returns', [])),
            item.get('iphone_risks')), flush=True)
        if i % 20 == 0:
            Path(args.out).write_text(json.dumps(report, ensure_ascii=False, indent=1))
    Path(args.out).write_text(json.dumps(report, ensure_ascii=False, indent=1))
    print('done %d videos in %.0fs -> %s' % (len(videos), time.time() - started, args.out))


if __name__ == '__main__':
    main()
