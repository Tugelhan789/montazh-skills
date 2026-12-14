# python3 -I scripts/prep.py <фото.jpg | видео.mp4> [секунда_для_видео]
# -> media/photo.jpg (1080x1920, лицо по центру) + media/sil.png (чёрный силуэт человека, прозрачный фон) + media/sil.js (рамка силуэта)
import sys, os, json
import cv2, numpy as np
from PIL import Image
from rembg import new_session, remove

W, H = 1080, 1920
src = sys.argv[1]
os.makedirs('media', exist_ok=True)

if src.lower().endswith(('.mp4', '.mov', '.m4v', '.webm', '.mkv')):
    cap = cv2.VideoCapture(src)
    sec = float(sys.argv[2]) if len(sys.argv) > 2 else 1.0
    cap.set(cv2.CAP_PROP_POS_MSEC, sec * 1000)
    ok, fr = cap.read()
    if not ok: sys.exit('Не смог взять кадр из видео')
    img = cv2.cvtColor(fr, cv2.COLOR_BGR2RGB)
else:
    img = np.array(Image.open(src).convert('RGB'))

sess = new_session('u2net_human_seg')
h0, w0 = img.shape[:2]
m = np.array(remove(Image.fromarray(img), session=sess, only_mask=True)).astype(np.float32) / 255

# центр по голове: середина маски в верхней четверти человека
ys, xs = np.where(m > .5)
if len(xs) == 0: sys.exit('Не нашёл человека на кадре')
top = ys.min(); band = (ys < top + (ys.max() - top) * .25)
cx = xs[band].mean()

# кроп 9:16 «cover» с головой по центру
s = max(W / w0, H / h0)
img2 = cv2.resize(img, (round(w0 * s), round(h0 * s)), interpolation=cv2.INTER_AREA)
m2 = cv2.resize(m, (img2.shape[1], img2.shape[0]))
x0 = int(np.clip(cx * s - W / 2, 0, img2.shape[1] - W)); y0 = int(np.clip(0, 0, img2.shape[0] - H))
img2 = img2[y0:y0 + H, x0:x0 + W]; m2 = m2[y0:y0 + H, x0:x0 + W]
Image.fromarray(img2).save('media/photo.jpg', quality=92)

# силуэт: чёрный, края мягкие, только голова и плечи (высота ≈ 1.25 ширины головы+плеч)
M = cv2.GaussianBlur(np.clip((m2 - .2) / .6, 0, 1), (3, 3), 0)
ys, xs = np.where(M > .5)
t, l, r = ys.min(), xs.min(), xs.max()
b = min(M.shape[0], int(t + (r - l) * 1.25))
sil = np.zeros((H, W, 4), np.uint8); sil[..., 3] = (M * 255).astype(np.uint8)
Image.fromarray(sil[t:b, l:r + 1]).save('media/sil.png')
# где голова: верх и центр головы внутри кропа (для «I'm» на лбу)
hb = (ys < t + (b - t) * .3)
info = {'w': int(r - l + 1), 'h': int(b - t), 'headCx': float(xs[hb].mean() - l),
        'faceCx': float(xs[hb].mean()), 'faceCy': float(t + (b - t) * .28)}
open('media/sil.js', 'w').write('window.SIL = ' + json.dumps(info) + ';\n')
print('ok: media/photo.jpg, media/sil.png')
