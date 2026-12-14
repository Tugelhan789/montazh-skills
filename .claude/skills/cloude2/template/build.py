# cloude2 — шоурил «сетка 2×2 с логотипом в центре».
# python3 -I build.py config.json   -> out/video.mp4
#
# config.json:
# {
#   "clips":  ["media/1.mp4", ...],   // 4 ролика = одна «страница», 8 = две и т.д. (не кратно 4 — добьём повтором)
#   "starts": [0, 2.5, ...],          // с какой секунды брать каждый ролик (необязательно, по умолчанию 0)
#   "seg":    4.8,                    // сколько секунд держится одна страница
#   "letter": "A",                    // буква в значке, если нет logo
#   "logo":   null,                   // картинка логотипа (png/jpg) — вписывается в круг
#   "music":  null,                   // своя музыка; null -> встроенный бит с ударами на сменах страниц
#   "voice":  null,                   // фраза-хук в начале (mp3/wav), ложится поверх музыки
#   "clip_audio": false,              // true — оставить звук роликов (тихо, под музыкой)
#   "out":    "out/video.mp4"
# }
import json, math, os, subprocess, sys, tempfile, wave
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

W, H, CW, CH, FPS = 1080, 1920, 540, 960, 30
HERE = os.path.dirname(os.path.abspath(__file__))
cfg = json.load(open(sys.argv[1] if len(sys.argv) > 1 else 'config.json'))
clips = list(cfg['clips']); starts = list(cfg.get('starts') or [])
seg = float(cfg.get('seg', 4.8)); out = cfg.get('out', 'out/video.mp4')
if not clips: sys.exit('Нет роликов в config.json')
while len(clips) % 4: clips.append(clips[len(clips) % len(cfg['clips'])])
starts += [0] * (len(clips) - len(starts))
pages = len(clips) // 4; DUR = pages * seg
tmp = tempfile.mkdtemp(); os.makedirs(os.path.dirname(out) or '.', exist_ok=True)

def run(a): subprocess.run(a, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)

# ---------- цвета для кольца значка: угол каждой ячейки, ближний к центру ----------
def corner_color(path, t, q):
    f = f'{tmp}/c.png'
    run(['ffmpeg', '-y', '-ss', str(t), '-i', path, '-frames:v', '1', '-vf', f'scale={CW}:{CH}:force_original_aspect_ratio=increase,crop={CW}:{CH}', f])
    a = np.asarray(Image.open(f).convert('RGB')).astype(float)
    ys = slice(CH - 220, CH) if q < 2 else slice(0, 220); xs = slice(CW - 220, CW) if q % 2 == 0 else slice(0, 220)
    c = a[ys, xs].reshape(-1, 3)
    s = c.max(1) - c.min(1); c = c[s >= np.percentile(s, 60)]  # самые насыщенные пиксели
    col = c.mean(0)
    hsv = Image.new('RGB', (1, 1), tuple(int(v) for v in col)).convert('HSV').getpixel((0, 0))
    return Image.new('HSV', (1, 1), (hsv[0], max(hsv[1], 170), max(hsv[2], 200))).convert('RGB').getpixel((0, 0))

def font_for(ch, size):
    o = ord(ch)
    name = 'Poppins-ExtraBold.ttf' if o < 0x400 else 'Montserrat-Cyr-ExtraBold.ttf' if o < 0x460 else 'Montserrat-CyrExt-ExtraBold.ttf'
    return ImageFont.truetype(f'{HERE}/fonts/{name}', size)

