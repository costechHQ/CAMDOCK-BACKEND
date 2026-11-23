#!/usr/bin/env python3
"""Animated kinetic captions on a green screen, from audio (+ optional script).

  python3 captions.py --audio a.mp3 --script script.txt --style orquma --track -40 --glow 0.5 --out out/name
Writes out/name.ass and out/name.mp4 (green background, audio included).
Styles: orquma | anton | pinkwhite.  Tracking is in 1/1000 em (editor units): -40 = -0.04 em.
"""
import argparse, json, os, re, subprocess, difflib, sys
import numpy as np
from PIL import ImageFont

INTER = "/usr/share/fonts/opentype/inter/"
HERE = os.path.dirname(os.path.abspath(__file__))
ANTON = os.path.join(HERE, "fonts", "Anton-Regular.ttf")
STOP = set("a an the of to and or but in on at for with from by as is it its it's that this these those i you your we our us me my be are was were am so just not no then there here who what which than into about up out do does did have has had will can could should would more even some very".split())
WEAK = set("ever much more something somehow quite exactly really still always again very many other first left right put".split())
KEYS = {"dreams", "potentials", "truth", "direction", "discipline", "honest", "transformation", "orquma", "okuma", "renewing", "bible", "movement", "growth", "faith", "motivation", "yourself", "romans"}

def norm(t): return re.sub(r"[^a-z0-9]", "", t.lower())
def ts(t): t = max(t, 0); return f"{int(t//3600)}:{int(t%3600//60):02d}:{t%60:05.2f}"
def esc(s): return s.replace("{", "(").replace("}", ")")

def transcribe(audio):
    raw = "/tmp/_cap_audio.raw"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", audio, "-ac", "1", "-ar", "16000", "-f", "f32le", raw], check=True)
    from faster_whisper import WhisperModel   # downloads model once (needs huggingface.co + cas-*.hf.co hosts)
    m = WhisperModel("small", device="cpu", compute_type="int8")
    segs, _ = m.transcribe(np.fromfile(raw, dtype=np.float32), word_timestamps=True, vad_filter=True)
    return [{"w": w.word.strip(), "s": w.start, "e": w.end} for s in segs for w in s.words]

def align(script_words, asr):
    sn = [norm(w) for w in script_words]; an = [norm(w["w"]) for w in asr]
    T = [None] * len(sn)
    sm = difflib.SequenceMatcher(None, sn, an, autojunk=False)
    for a, b, n in sm.get_matching_blocks():
        for k in range(n): T[a+k] = (asr[b+k]["s"], asr[b+k]["e"])
    i = 0
    while i < len(T):                      # interpolate words ASR missed/misheard
        if T[i] is None:
            j = i
            while j < len(T) and T[j] is None: j += 1
            t0 = T[i-1][1] if i else 0.0
            t1 = T[j][0] if j < len(T) else t0 + 0.4*(j-i)
            if t1 <= t0: t1 = t0 + 0.25*(j-i)
            st = (t1-t0)/(j-i)
            for k in range(i, j): T[k] = (t0+st*(k-i), t0+st*(k-i+1))
            i = j
        else: i += 1
    for k in range(1, len(T)):             # monotonic
        s, e = T[k]; ps, _ = T[k-1]
        s = max(s, ps); e = max(e, s+0.08); T[k] = (s, e)
    n_ok = sum(n for _, _, n in sm.get_matching_blocks())
    print(f"aligned {n_ok}/{len(sn)} script words directly; rest interpolated")
    return [{"w": w, "s": T[k][0], "e": T[k][1]} for k, w in enumerate(script_words)]

HDR = """[Script Info]
ScriptType: v4.00+
PlayResX: {W}
PlayResY: {H}
WrapStyle: 2
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name,Fontname,Fontsize,PrimaryColour,SecondaryColour,OutlineColour,BackColour,Bold,Italic,Underline,StrikeOut,ScaleX,ScaleY,Spacing,Angle,BorderStyle,Outline,Shadow,Alignment,MarginL,MarginR,MarginV,Encoding
Style: Cap,{F},60,&H00FFFFFF,&H00FFFFFF,&H00FFFFFF,&H00000000,0,0,0,0,100,100,0,0,1,0,0,4,0,0,0,1
Style: Glow,{F},60,&HFFFFFFFF,&H00FFFFFF,&H00FFFFFF,&H00000000,0,0,0,0,100,100,0,0,1,{BORD},0,4,0,0,0,1

[Events]
Format: Layer,Start,End,Style,Name,MarginL,MarginR,MarginV,Effect,Text
"""

def pick_heroes(words, win=7, minlen=5):
    heroes = set()
    for i in range(0, len(words), win):
        c = [w for w in words[i:i+win] if norm(w["w"]) not in STOP and norm(w["w"]) not in WEAK and len(norm(w["w"])) >= minlen]
        if c: heroes.add(id(max(c, key=lambda w: len(norm(w["w"])))))
    return heroes

