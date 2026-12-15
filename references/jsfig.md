# 動かせる図（答えの JS）の書き方

コメントへの答えに付ける、つまみつきの図。計算も描画も原稿のページの中のスクリプトがやるので、読む人がつまみで値を動かせ、▶ で動きを見られる。1枚 1〜3 kB。
模式図（figkit の PNG）とどちらにするかは `references/answer-deck.md`「模式図か動かせる図か」。ここは書き方だけ。W＝`<回の作業フォルダ>/質問回答`。

## ファイルと流れ

1. `W/ans/名前.js` を【ファイルを書く】で書く（1ファイル＝図1枚。`PF.reg('名前', …)` の名前はファイル名と同じ）
2. `python <skill>/scripts/jsfig_check.py W 名前` で確かめる。画面なしの Edge か Chrome が描く
   - ✘ 文法の誤り・描くときの例外（どのファイルの何行目か）
   - WARN 14pt 未満の文字・図の外に出たラベル・数にならない座標（つまみを端から端まで動かして数える）
   - `W/ans/名前.png`：止まった図（つまみが最初の値のときの絵）。スクリプトが動かないときに、ページが代わりに出す
   - `W/ans/_js_名前.jpg`：確認用の一覧。**【画像を見る】で開いて、重なり・切れ・向きを見る**
   - Edge も Chrome も無いときは「確かめられません」と出て止まる（終了コード 2）。そのときは模式図（PNG）で答える
3. `W/answers_add.json` に `{"#3": {"text": "…", "fig": "ans/名前.png", "js": "ans/名前.js", "alt": "動かせる図。…"}}` と書き、`answers_add.py W` で入れる。
   js には、同じ名前の止まった図（fig）が要る（無いと ✘）
4. 原稿のページには、動かせる図のある答えがあるときだけ描画部品（`assets/jsfig.js`）が入る（外の部品は読まないので、ファイルをじかに開いても動く）。ライブのページにもそのまま出る

**ライブで先に出すとき**（読み手が「先に図も」と言った、など）だけ、確かめる前に `answers_add.py W --fig "#3" 名前 --alt "動かせる図。…"` で js だけを付けてよい。
WARN「まだ確かめていない動かせる図」が出て、ページには「確かめる前の図です」と添えて出る（この印は answers_add.py の終わりと check_done.py にも出る）。
`jsfig_check.py` で確かめたあと、**同じ `--fig` をもう一度**走らせると止まった図が付き、印が外れる。js を直したら、`jsfig_check.py` からやり直す（止まった図より js が新しいと WARN）。

## 形

```js
/* #3 振り子のゆれが小さくなる（動かせる図）：時間とともに振れ幅が減る。空気の抵抗を大きくすると、早く止まる。つまみ：時間・抵抗 */
(function(){
  const px=1.9, py=3.7, L=2.4, A=0.5;                   // 支点（インチ）・ひもの長さ・最初の振れ（ラジアン）
  const ox=4.3, oy=2.0, sx=0.25, sy=2.2;                // 右のグラフの原点と目盛り（時間 1 あたり・振れ 1 あたりのインチ）
  const tt=PF.lin(0,12,300);                            // 毎回変わらない値と配列は、draw の外で作る
  const th=(t,k)=>A*Math.exp(-k*t)*Math.cos(2.2*t);
  PF.reg('pendulum',{
    w:7.6, h:4.2,                                       // 図の大きさ（インチ）。figkit の blank(w, h) と同じ
    params:[{id:'t', label:'時間', min:0, max:12, step:0.01, value:1.2, show:false},
            {id:'k', label:'抵抗', min:0, max:0.5, step:0.01, value:0.15, digits:2}],
    play:{id:'t', sec:12},                              // ▶ で動かすつまみ。bounce:true なら端で折り返す。なしなら頭に戻る
    check:[{k:0.5}],                                    // 確認用の一覧に足したい状態（なくてよい）
    draw(g,p){ const C=g.COL, W=g.LW, a=th(p.t,p.k);
      const bx=px+L*Math.sin(a), by=py-L*Math.cos(a);
      g.seg(px-0.7,py,px+0.7,py,{lw:W.shape});                                  // 天井
      g.seg(px,py,px,py-L-0.25,{col:C.gray, lw:W.thin, dash:g.DASH});           // まっすぐ下
      g.seg(px,py,bx,by,{lw:W.thin});
      g.circle(bx,by,0.2,{fill:C.pale, col:C.blue});
      g.seg(ox,oy,ox+12*sx,oy,{col:C.gray, lw:W.thin});                         // 右：振れと時間のグラフ
      g.seg(ox,oy-1.3,ox,oy+1.3,{lw:W.shape});
      g.plot(tt.map(v=>ox+v*sx), tt.map(v=>oy+A*Math.exp(-p.k*v)*sy), {col:C.gray, lw:W.thin, dash:g.DASH});
      g.plot(tt.map(v=>ox+v*sx), tt.map(v=>oy+th(v,p.k)*sy), {col:C.blue, lw:W.curve});
      g.dot(ox+p.t*sx, oy+a*sy, 0.08, C.red);
      g.label(ox, oy+1.45, '振れ', {fs:14, va:'bottom'});
      g.label(ox+12*sx, oy-1.35, '時間', {fs:14, ha:'right', va:'top'});
    }});
})();
```

