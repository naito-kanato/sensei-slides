"""動かせる図（答えの W/ans/<名前>.js。W＝<回の作業フォルダ>/質問回答）を、画面なしのブラウザ（Edge か Chrome）で描かせて確かめる
（書き方は references/jsfig.md）。

    python jsfig_check.py <work>/質問回答 名前 [名前 …]     名前は ans/<名前>.js の <名前>
    python jsfig_check.py <work>/質問回答                    ans/*.js を全部
    （回の作業フォルダ _work/<名前> を渡しても、その下の 質問回答 を見る）

すること:
    - 文法の誤り・描くときの例外を拾う（✘。どのファイルの何行目か）
    - つまみを端から端まで動かして描き、数にならない座標（NaN）・14pt 未満の文字・図の外に出たラベルを数える（WARN）
    - 止まった図 ans/<名前>.png を作る（つまみが最初の値のときの絵。スクリプトが動かないときにページが出す図。answers_add.py の fig）
    - 確認用の一覧 ans/_js_<名前>.jpg を作る（つまみを変えた数コマ。画像を開いて、重なり・切れ・向きを見る）
ブラウザが見つからないときは、その旨を出して止まる（終了コード 2。原稿のページを開いて、図を目で確かめる）。
✘ があれば終了コード 1。
"""
from __future__ import annotations

import argparse
import base64
import html
import io
import json
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import livelib  # noqa: E402

LIB = Path(__file__).resolve().parent.parent / "assets" / "jsfig.js"
BROWSERS = [
    r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
    r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
    r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
    "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge",
]
MIN_FONT = 14      # figkit.MIN_FONT と同じ（図の文字の下限）
NO_BROWSER = 2     # ブラウザが無いときの終了コード

RUNNER = r"""
(function(){
  var out={figs:{},errs:window.__errs};
  function vals(def,over){var p={};def.params.forEach(function(q){p[q.id]=q.value!=null?q.value:q.min});for(var k in over)p[k]=over[k];return p}
  function shot(def,p,W,type){var c=document.createElement('canvas');c.width=W;c.height=Math.round(W*def.h/def.w);
    var g=PF.render(c.getContext('2d'),def,p,W);return {img:type?c.toDataURL(type,0.9):null,minfs:g.minfs,oob:g.oob,bad:g.bad}}
  window.__names.forEach(function(name){var r=out.figs[name]={ok:false,frames:[],err:null,minfs:99,oob:{},bad:0,knobs:[]};
    var def=PF._reg[name];if(!def){r.err='PF.reg(\''+name+'\', …) が見つからない（名前がファイル名と違うか、文法の誤りで読めていない）';return}
    r.knobs=def.params.map(function(q){return {id:q.id,label:q.label||q.id,min:q.min,max:q.max,value:q.value,play:!!(def.play&&def.play.id===q.id)}});
    r.w=def.w;r.h=def.h;
    function note(x){if(x.minfs<r.minfs)r.minfs=x.minfs;x.oob.forEach(function(s){r.oob[s]=1});r.bad+=x.bad}
    try{
      var st=shot(def,vals(def,{}),1440,'image/png');note(st);r.still=st.img;
      var pq=null;def.params.forEach(function(q){if(def.play&&def.play.id===q.id)pq=q});
      var list=[];
      if(pq)[0.08,0.36,0.64,0.92].forEach(function(f){var o={};o[pq.id]=pq.min+(pq.max-pq.min)*f;list.push(o)});else list.push({});
      def.params.forEach(function(q){if(q===pq)return;[q.min,q.max].forEach(function(v){var o={};o[q.id]=v;list.push(o)})});
      (def.check||[]).forEach(function(o){list.push(o)});     /* 図が指定した、見ておきたい状態（check:[{x:4.8}] など） */
      list.forEach(function(o){var p=vals(def,o),x=shot(def,p,600,'image/jpeg');note(x);
        r.frames.push({img:x.img,cap:def.params.map(function(q){return q.id+'='+(+p[q.id]).toFixed(2)}).join('  ')})});
      /* つまみを端から端まで（絵は残さない）：途中の値でだけ起きる誤りを拾う */
      def.params.forEach(function(q){for(var i=0;i<=24;i++){var o={};o[q.id]=q.min+(q.max-q.min)*i/24;note(shot(def,vals(def,o),300,null))}});
      r.ok=true}
    catch(e){r.err=String(e&&e.stack||e)}
    r.oob=Object.keys(r.oob)});
  document.getElementById('pfout').textContent=JSON.stringify(out)})();
"""