def style_orquma(words, track, glow, W, H):
    """Template look: blocks of 1-3 lines, small filler / medium / big bold hero word, word-by-word fade-in, soft glow."""
    SZ = {"f": 54, "n": 74, "h": 122}; MAXW = int(W*0.72); X, Y = int(W*0.14), int(H*0.552)
    fn = {k: ImageFont.truetype(INTER+f, 100) for k, f in (("n", "Inter-SemiBold.otf"), ("h", "Inter-ExtraBold.otf"))}
    wid = lambda t, sz, k: fn[k].getlength(t)*sz/100 + track*sz*len(t)
    blocks, cur = [], []
    for w in words:
        if cur and (w["s"]-cur[-1]["e"] > 0.45 or len(cur) >= 7): blocks.append(cur); cur = []
        cur.append(w)
        if re.search(r"[.,;:?!]$", w["w"]) and len(cur) >= 3: blocks.append(cur); cur = []
    if cur: blocks.append(cur)
    ev, gl = [], []
    for bi, b in enumerate(blocks):
        heroes = pick_heroes(b, win=len(b), minlen=4)
        if len(b) >= 6 and heroes:
            i0 = next(i for i, w in enumerate(b) if id(w) in heroes)
            extra = [w for i, w in enumerate(b) if abs(i-i0) >= 3 and norm(w["w"]) not in STOP | WEAK and len(norm(w["w"])) >= 5]
            if extra: heroes.add(id(max(extra, key=lambda w: len(norm(w["w"])))))
        for w in b: w["k"] = "h" if id(w) in heroes else ("f" if norm(w["w"]) in STOP else "n")
        wd = lambda w: wid(w["w"]+" ", SZ[w["k"]], "h" if w["k"] == "h" else "n")
        total = sum(wd(w) for w in b); nl = max(1, min(3, round(total/(MAXW*0.75)+0.2))); tgt = total/nl
        lines, acc = [[]], 0
        for w in b:
            if lines[-1] and ((acc+wd(w)*0.5 > tgt and len(lines) < nl) or (acc+wd(w) > MAXW and len(lines) < 3)): lines.append([]); acc = 0
            lines[-1].append(w); acc += wd(w)
        st = b[0]["s"]; nxt = blocks[bi+1][0]["s"] if bi+1 < len(blocks) else b[-1]["e"]+1
        en = max(min(b[-1]["e"]+0.35, nxt) if nxt > b[-1]["e"] else b[-1]["e"]+0.2, b[-1]["e"]+0.05); dur = int((en-st)*1000)
        def build(g):
            out = []
            for L in lines:
                seg = []
                for w in L:
                    a = int((w["s"]-st)*1000); sz = SZ[w["k"]]; f = "Inter ExtraBold" if w["k"] == "h" else "Inter SemiBold"; sp = round(track*sz, 1)
                    base = f"\\fn{f}\\fs{sz}\\fsp{sp}"
                    seg.append("{"+base+(f"\\3a&HFF&\\t({a},{a+140},\\3a&H{glow_alpha:02X}&)" if g else f"\\1a&HFF&\\fscx90\\fscy90\\t({a},{a+140},\\1a&H00&\\fscx100\\fscy100)")+"}"+esc(w["w"]))
                out.append(" ".join(seg))
            return "\\N".join(out)
        pos = f"\\an4\\pos({X},{Y})"
        ev.append(f"Dialogue: 1,{ts(st)},{ts(en)},Cap,,0,0,0,,{{{pos}\\bord0\\shad0\\fad(0,70)}}{build(False)}")
        gl.append(f"Dialogue: 0,{ts(st)},{ts(en)},Glow,,0,0,0,,{{\\blur{max(2,int(2+8*glow))}{pos}\\fad(0,70)}}{build(True)}")
    return ("Inter SemiBold", gl if glow > 0 else []) , ev

def style_anton(words, track, W, H):
    """One word at a time, centred, Anton, red larger hero words, quick pop."""
    BASE, HERO, MAXW = 250, 1.22, int(W*0.87)
    f = ImageFont.truetype(ANTON, 100); heroes = pick_heroes(words); ev = []
    for i, w in enumerate(words):
        st = w["s"]; nxt = words[i+1]["s"] if i+1 < len(words) else w["e"]+0.5
        en = max(min(nxt, w["e"]+0.35) if nxt-w["e"] < 0.35 else w["e"]+0.3, st+0.12)
        hero = id(w) in heroes; sz = BASE*(HERO if hero else 1)
        wpx = f.getlength(w["w"])*sz/100 + track*sz*len(w["w"]); sz = int(sz*min(1, MAXW/wpx))
        col = "&H000000E6&" if hero else "&H00FFFFFF&"
        tag = f"\\an5\\pos({W//2},{int(H*0.6)})\\fnAnton\\fs{sz}\\fsp{round(track*sz,1)}\\1c{col}\\fscx72\\fscy72\\alpha&HFF&\\t(0,60,\\alpha&H00&)\\t(0,100,\\fscx108\\fscy108)\\t(100,190,\\fscx100\\fscy100)\\shad3\\4a&H90&"
        ev.append(f"Dialogue: 0,{ts(st)},{ts(en)},Cap,,0,0,0,,{{{tag}}}{esc(w['w'])}")
    return ("Anton", []), ev

