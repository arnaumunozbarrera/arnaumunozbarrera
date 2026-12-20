"""Render final.html with headless Chrome and slice it into images for a GitHub README.

GitHub READMEs run no CSS or JS, so each component becomes an image (links kept as <a> wrappers):
  banner.png · link.png / mail.png / logo.png · about.png · tech-cloud.gif / award.png · heatmap.png

Usage:
  python build_readme.py                 # full build into ./readme (README.md, assets/, src/, workflow)
  python build_readme.py --frames 0      # skip the GIF (fast; used by the daily workflow to refresh the heatmap)
  python build_readme.py --out .         # build next to the sources (inside the profile repo)

Needs: Chrome/Chromium, Pillow, and ffmpeg (only for the GIF).
"""
import argparse, html, json, os, re, shutil, subprocess, sys, tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from PIL import Image

SRC = Path(__file__).resolve().parent
PAGE = SRC / 'final.html'
WIN_W = 840          # window width; render mode fixes the content at 720px
MARGIN = 30          # extra space kept around the content (shadows / glows)
SCALE = 2            # retina PNGs
GITHUB_PROFILE = 'https://github.com/arnaumunozbarrera'


def find_chrome(explicit):
    cands = [explicit, os.environ.get('CHROME'), shutil.which('google-chrome'), shutil.which('chromium'),
             shutil.which('chromium-browser'), shutil.which('chrome'),
             r'C:\Program Files\Google\Chrome\Application\chrome.exe',
             r'C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe',
             '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome']
    for c in cands:
        if c and Path(c).exists():
            return c
    sys.exit('Chrome not found: pass --chrome or set CHROME')