def find_browsers() -> list:
    """使えそうなブラウザを全部（実行の場所によっては、片方が何も返さないことがあるので、順に試す）"""
    out = [p for p in BROWSERS if Path(p).exists()]
    for n in ("msedge", "chrome", "google-chrome", "chromium", "chromium-browser"):
        w = shutil.which(n)
        if w and w not in out:
            out.append(w)
    return out


def check_page(names: list, ans: Path) -> str:
    """部品と図のスクリプトを並べた確かめのページ（図ごとに別の <script>：1つが壊れても、ほかの図は確かめられる）"""
    esc = lambda s: s.replace("</", "<\\/")
    parts = ['<!doctype html><html><head><meta charset="utf-8"></head><body><pre id="pfout"></pre><pre id="pferr"></pre>',
             "<script>window.__errs=[];window.__cur='jsfig.js';window.__line0=0;"
             "addEventListener('error',function(e){var x={at:window.__cur,msg:e.message,line:(e.lineno||0)-window.__line0};window.__errs.push(x);"
             "document.getElementById('pferr').textContent+=x.at+' '+x.line+': '+x.msg+'\\n'});</script>",
             "<script>\n" + esc(LIB.read_text(encoding="utf-8")) + "\n</script>"]
    for n in names:
        src = (ans / (n + ".js")).read_text(encoding="utf-8")
        line0 = "\n".join(parts).count("\n") + 3        # このあとの <script> 2つ分の行を足した、図のファイルの1行目の直前
        parts.append("<script>window.__cur=%s;window.__line0=%d;</script>" % (json.dumps(n + ".js"), line0))
        parts.append("<script>\n" + esc(src) + "\n</script>")
    parts.append("<script>window.__cur='run';window.__line0=0;window.__names=%s;</script>" % json.dumps(names))
    parts.append("<script>" + RUNNER + "</script></body></html>")
    return "\n".join(parts)


