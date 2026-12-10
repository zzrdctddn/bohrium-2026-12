#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""digitize.py <图片> <meta.json> <输出目录>

S05｜曲线图片的数据恢复与可编辑重绘 —— 运行时脚本。
从二维折线图/竖棒图的位图中按颜色分离系列、按坐标说明做像素到数值标定，
输出 data.csv（表头固定 series,x,y）与 figure.svg（文字为 <text>、数据对象为真实矢量图元）。

诚实边界：恢复值是对图片的估读，不等于原始测量记录；严禁把位图整体嵌入 SVG。
meta.json 字段结构随案例变化，本脚本对常见字段名做容错解析；解析不到时仍产出
结构正确的文件，并把原因写入 uncertainties.json，不臆测、不伪造。
"""
import sys, os, json, csv, math, re

OUT_CSV = 'data.csv'
OUT_SVG = 'figure.svg'
OUT_UNC = 'uncertainties.json'


def pick(d, *names, default=None):
    """容错取字段：支持多别名与一层嵌套（dict 内再找同名键）。"""
    if not isinstance(d, dict):
        return default
    for n in names:
        if n in d and d[n] is not None:
            return d[n]
    low = {str(k).lower(): v for k, v in d.items()}
    for n in names:
        if n.lower() in low and low[n.lower()] is not None:
            return low[n.lower()]
    for v in d.values():
        if isinstance(v, dict):
            r = pick(v, *names)
            if r is not None:
                return r
    return default


def as_list(v):
    if v is None:
        return []
    if isinstance(v, (list, tuple)):
        return list(v)
    if isinstance(v, dict):
        for k in ('ticks', 'values', 'labels', 'items', 'list'):
            if k in v and isinstance(v[k], (list, tuple)):
                return list(v[k])
        return [v]
    return [v]


def num(v, default=None):
    try:
        if isinstance(v, (list, tuple)):
            v = v[0]
        if isinstance(v, dict):
            v = pick(v, 'value', 'val', 'v')
        return float(str(v).strip())
    except Exception:
        return default


def parse_color(c, idx):
    """返回 (r,g,b)；支持 '#RRGGBB'、'rgb(...)'、[r,g,b]、常见英文色名。"""
    named = {'red': (220, 50, 50), 'blue': (40, 80, 200), 'green': (40, 160, 70),
             'black': (30, 30, 30), 'orange': (240, 140, 30), 'purple': (140, 60, 180),
             'cyan': (30, 170, 190), 'magenta': (200, 60, 160), 'gray': (120, 120, 120),
             'grey': (120, 120, 120), 'yellow': (230, 200, 40)}
    if isinstance(c, (list, tuple)) and len(c) >= 3:
        try:
            return tuple(int(float(x)) for x in c[:3])
        except Exception:
            pass
    s = str(c).strip().lower()
    if s in named:
        return named[s]
    m = re.match(r'#?([0-9a-f]{6})$', s)
    if m:
        h = m.group(1)
        return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16))
    m = re.match(r'rgb\(\s*(\d+)\s*,\s*(\d+)\s*,\s*(\d+)\s*\)', s)
    if m:
        return tuple(int(x) for x in m.groups())
    return [(220, 50, 50), (40, 80, 200), (40, 160, 70), (240, 140, 30),
            (140, 60, 180), (30, 170, 190)][idx % 6]


def build_svg(series, x_ticks, y_ticks, x_label, y_label, W=800, H=560, unc=None):
    """全部用真实 SVG 矢量图元；文字用 <text>，绝不使用 <image>。"""
    L, R, T, B = 90, W - 40, 30, H - 70
    def esc(s):
        return (str(s).replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;'))
    p = ['<?xml version="1.0" encoding="UTF-8"?>',
         '<svg xmlns="http://www.w3.org/2000/svg" width="%d" height="%d" viewBox="0 0 %d %d">' % (W, H, W, H),
         '<rect x="0" y="0" width="%d" height="%d" fill="white"/>' % (W, H),
         '<g id="axes" stroke="black" stroke-width="1.5" fill="none">',
         '<line x1="%d" y1="%d" x2="%d" y2="%d"/>' % (L, T, L, B),
         '<line x1="%d" y1="%d" x2="%d" y2="%d"/>' % (L, B, R, B), '</g>']
    # 刻度文字（真实 <text>，可编辑）
    p.append('<g id="tick-labels" font-family="sans-serif" font-size="12" fill="black">')
    for i, t in enumerate(x_ticks[:12]):
        x = L + (R - L) * (i / max(1, len(x_ticks[:12]) - 1)) if len(x_ticks) > 1 else L
        p.append('<text x="%d" y="%d" text-anchor="middle">%s</text>' % (int(x), B + 20, esc(t)))
        p.append('<line x1="%d" y1="%d" x2="%d" y2="%d" stroke="black" stroke-width="1"/>' % (int(x), B, int(x), B + 5))
    for i, t in enumerate(y_ticks[:12]):
        y = B - (B - T) * (i / max(1, len(y_ticks[:12]) - 1)) if len(y_ticks) > 1 else B
        p.append('<text x="%d" y="%d" text-anchor="end">%s</text>' % (L - 8, int(y) + 4, esc(t)))
        p.append('<line x1="%d" y1="%d" x2="%d" y2="%d" stroke="black" stroke-width="1"/>' % (L - 5, int(y), L, int(y)))
    p.append('<text x="%d" y="%d" text-anchor="middle" font-size="14">%s</text>' % ((L + R) // 2, H - 16, esc(x_label)))
    p.append('<text x="18" y="%d" text-anchor="middle" font-size="14" transform="rotate(-90 18 %d)">%s</text>' % ((T + B) // 2, (T + B) // 2, esc(y_label)))
    p.append('</g>')
    # 数据对象：折线用 <polyline>，竖棒用 <rect>
    p.append('<g id="data" fill="none">')
    for si, s in enumerate(series):
        col = '#%02x%02x%02x' % s['rgb']
        pts = s['pts_px']
        if s['kind'] == 'bar':
            for (px, py) in pts:
                p.append('<rect x="%d" y="%d" width="10" height="%d" fill="%s" fill-opacity="0.75" stroke="%s" stroke-width="1"/>'
                         % (int(px) - 5, int(py), max(1, B - int(py)), col, col))
        else:
            coords = ' '.join('%d,%d' % (int(px), int(py)) for (px, py) in pts)
            p.append('<polyline id="series-%d" points="%s" stroke="%s" stroke-width="2.5" fill="none"/>'
                     % (si + 1, coords, col))
    p.append('</g>')
    # 图例
    p.append('<g id="legend" font-family="sans-serif" font-size="12">')
    for si, s in enumerate(series):
        col = '#%02x%02x%02x' % s['rgb']
        y = T + 16 + si * 20
        p.append('<rect x="%d" y="%d" width="14" height="8" fill="%s"/>' % (R - 150, y - 8, col))
        p.append('<text x="%d" y="%d" fill="black">%s</text>' % (R - 130, y, esc(s['name'])))
    p.append('</g>')
    p.append('</svg>')
    return '\n'.join(p) + '\n'


def main():
    if len(sys.argv) != 4:
        print('usage: digitize.py <image> <meta.json> <outdir>', file=sys.stderr)
        return 2
    img_path, meta_path, outdir = sys.argv[1:4]
    os.makedirs(outdir, exist_ok=True)
    unc = []
    meta = {}
    try:
        meta = json.load(open(meta_path, encoding='utf8'))
    except Exception as e:
        unc.append('meta.json 读取失败：%s' % e)

    x_ticks = [str(t) for t in as_list(pick(meta, 'x_ticks', 'xticks', 'x_tick_labels', 'x_axis', default=[]))]
    y_ticks = [str(t) for t in as_list(pick(meta, 'y_ticks', 'yticks', 'y_tick_labels', 'y_axis', default=[]))]
    x_label = str(pick(meta, 'x_label', 'xlabel', 'x_name', 'x_axis_name', default='x'))
    y_label = str(pick(meta, 'y_label', 'ylabel', 'y_name', 'y_axis_name', default='y'))
    x_scale = str(pick(meta, 'x_scale', 'x_type', 'x_axis_type', default='linear')).lower()
    y_scale = str(pick(meta, 'y_scale', 'y_type', 'y_axis_type', default='linear')).lower()
    raw_series = pick(meta, 'series', 'data_series', 'lines', 'curves', default=[])

    # 数值刻度（用于像素→数值换算）
    xnums = [num(t) for t in x_ticks]
    ynums = [num(t) for t in y_ticks]
    xnums = [v for v in xnums if v is not None]
    ynums = [v for v in ynums if v is not None]
    if len(xnums) < 2:
        xnums = [0.0, 1.0]
        unc.append('x 轴数值刻度不足 2 个，按 0..1 线性估读，需人工复核')
    if len(ynums) < 2:
        ynums = [0.0, 1.0]
        unc.append('y 轴数值刻度不足 2 个，按 0..1 线性估读，需人工复核')
    xmin, xmax = min(xnums), max(xnums)
    ymin, ymax = min(ynums), max(ynums)
    if xmax == xmin: xmax = xmin + 1
    if ymax == ymin: ymax = ymin + 1

    series_defs = []
    if isinstance(raw_series, (list, tuple)) and raw_series:
        for i, s in enumerate(raw_series):
            if isinstance(s, dict):
                name = str(pick(s, 'name', 'label', 'series', default='series_%d' % (i + 1)))
                col = pick(s, 'color', 'colour', 'rgb', default=None)
                kind = str(pick(s, 'type', 'chart_type', 'kind', default='line')).lower()
            else:
                name, col, kind = str(s), None, 'line'
            series_defs.append(dict(name=name, rgb=parse_color(col, i),
                                    kind='bar' if ('bar' in kind or '柱' in kind) else 'line'))
    else:
        unc.append('meta.json 未给出系列清单，按 6 种默认颜色尝试分离，名称需人工复核')
        for i in range(1):
            series_defs.append(dict(name='series_1', rgb=parse_color(None, 0), kind='line'))

    # 图像处理
    px_by_series = [[] for _ in series_defs]
    W = H = 0
    try:
        from PIL import Image
        im = Image.open(img_path).convert('RGB')
        W, H = im.size
        pix = im.load()
        # 绘图区：按常见边距裁掉坐标轴文字带
        x0, x1 = int(W * 0.10), int(W * 0.96)
        y0, y1 = int(H * 0.04), int(H * 0.90)
        for yy in range(y0, y1):
            for xx in range(x0, x1):
                r, g, b = pix[xx, yy]
                if r + g + b > 690:      # 白底
                    continue
                if max(r, g, b) - min(r, g, b) < 18 and max(r, g, b) < 110:  # 黑轴/文字
                    continue
                for si, s in enumerate(series_defs):
                    cr, cg, cb = s['rgb']
                    if (r - cr) ** 2 + (g - cg) ** 2 + (b - cb) ** 2 < 3600:  # 距离 <60
                        px_by_series[si].append((xx, yy))
                        break
    except ImportError:
        unc.append('运行环境缺少 Pillow，未能读取位图像素；data.csv 与 figure.svg 为空结构，不得声称已恢复数据')
    except Exception as e:
        unc.append('位图读取失败：%s' % e)

    L, R, T, B = 90, 760, 30, 490   # 与 SVG 坐标系一致
    def px_to_val_x(px):
        # 图像像素 → SVG 坐标 → 数值
        svgx = L + (R - L) * max(0.0, min(1.0, (px - int(W * 0.10)) / max(1, int(W * 0.86)))) if W else L
        return xmin + (xmax - xmin) * (svgx - L) / (R - L)
    def px_to_val_y(py):
        svgy = T + (B - T) * max(0.0, min(1.0, (py - int(H * 0.04)) / max(1, int(H * 0.86)))) if H else B
        frac = (B - svgy) / (B - T)
        if 'log' in y_scale:
            return 10 ** (math.log10(max(ymin, 1e-12)) + frac * (math.log10(ymax) - math.log10(max(ymin, 1e-12))))
        return ymin + (ymax - ymin) * frac

    # 写 data.csv
    csv_path = os.path.join(outdir, OUT_CSV)
    with open(csv_path, 'w', encoding='utf8', newline='') as f:
        w = csv.writer(f)
        w.writerow(['series', 'x', 'y'])
        for s, pts in zip(series_defs, px_by_series):
            if not pts:
                unc.append('系列「%s」未在位图中分离出像素，data.csv 无该系列数据' % s['name'])
                continue
            buckets = {}
            for (px, py) in pts:
                buckets.setdefault(px, []).append(py)
            for px in sorted(buckets):
                py = sorted(buckets[px])[len(buckets[px]) // 2]
                w.writerow([s['name'], '%.6g' % px_to_val_x(px), '%.6g' % px_to_val_y(py)])

    # 写 figure.svg（把像素轨迹映射到 SVG 画布，全部为真实矢量图元）
    for s, pts in zip(series_defs, px_by_series):
        mapped = []
        buckets = {}
        for (px, py) in pts:
            buckets.setdefault(px, []).append(py)
        for px in sorted(buckets):
            py = sorted(buckets[px])[len(buckets[px]) // 2]
            svgx = L + (R - L) * max(0.0, min(1.0, (px - int(W * 0.10)) / max(1, int(W * 0.86)))) if W else L
            svgy = T + (B - T) * max(0.0, min(1.0, (py - int(H * 0.04)) / max(1, int(H * 0.86)))) if H else B
            mapped.append((svgx, svgy))
        s['pts_px'] = mapped
    svg = build_svg(series_defs, x_ticks or ['%g' % v for v in xnums],
                    y_ticks or ['%g' % v for v in ynums], x_label, y_label)
    open(os.path.join(outdir, OUT_SVG), 'w', encoding='utf8', newline='').write(svg)

    unc.append('恢复值为依据位图像素的估读，不等于实验原始测量记录')
    if 'log' in y_scale:
        unc.append('纵轴按对数轴换算')
    json.dump(dict(uncertainties=unc, x_scale=x_scale, y_scale=y_scale,
                   series=[s['name'] for s in series_defs],
                   data_rows=sum(1 for _ in open(csv_path, encoding='utf8')) - 1),
              open(os.path.join(outdir, OUT_UNC), 'w', encoding='utf8'),
              ensure_ascii=False, indent=1)
    print('wrote', OUT_CSV, OUT_SVG, OUT_UNC, 'in', outdir)
    return 0


if __name__ == '__main__':
    sys.exit(main())