# ---------- значок: белый круг, цветное кольцо (4 цвета соседних ячеек), буква или логотип ----------
def badge(cols, path, D=104, S=4):
    n = D * S; R = n / 2
    yy, xx = np.mgrid[0:n, 0:n] + .5
    dx, dy = xx - R, yy - R; r = np.hypot(dx, dy)
    ang = (np.degrees(np.arctan2(dy, dx)) + 360) % 360  # 0 = вправо, по часовой
    # центры цветов: TL 225°, TR 315°, BR 45°, BL 135°
    centers = [225, 315, 45, 135]
    acc = np.zeros((n, n, 3)); wsum = np.zeros((n, n))
    for c, a0 in zip(cols, centers):
        d = np.abs((ang - a0 + 180) % 360 - 180); w = np.clip(1 - d / 95, 0, 1) ** 1.5
        acc += w[..., None] * np.array(c, float); wsum += w
    ring = acc / np.maximum(wsum, 1e-6)[..., None]
    img = np.zeros((n, n, 4))
    ring_w = 6.5 * S; inner = R - ring_w
    m_ring = (r <= R - S) & (r > inner)
    m_in = r <= inner
    img[m_ring, :3] = ring[m_ring]; img[m_ring, 3] = 255
    img[m_in, :3] = 250; img[m_in, 3] = 255
    im = Image.fromarray(img.astype(np.uint8), 'RGBA')
    dr = ImageDraw.Draw(im)
    if cfg.get('logo'):
        lg = Image.open(cfg['logo']).convert('RGBA'); k = int(inner * 2 * .72)
        lg.thumbnail((k, k), Image.LANCZOS); im.alpha_composite(lg, (int(R - lg.width / 2), int(R - lg.height / 2)))
    else:
        ch = (cfg.get('letter') or 'A')[:2]
        f = font_for(ch[0], int(inner * 1.05))
        bb = dr.textbbox((0, 0), ch, font=f)
        x = R - (bb[0] + bb[2]) / 2; y = R - (bb[1] + bb[3]) / 2
        sh = Image.new('RGBA', im.size, (0, 0, 0, 0)); ImageDraw.Draw(sh).text((x + 2 * S, y + 3 * S), ch, font=f, fill=(230, 80, 20, 150))
        im.alpha_composite(sh.filter(ImageFilter.GaussianBlur(3 * S)))
        dr.text((x, y), ch, font=f, fill=(18, 14, 12, 255))
    im = im.resize((D, D), Image.LANCZOS)
    # мягкая тень под значком
    pad = 24; canvas = Image.new('RGBA', (D + pad * 2, D + pad * 2), (0, 0, 0, 0))
    shadow = Image.new('RGBA', canvas.size, (0, 0, 0, 0))
    ImageDraw.Draw(shadow).ellipse((pad, pad + 4, pad + D, pad + D + 4), fill=(0, 0, 0, 110))
    canvas.alpha_composite(shadow.filter(ImageFilter.GaussianBlur(9))); canvas.alpha_composite(im, (pad, pad))
    canvas.save(path)
    return canvas.size[0]

badges = []
for p in range(pages):
    cols = [corner_color(clips[p * 4 + q], starts[p * 4 + q] + min(1.5, seg / 2), q) for q in range(4)]
    bp = f'{tmp}/badge{p}.png'; size = badge(cols, bp); badges.append(bp)
    print(f'страница {p + 1}: цвета кольца {cols}')

# ---------- встроенный бит (если нет своей музыки) ----------
def make_beat(path):
    SR = 44100; n = int(SR * (DUR + .5)); o = np.zeros(n); rng = np.random.default_rng(5)
    t = lambda d: np.arange(int(SR * d)) / SR
    def add(x, at, v):
        i = int(at * SR); j = min(n, i + len(x)); o[i:j] += x[:j - i] * v
    x = t(.4); kick = np.sin(2 * np.pi * np.cumsum(50 + 120 * np.exp(-x * 32)) / SR) * np.exp(-x * 8)
    x = t(.07); hat = np.diff(rng.standard_normal(len(x)) * np.exp(-x * 70), prepend=0)
    x = t(.3); clap = rng.standard_normal(len(x)) * np.exp(-x * 18)
    x = t(1.8); f = 80 * np.exp(-x * 4) + 34
    boom = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-x * 1.8) + rng.standard_normal(len(x)) * np.exp(-x * 25) * .6
    x = t(.9); rise = rng.standard_normal(len(x)) * (x / .9) ** 3
    beat = 60 / 128; k = 0; tt = 0.0
    while tt < DUR - .1:
        add(kick, tt, .9); add(hat, tt + beat / 2, .25)
        if k % 2: add(clap, tt, .3)
        tt += beat; k += 1
    for p in range(pages):
        add(boom, p * seg, 1.2)
        if p: add(np.diff(rise, prepend=0) * 3, p * seg - .9, .25)
    o[int((DUR - .4) * SR):] *= np.linspace(1, 0, n - int((DUR - .4) * SR))
    o = o / np.abs(o).max() * .9
    with wave.open(path, 'w') as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes((o * 32767).astype(np.int16).tobytes())