def run_browser(page: str, exes: list):
    """画面なしのブラウザでページを開き、結果（JSON）を返す。返らなければ (None, 理由)"""
    tmp = Path(tempfile.mkdtemp(prefix="jsfig_"))
    try:
        f = tmp / "check.html"
        f.write_text(page, encoding="utf-8")
        dom, exe = "", exes[0]
        for k, exe in enumerate(exes):
            try:
                r = subprocess.run([exe, "--headless=new", "--disable-gpu", "--no-first-run", "--hide-scrollbars",
                                    "--user-data-dir=" + str(tmp / ("prof%d" % k)), "--dump-dom", f.as_uri()],
                                   capture_output=True, timeout=120)
                dom = r.stdout.decode("utf-8", "replace")
            except Exception:
                dom = ""
            if dom.strip():
                break
        m = re.search(r'<pre id="pfout">(.*?)</pre>', dom, re.S)
        if not m or not m.group(1).strip():
            e = re.search(r'<pre id="pferr">(.*?)</pre>', dom, re.S)
            why = html.unescape(e.group(1)).strip() if e and e.group(1).strip() else "ブラウザが動かなかったか、ページが読めなかった"
            return None, "%s（%s）" % (why, Path(exe).name)
        return json.loads(html.unescape(m.group(1))), ""
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def contact_sheet(frames: list, out: Path) -> None:
    """確認用の一覧（つまみを変えた数コマを並べる）"""
    from PIL import Image, ImageDraw
    ims = [(Image.open(io.BytesIO(base64.b64decode(x["img"].split(",", 1)[1]))).convert("RGB"), x["cap"]) for x in frames]
    fw, fh = ims[0][0].size
    cols = 2 if len(ims) > 1 else 1
    rows = (len(ims) + cols - 1) // cols
    sheet = Image.new("RGB", (cols * fw + (cols + 1) * 8, rows * (fh + 22) + 8), (120, 120, 120))
    d = ImageDraw.Draw(sheet)
    for i, (im, cap) in enumerate(ims):
        x, y = 8 + (i % cols) * (fw + 8), 8 + (i // cols) * (fh + 22)
        sheet.paste(im, (x, y))
        d.text((x + 4, y + fh + 4), cap, fill=(255, 255, 255))
    sheet.save(out, quality=88)


def main(argv=None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description="動かせる図（ans/名前.js）を画面なしのブラウザで描いて確かめる")
    ap.add_argument("work", help="コメントの置き場（コメント/<ページの名前>。回の作業フォルダでもよい）")
    ap.add_argument("names", nargs="*", help="ans/<名前>.js の <名前>（省くと ans/*.js を全部）")
    a = ap.parse_args(argv)
    work = livelib.qa_work(Path(a.work))
    ans = work / "ans"
    names = [Path(n).stem if n.endswith(".js") else Path(n).name for n in a.names] or sorted(p.stem for p in ans.glob("*.js"))
    if not names:
        print(f"✘ 動かせる図がありません（{ans.as_posix()} に <名前>.js を置く。書き方は references/jsfig.md）")
        return 1
    miss = [n for n in names if not (ans / (n + ".js")).exists()]
    if miss:
        print("✘ ファイルがありません: " + ", ".join((ans / (n + ".js")).as_posix() for n in miss))
        return 1
    exes = find_browsers()
    if not exes:
        print("✘ Edge も Chrome も見つからないので、確かめられません（止まった図 ans/名前.png も作れない）。"
              "Edge か Chrome を入れるか、答えを入れた原稿のページをブラウザで開いて図を目で確かめる")
        return NO_BROWSER
    out, why = run_browser(check_page(names, ans), exes)
    if out is None:
        print("✘ ブラウザから結果が返りませんでした：" + why)
        return NO_BROWSER
    bad = 0
    for e in out.get("errs") or []:
        print("✘ %s の %s 行目あたり：%s" % (e.get("at"), e.get("line"), e.get("msg")))
        bad += 1
    for n in names:
        f = out["figs"].get(n) or {}
        if not f.get("ok"):
            print("✘ %s：%s" % (n, f.get("err") or "描けなかった"))
            bad += 1
            continue
        png = ans / (n + ".png")
        png.write_bytes(base64.b64decode(f["still"].split(",", 1)[1]))
        sheet = ans / ("_js_%s.jpg" % n)
        contact_sheet(f["frames"], sheet)
        knobs = "・".join("%s（%s%s）" % (k["label"], k["id"], "・▶" if k["play"] else "") for k in f["knobs"]) or "つまみなし"
        size = (ans / (n + ".js")).stat().st_size
        print("図: %s（JS %.1f kB・つまみ %s）→ 止まった図 %s・確認用 %s（%d コマ）"
              % (n, size / 1e3, knobs, png.relative_to(work).as_posix(), sheet.relative_to(work).as_posix(), len(f["frames"])))
        if f.get("minfs", 99) < MIN_FONT:
            print("  WARN %gpt 未満の文字がある（いちばん小さい文字 %gpt）" % (MIN_FONT, f["minfs"]))
        if f.get("oob"):
            print("  WARN 図の外に出たラベル: %s" % " ／ ".join(f["oob"][:6]))
        if f.get("bad"):
            print("  WARN 数にならない座標（NaN・無限大）が %d 回。式の範囲（平方根の中・0 で割る）を見る" % f["bad"])
    if bad:
        return 1
    print("確認用の一覧（_js_名前.jpg）を画像で開いて、重なり・切れ・向きを見る（動きは原稿のページで見る）。"
          "答えには {\"fig\": \"ans/名前.png\", \"js\": \"ans/名前.js\"} と書く（--fig で js だけを付けた答えは、同じ --fig をもう一度）")
    return 0


if __name__ == "__main__":
    sys.exit(main())