座標は figkit の図と同じ：単位はインチ、原点は左下、y は上向き。文字の大きさと線の太さは pt。`ans_figs.py` の模式図をほぼ1行ずつ移せる。

## つまみ（params）

| 項目 | 意味 |
|---|---|
| `id`・`label` | `draw` で `p.id` として読む名前と、つまみの横に出す名前（ふつうの文字。式の書き方は使えない） |
| `min`・`max`・`step`・`value` | 範囲・刻み・最初の値。最初の値は、止まった図になる。いちばん言いたい状態にする |
| `digits`・`unit`・`fmt` | 値の出し方。`fmt:v=>Math.round(v*100)+'%'` のように関数でも書ける |
| `show:false` | 値を出さない（時間や、単位に意味のない位置） |

- 時間で動く図は、時間もつまみにする：`{id:'t', label:'時間', min:0, max:1, step:0.002, value:0.3, show:false}` と `play:{id:'t', sec:9}`
- `play` に書けるつまみは1つ。**どの図も、止まった状態から始まる**。▶ を押すと動き、⏸ かつまみを触ると止まる（読んでいる横で勝手に動くと、じゃまになる）。だから `value` は、止まったままでも言いたいことが分かる状態にする
- 開いたときから動かしたい図だけ `play:{…, auto:true}`（読み手が頼んだときだけ）
- 動かす量のほかに、「変えると何が起きるか」を試せるつまみを1〜2本足すと、読む人が自分で確かめられる（強さ・速さ・ゆれの大きさ）。足すのは、端の値でも図が崩れないものだけ。多くて2〜3本
- 前の答えの止まった図（PNG）と同じ名前にしない（`jsfig_check.py` が `ans/名前.png` を書きかえる）。別の名前（`名前_knob` など）で作る
- ラベルの `bg` は色の文字列（`bg:'#fff'`）

## 描く道具（g）

| 道具 | 使い方 |
|---|---|
| `g.plot(xs, ys, o)` | 折れ線。`xs`・`ys` は同じ長さの配列 |
| `g.seg(x0,y0,x1,y1, o)` | 線分 |
| `g.arrow(x0,y0,x1,y1, o)` | 矢印。`o.ms`（先の大きさ。既定 16）、`o.both:true` で両側 |
| `g.dot(x,y,r,col)` | 塗りの丸（r はインチ。0.07 くらい） |
| `g.circle(x,y,r, o)`・`g.rect(x,y,w,h, o)` | 円・四角（x,y は左下）。`o.fill` で塗り、枠なしは `col:null` |
| `g.label(x,y,'文', o)` | ラベル。`o.fs`（pt。14 以上）、`o.ha`（left / center / right）、`o.va`（top / center / bottom）、`o.bold`、`o.bg` |
| `g.axes(ox,oy,w,h, o)` | 左下の角から右と上へ伸びる軸。`o.xl`・`o.yl` が軸の名前（`''` で出さない） |

- `o` の共通：`col`（色）、`lw`（太さ pt）、`dash`（`g.DASH` か `g.LONG`）、`cap:'butt'`（太い棒の端を切る）
- 色は `g.COL`、太さは `g.LW`。**名前と値は figkit の `COL`・`LW` と同じ**（text, ink, blue, lblue, red, dred, green, orange, gray, pale, warm, sand, light ／ curve 2.5, shape 1.5, thin 1.0, arrow 2.0）。red は強調の線・文字・小さな印だけ、面の塗りは dred（figkit と同じ決まり）
- ラベルの中の式は `$…$`：`'$x = A \\sin\\omega t$'`、`'$v_0$'`。使えるのは `_`・`^` の添え字、ギリシャ文字（`\\theta` `\\omega` など）、`\\sin` などの関数、`\\mathrm{…}`。JS の文字列なので `\` は2つ書く。分数・根号は書けない（`/` と文で書く）
- 計算：`PF.lin(a,b,n)`（等間隔の配列）。ほかは `Math` で書く。交点などは2分法で求める

## 気をつけること

- 質感は模式図と同じ（`references/figures.md`）：平塗り・細い線・ラベルは名詞で図の中に、文字は 14pt 以上、ラベルは5個まで。陰影・光沢・グラデーションは使わない。色や太さを自分で決めず、`g.COL`・`g.LW` を使う
- 一覧では高さ 260px ほど（A− A＋ で伸び縮み）に縮むので、1枚に言うことは1つ。横長（`w` が `h` の 1.6〜2 倍）が読みやすい
- `draw` は1秒に何十回も呼ばれる。つまみに依らない計算（数百点の配列など）は `draw` の外に出す
- つまみの端で、平方根の中が負・0 で割る・ラベルが図の外、にならないか。`jsfig_check.py` の WARN で分かる。途中の状態でだけ出る絵は `check:[{x:4.8}]` で確認用の一覧に足して見る
- ページでは、図の下につまみが並ぶ。図を押すと大きく開き、そこでも動かせる（つまみの値は一覧の図と同じ）。一覧の描き直し・ライブの描き直しでも、つまみの値は保つ（図のスクリプトを直して入れ直したときだけ、最初の値に戻る）
- コメントモードで図を囲むと、そのときの絵とつまみの値が追加のコメントに入る（`comments_read.py` が「そのときのつまみ」を出し、そのときの絵から切り抜く）。つまみの値を見てから答える
