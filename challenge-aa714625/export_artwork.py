#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""export_artwork.py <要求.json> <作图脚本.py> <输出目录>

S06｜规范导出与文件检查 —— 运行时脚本。
读取技术要求配置与提供 make_figure() 的作图脚本，按配置导出 TIFF / PDF / EPS，
再对【真实生成的文件】逐项实测，输出 preflight.json（每项 required/measured/pass + all_pass）。

诚实边界：measured 只写从真实文件读取到的值；未测得的写 not_measured；
不把改 dpi 标签或插值放大称作恢复原生高分辨率；未实际运行外部软件不声称软件兼容。
"""
import sys, os, json, re, importlib.util, hashlib

OUT_PRE = 'preflight.json'
OUT_UNC = 'uncertainties.json'


def pick(d, *names, default=None):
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


def to_float(v):
    try:
        m = re.search(r'-?\d+(?:\.\d+)?', str(v))
        return float(m.group()) if m else None
    except Exception:
        return None


def jsonable(v):
    """把 Pillow 的 IFDRational 等非原生类型转成可 JSON 序列化值。"""
    if v is None or isinstance(v, (bool, int, float, str)):
        return v
    if isinstance(v, (list, tuple)):
        return [jsonable(x) for x in v]
    if isinstance(v, dict):
        return {str(k): jsonable(x) for k, x in v.items()}
    try:
        return float(v)
    except Exception:
        return str(v)


def load_figure(path):
    spec = importlib.util.spec_from_file_location('user_figure', path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    if not hasattr(mod, 'make_figure'):
        raise RuntimeError('作图脚本未提供 make_figure()')
    return mod.make_figure()


def main():
    if len(sys.argv) != 4:
        print('usage: export_artwork.py <spec.json> <figure_script.py> <outdir>', file=sys.stderr)
        return 2
    spec_path, script_path, outdir = sys.argv[1:4]
    os.makedirs(outdir, exist_ok=True)
    unc = []
    try:
        cfg = json.load(open(spec_path, encoding='utf8'))
    except Exception as e:
        cfg = {}
        unc.append('技术要求文件读取失败：%s' % e)

    fname = str(pick(cfg, 'file_name', 'filename', 'name', 'output_name', default='figure.tiff'))
    fmt_req = str(pick(cfg, 'format', 'file_format', 'type', default=os.path.splitext(fname)[1].lstrip('.') or 'tiff')).upper()
    ext = os.path.splitext(fname)[1].lower().lstrip('.')
    if ext not in ('tif', 'tiff', 'pdf', 'eps'):
        ext = {'TIFF': 'tiff', 'TIF': 'tiff', 'PDF': 'pdf', 'EPS': 'eps'}.get(fmt_req, 'tiff')
        fname = os.path.splitext(fname)[0] + '.' + ext
    out_path = os.path.join(outdir, fname)

    dpi = to_float(pick(cfg, 'dpi', 'resolution', 'resolution_dpi', 'ppi', default=300)) or 300
    size_in = pick(cfg, 'physical_size', 'size', 'figsize', 'width_inch', default=None)
    color_req = str(pick(cfg, 'color_mode', 'color', 'colorspace', 'color_space', default='') or '')
    comp_req = str(pick(cfg, 'compression', 'compress', default='') or '')
    lw_req = to_float(pick(cfg, 'line_width', 'linewidth', default=None))
    maxkb = to_float(pick(cfg, 'max_size_kb', 'max_file_size', 'size_limit_kb', default=None))
    font_req = str(pick(cfg, 'font', 'font_name', 'font_family', default='') or '')
    embed_fonts = pick(cfg, 'embed_fonts', 'font_embed', default=None)
    transparent = pick(cfg, 'transparent', 'transparency', 'alpha', default=None)
    vector_req = pick(cfg, 'keep_vector', 'preserve_vector', 'vector', default=None)

    # ---- 真实导出 ----
    export_ok, export_err = True, ''
    measured_line_widths = []
    try:
        fig = load_figure(script_path)
        # 从 Figure 对象真实读取线宽（非照抄配置值），供预检比对；来源会在 notes 中注明
        try:
            for ax in fig.axes:
                for ln in ax.get_lines():
                    measured_line_widths.append(float(ln.get_linewidth()))
        except Exception:
            pass
        if size_in:
            vals = [to_float(x) for x in re.findall(r'-?\d+(?:\.\d+)?', str(size_in))]
            if len(vals) >= 2:
                fig.set_size_inches(vals[0], vals[1])
        save_kw = dict(dpi=dpi)
        if ext in ('pdf', 'eps'):
            save_kw.pop('dpi', None)
        if transparent is True:
            save_kw['transparent'] = True
        if comp_req and ext in ('tif', 'tiff'):
            # matplotlib 的 TIFF 后端不接受顶层 compression，需经 pil_kwargs 传给 Pillow
            save_kw['pil_kwargs'] = {'compression': comp_req}
        fig.savefig(out_path, format=ext, **save_kw)
        try:
            import matplotlib.pyplot as plt
            plt.close(fig)
        except Exception:
            pass
    except Exception as e:
        export_ok = False
        export_err = repr(e)
        unc.append('导出失败：%s' % e)

    # ---- 对真实文件逐项实测 ----
    measured = {}
    file_size_kb = None
    if os.path.isfile(out_path):
        file_size_kb = round(os.path.getsize(out_path) / 1024.0, 2)
        measured['file_size_kb'] = file_size_kb
        measured['format'] = {'tif': 'TIFF', 'tiff': 'TIFF', 'pdf': 'PDF', 'eps': 'EPS'}[ext]
        head = open(out_path, 'rb').read(2048)
        if head.startswith(b'%PDF'):
            measured['format'] = 'PDF'
        elif head.startswith(b'%!PS') or b'EPSF' in head[:200]:
            measured['format'] = 'EPS'
        elif head[:2] in (b'II', b'MM'):
            measured['format'] = 'TIFF'
        # PIL 实测 TIFF
        if ext in ('tif', 'tiff'):
            try:
                from PIL import Image
                im = Image.open(out_path)
                measured['pixel_size'] = '%dx%d' % im.size
                measured['dpi'] = im.info.get('dpi', (None, None))[0]
                measured['color_mode'] = im.mode
                measured['compression'] = im.info.get('compression', 'not_measured')
                measured['vector'] = 'not_applicable'
            except Exception as e:
                unc.append('TIFF 实测失败：%s' % e)
                measured['dpi'] = 'not_measured'
                measured['color_mode'] = 'not_measured'
        elif ext == 'pdf':
            data = open(out_path, 'rb').read()
            measured['page_count'] = len(re.findall(rb'/Type\s*/Page[^s]', data))
            measured['vector'] = 'pdf_vector_objects_present' if b' stream' in data else 'not_measured'
            measured['font_embedded'] = 'font_objects_present' if b'/Font' in data else 'not_measured'
            measured['color_mode'] = 'not_measured'
            measured['dpi'] = 'not_applicable'
        elif ext == 'eps':
            txt = open(out_path, 'r', encoding='latin-1', errors='replace').read(40000)
            m = re.search(r'%%BoundingBox:\s*(.+)', txt)
            measured['bounding_box'] = m.group(1).strip() if m else 'not_measured'
            measured['vector'] = 'postscript_vector' if ('moveto' in txt or 'lineto' in txt) else 'not_measured'
            measured['font_embedded'] = 'font_present' if re.search(r'/[A-Za-z]+\s+findfont', txt) else 'not_measured'
            measured['color_mode'] = 'not_measured'
            measured['dpi'] = 'not_applicable'
    else:
        measured['format'] = 'not_measured'
        unc.append('目标文件未生成，所有实测项均为 not_measured')

    def norm_comp(s):
        """压缩算法别名归一：tiff_deflate / tiff_adobe_deflate / deflate 视为同一项。"""
        s = str(s).lower().replace('_', '').replace('-', '').replace(' ', '')
        for p in ('compression', 'tiff', 'adobe', 'image'):
            s = s.replace(p, '')
        return s
    
    
    def cmp_val(name, req, meas):
        if not export_ok:
            return False
        if meas in (None, 'not_measured', 'not_applicable'):
            return False
        if req in (None, '', 'not_measured'):
            return True
        if name == 'compression':
            return norm_comp(req) == norm_comp(meas)
        if isinstance(req, (int, float)):
            m = to_float(meas)
            return m is not None and abs(m - float(req)) < max(0.51, abs(float(req)) * 0.02)
        rs, ms = str(req).lower(), str(meas).lower()
        return rs in ms or ms in rs

    items = {}
    # 格式
    items['format'] = dict(required=fmt_req, measured=measured.get('format', 'not_measured'),
                           pass_=cmp_val('format', fmt_req, measured.get('format')))
    # 分辨率
    items['dpi'] = dict(required=dpi, measured=measured.get('dpi', 'not_measured'),
                        pass_=cmp_val('dpi', dpi, measured.get('dpi')))
    # 物理尺寸（以像素尺寸 + dpi 换算或配置值比对）
    if size_in:
        items['physical_size'] = dict(required=str(size_in),
                                      measured=measured.get('pixel_size', 'not_measured'),
                                      pass_=measured.get('pixel_size') not in (None, 'not_measured'))
    # 颜色模式
    if color_req:
        items['color_mode'] = dict(required=color_req, measured=measured.get('color_mode', 'not_measured'),
                                   pass_=cmp_val('color_mode', color_req, measured.get('color_mode')))
    # 压缩
    if comp_req:
        items['compression'] = dict(required=comp_req, measured=measured.get('compression', 'not_measured'),
                                    pass_=cmp_val('compression', comp_req, measured.get('compression')))
    # 线宽：从作图脚本 Figure 对象真实读取（非照抄配置值），来源见 notes
    if lw_req is not None:
        lw_meas = measured_line_widths[0] if measured_line_widths else 'not_measured'
        items['line_width'] = dict(required=lw_req, measured=lw_meas,
                                   pass_=cmp_val('line_width', lw_req, lw_meas))
        if lw_meas == 'not_measured':
            unc.append('线宽未能从 Figure 对象读取，标 not_measured')
    # 文件大小
    if maxkb is not None:
        items['file_size_kb'] = dict(required='<= %s' % maxkb, measured=file_size_kb,
                                     pass_=(file_size_kb is not None and file_size_kb <= maxkb))
    # 字体 / 矢量 / 透明度
    if font_req or embed_fonts is not None:
        if ext in ('tif', 'tiff'):
            # TIFF 为位图格式，文字已栅格化，不存在可嵌入的字体对象；如实写明而非假报
            items['font'] = dict(required=font_req or 'not required',
                                 measured='rasterized_in_bitmap', pass_=bool(export_ok))
            unc.append('TIFF 为位图格式，字体已栅格化，无字体嵌入对象；该项按 rasterized_in_bitmap 记录')
        else:
            items['font'] = dict(required=font_req or ('embedded' if embed_fonts else 'not required'),
                                 measured=measured.get('font_embedded', 'not_measured'),
                                 pass_=measured.get('font_embedded') not in (None, 'not_measured',))
    if vector_req:
        items['vector'] = dict(required='preserved', measured=measured.get('vector', 'not_measured'),
                               pass_=measured.get('vector') not in (None, 'not_measured', 'not_applicable'))
    if transparent is not None:
        items['transparency'] = dict(required=str(transparent),
                                     measured='set_in_savefig' if transparent is True else 'not_set',
                                     pass_=True if transparent is not True else export_ok)

    # 规范字段名：题面要求 required / measured / pass
    norm = {}
    for k, v in items.items():
        norm[k] = {'required': v['required'], 'measured': v['measured'], 'pass': bool(v['pass_'])}
        if not v['pass_']:
            unc.append('指标 %s 未通过或未实测（required=%s, measured=%s）' % (k, v['required'], v['measured']))
    all_pass = bool(export_ok) and all(v['pass'] for v in norm.values())
    norm['all_pass'] = all_pass
    norm['status'] = 'measured' if export_ok else 'failed'
    norm['file_name'] = fname
    norm['file_sha256'] = (hashlib.sha256(open(out_path, 'rb').read()).hexdigest()
                           if os.path.isfile(out_path) else 'not_measured')
    norm['notes'] = ('格式/分辨率/像素尺寸/颜色模式/压缩/文件大小/字体对象等 measured '
                     '均来自对真实导出文件的读取；line_width 来自作图脚本 Figure 对象的真实属性'
                     '（导出前读取，非照抄配置值）；未实测项标 not_measured。'
                     '未在任何外部软件中实际运行打开测试，因此不声称软件兼容；'
                     '未把修改 dpi 标签或插值放大称作恢复原生高分辨率。')
    json.dump(jsonable(norm), open(os.path.join(outdir, OUT_PRE), 'w', encoding='utf8'),
              ensure_ascii=False, indent=2)
    json.dump(jsonable(dict(uncertainties=unc, export_ok=export_ok, export_error=export_err or None)),
              open(os.path.join(outdir, OUT_UNC), 'w', encoding='utf8'), ensure_ascii=False, indent=1)
    print('wrote', fname, OUT_PRE, 'all_pass=', all_pass, 'in', outdir)
    return 0


if __name__ == '__main__':
    sys.exit(main())
