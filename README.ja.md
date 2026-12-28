[English](README.md) | [日本語](README.ja.md)

# sensei-slides

**一言頼むと、見終わったあとに自分の言葉で話せるようになるスライドを作ります。読みながら、その場で AI に聞けます。**

Codex や Claude Code などの AI エージェントに入れて使うスキルです。論文・教科書の PDF か、テーマだけを渡して「先生スライドでこれをスライドにして」と頼むと、次の3つができます。

- PowerPoint のスライド（.pptx）。そのまま直せます
- 読み上げ原稿（各スライドのノート欄。出典も）
- スライドと原稿を並べて読むページ（HTML）。文や図にコメントすると、同じページに答えが出ます

版 0.14.0（2026-12-23）。**[最新版をダウンロード](https://github.com/naito-kanato/sensei-slides/releases/latest/download/sensei-slides.zip)**（スキル入りの作業フォルダ一式の zip）。変更の記録は [CHANGELOG.md](CHANGELOG.md)。

## 頼むと起きること

1. **AI が2つだけ聞きます。** 見る人は何を知っているか。見終わったとき、何を自分の言葉で話せるようになりたいか
2. **何回に分けるかを AI が決めて、「〇回で進めますか」と聞きます。** 返事をしたら、あとは待つだけです
3. **1人目の AI が作ります。** 描いた画像を1枚ずつ見て直しながら仕上げます
4. **2人目の AI が、見る人になって読みます。** 止まる所、言葉だけで言い張っている所、答えにつながらない枚を書き出してから直します
5. **3人目の AI が、正しさだけを確かめます。** 数・向き・理由づけ・言い過ぎを資料と照らします
6. **読むページの番地を渡します。** コメントを書いて「コメントに答えて」と言うと、そのページに答えが出ます。つまずいた所は、次の回に生かします

作った AI は、自分の説明の穴に気づきにくいものです。だから、見直しと確かめを、作っていない AI に分けています。

## 見本

「GPS はどうやって場所を知るのか、なぜ相対論が要るのか」を、英語の一言と2つの返事だけで頼んで作った1回分です（23枚。原稿は英語です）。選んだのではなく、1回頼んでできた物です。頼む人の返事と2件のコメントは、見本のために書いた物です。手で直したのは、スライドの出典の1行と、答えの出典の書き方、コメントの付いた位置です。

![原稿のページ：スライドと原稿が並び、右の一覧にコメントと答えが出ている](docs/sample-notes.jpg)

![見本のスライド（1〜4枚目）](docs/sample-slides-1.jpg)

<details>
<summary><b>残りのスライドを全部見る（5〜23枚目）</b></summary>

![見本のスライド（5〜23枚目）](docs/sample-slides-2.jpg)
</details>

ページそのものは [samples/](samples/How%20GPS%20knows%20where%20you%20are_script.html) にあります（落としてブラウザで開く）。頼んだ文と返事は次のとおりです。

> Make me a lecture on how GPS knows where I am, and why it has to care about relativity.
>
> （2つの問いへの返事）I use maps on my phone every day but never studied physics past high school. … Afterwards I'd like to explain to a friend how the phone works out where I am, why it needs that many satellites, and why GPS would go wrong if nobody corrected for relativity.

## 入れ方

1. [最新版の zip をダウンロード](https://github.com/naito-kanato/sensei-slides/releases/latest/download/sensei-slides.zip)して解凍する
2. できたフォルダを、Codex・Claude Code・Antigravity・VS Code の Copilot のどれかで開く
3. 「先生スライドでこの PDF をスライドにして」「先生スライドで〇〇の講座を作って」と頼む

ほかに要るのは Python 3.10 以上です。足りない部品は、AI が聞いてから入れます。PowerPoint は無くても作れます。
今あるフォルダにスキルだけ足すなら `npx skills add naito-kanato/sensei-slides`（Node.js が要ります）。
くわしくは [使い方](docs/usage.ja.md) へ。

## 向いていること・向いていないこと

| 向いている | 向いていない |
|---|---|
| 論文や教科書を、一人で読んで分かるようになる | すぐ1枚だけほしいとき |
| ゼミの発表の準備、自分で学ぶ講座 | 見栄えで引きつける資料 |

- 1回分に数十分かかり、トークンも多く使います（[目安](docs/usage.ja.md#時間とトークン)）
- AI が作るので、間違いは残りえます。確かめきれなかった所は、渡すときに伝えます

## もっとくわしく

- [使い方・フォルダ構成・テスト](docs/usage.ja.md)
- [見た目の枠とテンプレート](docs/templates.ja.md)
- [説明の着地点](docs/landing-point.ja.md)（どこまで説明して止めるかを、聞き手に合わせる考え方）

## 注意

- 手順書と検査のメッセージは日本語です。スライドと原稿は、頼んだ言葉で作ります。
- **論文や教科書の図を含むスライドについて**：研究室のゼミ（授業での利用）や自分の勉強（私的使用）のためのものです。スキルは切り出した図に出典を付けます。スライドや原稿のページ（スライドの画像が入っています）をネットに上げる・研究室の外に配る・学会や会社で使うときは、論文のライセンス（CC BY など）か出版社の許可を確かめてください。

## ライセンス

[MIT](LICENSE)