def chrome(exe, url, *args, size, scale=1, profile):
    cmd = [exe, '--headless=new', '--disable-gpu', '--no-sandbox', '--hide-scrollbars', '--allow-file-access-from-files',
           f'--force-device-scale-factor={scale}', f'--window-size={size[0]},{size[1]}',
           '--virtual-time-budget=8000', f'--user-data-dir={profile}', *args, url]
    return subprocess.run(cmd, capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=120)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--out', default=str(SRC / 'readme'))
    ap.add_argument('--frames', type=int, default=150, help='GIF frames (0 = keep existing GIF)')
    ap.add_argument('--chrome')
    a = ap.parse_args()
    exe = find_chrome(a.chrome)
    out = Path(a.out).resolve(); assets = out / 'assets'; assets.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp(prefix='readme-build-'))
    url = PAGE.as_uri() + '#render'

    # 1. Layout boxes (written into the DOM by final.html's render mode)
    dom = chrome(exe, url, '--dump-dom', size=(WIN_W, 2000), profile=tmp / 'p-dump').stdout
    m = re.search(r'<script type="application/json" id="rects">(.*?)</script>', dom, re.S)
    if not m:
        sys.exit('Could not read layout boxes from final.html#render')
    r = json.loads(html.unescape(m.group(1)))
    page_h = int(r['page'][3]) + 10

    # 2. One full screenshot at 2x
    full = tmp / 'full.png'
    chrome(exe, url, f'--screenshot={full}', size=(WIN_W, page_h), scale=SCALE, profile=tmp / 'p-shot')
    img = Image.open(full).convert('RGB')

    # 3. Bands: content width + margin, split vertically at the middle of each gap
    x0, x1 = r['stack'][0] - MARGIN, r['stack'][2] + MARGIN
    order = ['banner', 'labels', 'about', 'row2', 'heatmap']
    ys = [r['banner'][1] - MARGIN]
    for top, bot in zip(order, order[1:]):
        ys.append((r[top][3] + r[bot][1]) / 2)
    ys.append(r['heatmap'][3] + MARGIN)
    band = {k: (ys[i], ys[i + 1]) for i, k in enumerate(order)}
    mid = lambda left, right: (r[left][2] + r[right][0]) / 2
    W = x1 - x0
    boxes = {
        'banner': (x0, *band['banner'][:1], x1, band['banner'][1]),
        'link': (x0, band['labels'][0], mid('link', 'mail'), band['labels'][1]),
        'mail': (mid('link', 'mail'), band['labels'][0], mid('mail', 'logo'), band['labels'][1]),
        'logo': (mid('mail', 'logo'), band['labels'][0], x1, band['labels'][1]),
        'about': (x0, band['about'][0], x1, band['about'][1]),
        'tech': (x0, band['row2'][0], mid('tech', 'award'), band['row2'][1]),
        'award': (mid('tech', 'award'), band['row2'][0], x1, band['row2'][1]),
        'heatmap': (x0, band['heatmap'][0], x1, band['heatmap'][1]),
    }
    px = lambda b, s: tuple(round(v * s) for v in b)
    for name, b in boxes.items():
        if name != 'tech':
            img.crop(px(b, SCALE)).save(assets / f'{name}.png', optimize=True)

    # 4. Seamless GIF of the tech cloud (one Chrome screenshot per frame)
    if a.frames:
        ffmpeg = shutil.which('ffmpeg') or sys.exit('ffmpeg not found (or use --frames 0)')
        fdir = tmp / 'frames'; fdir.mkdir()
        n = a.frames

        def shot(i):
            f = fdir / f'full{i}.png'
            chrome(exe, f'{url}&frame={i}&of={n}', f'--screenshot={f}', size=(WIN_W, page_h), profile=tmp / f'p{i}')
            Image.open(f).convert('RGB').crop(px(boxes['tech'], 1)).save(fdir / f'f{i}.png')

        with ThreadPoolExecutor(8) as pool:
            list(pool.map(shot, range(n)))
        subprocess.run([ffmpeg, '-loglevel', 'error', '-y', '-framerate', '20', '-i', str(fdir / 'f%d.png'), '-vf',
                        'split[a][b];[a]palettegen=max_colors=128:stats_mode=full[p];[b][p]paletteuse=dither=sierra2_4a',
                        '-loop', '0', str(assets / 'tech-cloud.gif')], check=True)

    # 5. README.md: one centred paragraph, one line per row (<br>). align="top" makes each line exactly as
    #    tall as its images (no descender gap), so the slices tile into one continuous canvas.
    #    (No align="left": GitHub pads floated images by 20px and the rows break.) Rows stay just under 100%.
    import math
    def row(keys):
        ws = [math.floor((boxes[k][2] - boxes[k][0]) / W * 10000) / 100 for k in keys[:-1]]
        return dict(zip(keys, [f'{w:.2f}%' for w in ws] + [f'{100 - sum(ws) - 0.02:.2f}%']))
    pct = {**row(['banner']), **row(['link', 'mail', 'logo']), **row(['about']), **row(['tech', 'award']), **row(['heatmap'])}
    src = PAGE.read_text(encoding='utf-8')
    href = lambda part: re.search(rf'data-part="{part}" href="([^"]+)"', src).group(1)
    text = lambda part: re.sub(r'\s+', ' ', html.unescape(re.sub(r'<[^>]+>', ' ', re.search(
        rf'data-part="{part}">(.*?)</(section|article)>', src, re.S).group(1)))).strip().replace(' .', '.').replace(' ,', ',')
    tools = re.search(r'aria-label="Technologies: ([^"]+)"', src).group(1)
    attr = lambda s: html.escape(s, quote=True)
    img = lambda name, file, alt: f'<img align="top" src="assets/{file}" width="{pct[name]}" alt="{attr(alt)}" />'
    readme = f'''<!-- Generated by build_readme.py from final.html: edit the source, then rebuild. -->
<p align="center">
{img('banner', 'banner.png', 'Arnau Muñoz Barrera · Data Scientist & Computer Engineer · AI, ML, Data, Systems')}<br>
<a href="{href('link')}">{img('link', 'link.png', 'Visit my website')}</a><a href="{href('mail')}">{img('mail', 'mail.png', 'Send me an email')}</a><a href="{href('logo')}">{img('logo', 'logo.png', 'ARNAU')}</a><br>
{img('about', 'about.png', text('about'))}<br>
{img('tech', 'tech-cloud.gif', 'Tools & skills: ' + tools)}{img('award', 'award.png', text('award'))}<br>
<a href="{GITHUB_PROFILE}">{img('heatmap', 'heatmap.png', 'GitHub activity over the last year')}</a>
</p>
'''
    (out / 'README.md').write_text(readme, encoding='utf-8')

    # 6. Ship the sources + daily workflow so the profile repo can rebuild the heatmap by itself
    if out != SRC and (out / 'src').resolve() != SRC:
        dst = out / 'src'; dst.mkdir(exist_ok=True)
        for f in ['final.html', 'tech-cloud.js', 'heatmap.js', 'build_readme.py']:
            shutil.copy2(SRC / f, dst / f)
        shutil.copytree(SRC / 'icons', dst / 'icons', dirs_exist_ok=True)
        wf = out / '.github' / 'workflows'; wf.mkdir(parents=True, exist_ok=True)
        shutil.copy2(SRC / 'readme-workflow.yml', wf / 'update-readme.yml')

    shutil.rmtree(tmp, ignore_errors=True)
    print('README written to', out)


if __name__ == '__main__':
    main()