def style_pinkwhite(words, track, W, H):
    """Phrases of 1-3 words, bold Inter, magenta UPPERCASE emphasis words, word pop, upward drift."""
    ph, cur = [], []
    for w in words:
        if cur and (w["s"]-cur[-1]["e"] > 0.35 or len(cur) >= 3 or sum(len(x["w"]) for x in cur)+len(w["w"]) > 14): ph.append(cur); cur = []
        cur.append(w)
        if re.search(r"[.,?!]$", w["w"]): ph.append(cur); cur = []
    if cur: ph.append(cur)
    ev = []
    for i, p in enumerate(ph):
        st = p[0]["s"]; nxt = ph[i+1][0]["s"] if i+1 < len(ph) else p[-1]["e"]+0.5
        en = max(min(max(p[-1]["e"]+0.05, st+0.3), nxt+0.02) if nxt-p[-1]["e"] < 0.4 else p[-1]["e"]+0.35, p[-1]["e"]+0.02); dur = int((en-st)*1000); parts = []
        for w in p:
            a = int((w["s"]-st)*1000); k = norm(w["w"]); emph = k in KEYS; big = 150 if emph else 118
            col = "\\1c&H00E600E6&" if emph else "\\1c&HFFFFFF&"
            parts.append("{\\alpha&HFF&"+col+f"\\fsp{round(track*big,1)}\\fs{int(big*0.55)}\\t({a},{a},\\alpha&H00&)\\t({a},{a+110},\\fs{int(big*1.12)})\\t({a+110},{a+210},\\fs{big})"+"}"+esc(w["w"].upper() if emph else w["w"]))
        y0 = int(H*0.59)
        ev.append(f"Dialogue: 0,{ts(st)},{ts(en)},Cap,,0,0,0,,{{\\an5\\move({W//2},{y0+22},{W//2},{y0-14},0,{dur})\\bord0\\shad4}}{' '.join(parts)}")
    return ("Inter ExtraBold", []), ev

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--audio", required=True); ap.add_argument("--script"); ap.add_argument("--style", default="orquma", choices=["orquma", "anton", "pinkwhite"])
    ap.add_argument("--track", type=float, default=None, help="tracking in 1/1000 em, e.g. -40")
    ap.add_argument("--glow", type=float, default=0.5, help="orquma glow strength 0 (off) .. 1 (strong)")
    ap.add_argument("--res", default="1080x1920"); ap.add_argument("--fps", type=int, default=30); ap.add_argument("--out", required=True)
    a = ap.parse_args(); W, H = map(int, a.res.split("x"))
    track = (a.track if a.track is not None else {"orquma": -40, "anton": -20, "pinkwhite": -20}[a.style]) / 1000
    asr = transcribe(a.audio)
    words = align(open(a.script).read().split(), asr) if a.script else asr
    glow_alpha = int(0xFF - (0xFF-0x90)*a.glow) if a.style == "orquma" else 0
    if a.style == "orquma": (fam, gl), ev = style_orquma(words, track, a.glow, W, H)
    elif a.style == "anton": (fam, gl), ev = style_anton(words, track, W, H)
    else: (fam, gl), ev = style_pinkwhite(words, track, W, H)
    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
    open(a.out+".ass", "w").write(HDR.format(W=W, H=H, F=fam, BORD=max(2, int(2+6*a.glow))) + "\n".join(gl+ev) + "\n")
    dur = float(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", a.audio]))
    fd = "/tmp/_capfonts"; os.makedirs(fd, exist_ok=True)      # ffmpeg takes one fontsdir: link Inter + Anton together
    for src in [INTER+f for f in os.listdir(INTER)] + [ANTON]:
        dst = os.path.join(fd, os.path.basename(src))
        if not os.path.exists(dst): os.symlink(src, dst)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"color=c=0x00FF00:s={W}x{H}:r={a.fps}", "-i", a.audio,
        "-vf", f"ass={a.out}.ass:fontsdir={fd}", "-t", f"{dur:.2f}", "-c:v", "libx264", "-preset", "fast", "-crf", "14", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k", "-shortest", a.out+".mp4"], check=True)
    print("wrote", a.out+".mp4", a.out+".ass")