# ---------- сборка ----------
a = ['ffmpeg', '-y']; fl = []; i = 0
for k, (c, s0) in enumerate(zip(clips, starts)):
    a += ['-ss', str(s0), '-t', str(seg + .2), '-i', c]
    fl.append(f'[{i}:v]fps={FPS},scale={CW}:{CH}:force_original_aspect_ratio=increase,crop={CW}:{CH},setsar=1,'
              f'tpad=stop_mode=clone:stop_duration={seg},trim=0:{seg},setpts=PTS-STARTPTS[v{k}]'); i += 1
for p in range(pages):
    v = ''.join(f'[v{p * 4 + q}]' for q in range(4))
    fl.append(f'{v}xstack=inputs=4:layout=0_0|{CW}_0|0_{CH}|{CW}_{CH}[pg{p}]')
fl.append(''.join(f'[pg{p}]' for p in range(pages)) + f'concat=n={pages}:v=1:a=0[g0]')
last = 'g0'
for p, bp in enumerate(badges):
    a += ['-i', bp]
    fl.append(f"[{last}][{i}:v]overlay=(W-w)/2:(H-h)/2:enable='between(t,{p * seg},{(p + 1) * seg})'[g{p + 1}]")
    last = f'g{p + 1}'; i += 1
fl.append(f'[{last}]fade=t=out:st={DUR - .35:.2f}:d=0.35,format=yuv420p[vout]')

mix = []
music = cfg.get('music')
if not music:
    music = f'{tmp}/beat.wav'; make_beat(music)
a += ['-i', music]; fl.append(f'[{i}:a]atrim=0:{DUR},afade=t=out:st={DUR - .5:.2f}:d=0.5,volume=0.9[mu]'); mix.append('[mu]'); i += 1
if cfg.get('voice'):
    a += ['-i', cfg['voice']]; fl.append(f'[{i}:a]adelay=150:all=1,volume=1.3[vo]'); mix.append('[vo]'); i += 1
if cfg.get('clip_audio'):
    # звук роликов: пересобираем отдельно, по страницам
    for p in range(pages):
        for q in range(4):
            k = p * 4 + q
            fl.append(f'[{k}:a]atrim=0:{seg},asetpts=PTS-STARTPTS,adelay={int(p * seg * 1000)}:all=1,volume=0.18[ca{k}]'); mix.append(f'[ca{k}]')
fl.append(f"{''.join(mix)}amix=inputs={len(mix)}:normalize=0:duration=longest,atrim=0:{DUR},loudnorm=I=-14:TP=-1.5[aout]")
a += ['-filter_complex', ';'.join(fl), '-map', '[vout]', '-map', '[aout]', '-t', f'{DUR}',
      '-c:v', 'libx264', '-preset', 'medium', '-crf', '20', '-r', str(FPS), '-c:a', 'aac', '-b:a', '192k', '-ar', '48000', '-movflags', '+faststart', out]
print('склеиваю…')
r = subprocess.run(a, stderr=subprocess.PIPE, text=True)
if r.returncode: print(r.stderr[-3000:]); sys.exit('Ошибка ffmpeg')
print(f'Готово: {out} ({DUR:.1f} с, {pages} стр.)')
