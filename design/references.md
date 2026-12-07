# 調査記録

調査日: 2026-12-07。**確認済み**は実物（ページ・ファイル・HTTP 応答）を見たもの、**未確認**は文書や他者の記述だけによるもの。

## 1. GitHub の表示仕様（実測・確認済み）

| 項目 | 結果 | 確かめ方 |
|---|---|---|
| README の表示幅 | 1280 px の窓で 831 px、1920 px で 846 px、390 px のスマホで 308 px | github.com のプロフィールで DOM を計測 |
| 本文の書体 | Mona Sans VF 14 px / 行送り 21 px（GitHub 側の指定） | 同上 |
| 相対パスの画像 | `/<user>/<repo>/raw/main/…` → 302 → raw.githubusercontent.com。camo を通らない | HTTP ヘッダ |
| SVG の配信 | `Content-Type: image/svg+xml`、`CSP: default-src 'none'; style-src 'unsafe-inline'; sandbox`、`max-age=300` | 同上 |
| WebP の配信 | `Content-Type: image/webp`（同じ CSP） | GoogleChromeLabs/squoosh の WebP で確認 |
| `<picture>` | 残る。`<themed-picture>` 要素で包まれる | GitHub Markdown API |
| `<source media>` | 任意のメディアクエリ（`max-width`、`prefers-reduced-motion`）が残る。`type` は削除 | 同上 |
| **themed-picture の書換え** | ユーザーがテーマを固定していると、`prefers-color-scheme` を含む `media` を丸ごと `(prefers-color-scheme: light),(prefers-color-scheme: dark)` か `not all` に置き換える。**幅の条件と組み合わせると壊れる** | github.com 上の要素定義を読んだ |
| `#gh-dark-mode-only` | 今も有効。CSS が `.entry-content [href$="#gh-dark-mode-only"]` を隠す（`src` ではなく **`href`** が対象）。プロフィールの README は `.entry-content` の中 | github.com の CSS を読んだ |
| 削除される属性・要素 | `style`・`class`・`loading`・`bgcolor`、`<small>`・`<font>`・`<svg>`・`<video>` | GitHub Markdown API |
| 残る要素 | `p`/`div` の `align`、`sub`、`sup`、`samp`、`kbd`、`ins`、`mark`、`details`/`summary`、`table`（`width`・`valign`） | 同上 |
| 画像の自動リンク | `<a>` の外にある `<img>` は画像自身へのリンクで包まれる | 同上 |
| HTML ブロックの区切り | 行頭の `<source>` は HTML ブロックを始め、段落を切る。`<picture>` 全体を `<p>` ブロックで包むと崩れない | 同上（初稿で崩れを再現して修正） |

結論（採用した方式）:

- テーマの出し分けは、リンクの `href` の末尾に `#gh-dark-mode-only` / `#gh-light-mode-only` を付ける。
- `<source media>` はスマホ用の構図と動きを減らす設定にだけ使う。色のテーマには使わない。
- SVG の文字はすべて輪郭（パス）にする。SVG の CSP が `default-src 'none'` なので、埋め込みフォントや `data:` 画像は使わない（読めるかは未確認のため、頼らない）。
- アニメーションは SVG 内の CSS（`style-src 'unsafe-inline'` で許可）と、アニメーション WebP。

GitHub の公式文書（web-fetch で確認）:
- プロフィール README の条件（リポジトリ名＝ユーザー名・公開・直下の README.md）: https://docs.github.com/en/account-and-profile/setting-up-and-managing-your-github-profile/customizing-your-profile/managing-your-profile-readme
- テーマ別画像は `<picture>` + `prefers-color-scheme` が推奨（2022-08 GA）: https://github.blog/changelog/2022-08-15-specify-theme-context-for-images-in-markdown-ga/
- 添付画像の上限は 10 MB（README 内のリポジトリ画像に同じ上限があるかは**未確認**）: https://docs.github.com/en/get-started/writing-on-github/working-with-advanced-formatting/attaching-files
- camo は外部画像の匿名プロキシ。上限・キャッシュ期間は記載なし: https://docs.github.com/en/authentication/keeping-your-account-and-data-secure/about-anonymized-urls

**未確認**（Phase 6 で実機確認する）: GitHub モバイルアプリでの `<picture>`・アニメーション WebP・SVG アニメーションの表示、Safari での SVG 内 `prefers-reduced-motion`。

## 2. 既存プロフィールの調査

README とアセットは `gh api` で取得して読んだ（`design/research/profiles/`、`design/research/assets/`、非公開）。

| プロフィール | 手法（確認済み） | 優れている点 | 応用 | 判断 |
|---|---|---|---|---|
| https://github.com/andriidrok1 | 自作 SVG の見出し（`hd-*.svg`）＋本文は Markdown、`<samp>` で技術名 | 図版と本文の役割分担、静けさ | 見出し・数字は図版、文章は本文 | **採用**（構成の考え方） |
| https://github.com/majiayu000 | `<picture>` で明暗の hero SVG、CSS keyframes、shields バッジ | 一枚絵の hero、色の統一 | 表紙を一枚絵にする | 一部採用（バッジ群は不採用） |
| https://github.com/jh3y | 1 枚の SVG（回転する宝石、CSS keyframes）だけ | 一点主義。オブジェクト 1 つで人格が伝わる | 表紙の立体を唯一の主役にする | **採用**（考え方） |
| https://github.com/blueset | 手書きアニメーション SVG（明暗 2 種）＋短い本文 | タイポグラフィへの集中 | 文字そのものを作品にする | 採用（誌名を主役に） |
| https://github.com/Platane | snk（ヘビ）を Actions で生成し output ブランチへ | 実データの自動生成と配信の分離 | 生成物を毎日更新 | 仕組みは採用、ヘビは不採用 |
| https://github.com/lowlighter | metrics（大量のカード） | 網羅性 | なし（情報過多） | 不採用 |
| https://github.com/DenverCoder1 | バッジ・カード 130 枚 | 情報量 | なし | 不採用（寄せ集めの典型） |
| https://github.com/saroo98 | タイピング SVG、統計カード、GIF | — | なし | 不採用（定番の組合せ） |
| https://github.com/moertel / otnc / anuraghazra | shields バッジの技術一覧、統計カード | 実用性 | 技術一覧はバッジにしない | 不採用 |
| https://github.com/orhun | `#gh-dark-mode-only` の GIF、スポンサー表示 | 明暗の出し分けが確実 | フラグメント方式 | **採用**（方式） |
| https://github.com/ethomson | 外部サービス（herokuapp）の GIF | 着想（ライフゲーム） | 外部サービス依存は避ける | 不採用 |

事例集（web-fetch で確認）: https://github.com/topics/readme-profile 、https://github.com/abhisheknaiidu/awesome-github-profile-readme 、https://github.com/beydemirfurkan/awesome-github-profile 、https://roypriyanshu02.github.io/awesome-github-profile-readme/ 、https://www.gitskins.com/templates 。
https://beydemirfurkan.github.io/awesome-github-profile/ は JavaScript 専用で本文を読めなかった。
観察された定番: バッジの壁、統計カードの積み重ね、タイピング SVG、ヘビ／パックマン、絵文字の見出しと訪問者カウンター。
**タイポグラフィ主導・編集デザインの事例はごく少ない**（awesome-github-profile-readme の「Fancy Fonts」は 1 件）。ここが差別化の余地。

## 3. GitHub 以外のデザイン調査

| 参照 | 移せる要素 | 判断 |
|---|---|---|
| Joy Division『Unknown Pleasures』（パルサー CP1919 の稜線図、Peter Saville が白黒反転）https://en.wikipedia.org/wiki/Unknown_Pleasures | 1 つのデータ図を作品の主役にする。黒地に信号 | 04 の着想として**採用**。ただし模写はせず、透視投影・曜日の奥行き・深紅の強度で別物にした |
| Josef Müller-Brockmann https://en.wikipedia.org/wiki/Josef_M%C3%BCller-Brockmann | 装飾のない幾何、尺度とリズム、厳格なグリッド | 規律として**採用**（12 カラム、罫線、余白） |
| Wim Crouwel https://en.wikipedia.org/wiki/Wim_Crouwel | 技術の制約から生まれる書体 | 着想のみ（可読性が低いため書体は不採用） |
| Are.na https://www.are.na/ | 書体 1 つで全体を統一する抑制 | 書体を 2 系統に絞る根拠 |
| Max Bill「Endless Ribbon」（スイス・モダニズムの彫刻、メビウスの帯） | 数学的な帯の彫刻 | 造形案 A の系譜。**未確認**（参照ページは今回開いていない）。形は独自（3 回のねじれ＋縁の信号） |

**読めなかったもの**（推測で補っていない）: awwwards の Editorial 一覧（受賞バッジのみ）、godly.website（別ホストへ転送）、Behance（403）、fontsinuse の該当ページ（別の書体のページだった）、高級ブランドのサイト（未訪問）。
これらの領域の知見は、上の確認済みの参照と、編集デザインの一般原則に基づく判断として扱う。

## 4. 技術・OSS の調査

| OSS | ライセンス | 方式 | 判断 |
|---|---|---|---|
| lowlighter/metrics | MIT | Action / 共有インスタンス | 不採用（情報過多・外部依存） |
| anuraghazra/github-readme-stats | MIT | 共有 Vercel API | 不採用。README に「no longer maintained」の表示 |
| Platane/snk | 記載なし（未確認） | Action が SVG/GIF をコミット | 不採用（世界観に合わない）。生成物の配置は参考 |
| yoshi389111/github-profile-3d-contrib | MIT | Action、`GITHUB_TOKEN` で公開データ、`contents: write` | 不採用。3D 化の発想と権限設定は参考 |
| vn7n24fzkq/github-profile-summary-cards | MIT | CSS keyframes の SVG | 不採用（カード型） |
| Ashutosh00710/github-readme-activity-graph | MIT | 共有 Worker | 不採用（外部依存） |
| ryanpolasky/ryme.md | MIT | ブラウザ生成 | 不採用 |
| MohabHindawy/readme-kit | MIT | 自己完結 SVG | 不採用。README の「camo が animateTransform と stroke-dashoffset を壊す」は camo 経由の画像の話。相対パスの画像は camo を通らない（§1 で確認） |
| pedrocatalao/github-cool-readme | MIT | PAT を要する | 不採用（追加の認証情報が要る） |

結論: OSS は使わず独自実装。データは GraphQL の `contributionsCollection.contributionCalendar`。

GraphQL の確認（2026-12-07 に実行）:
`user(login:"Akabeko-1460").contributionsCollection` → 2025-12-07〜2026-12-07、合計 673、366 日、活動日 59、最大 92（2025-12-18）、`restrictedContributionsCount: 0`。
公開のコントリビューションページ（https://github.com/users/Akabeko-1460/contributions ）の日別の値の合計も 673 で一致。
`GITHUB_TOKEN` で GraphQL を呼べることは公式文書に明記がない。github-profile-3d-contrib が既定のトークンで公開データを取得している（**Phase 5 で自分のワークフローで確認する**）。

## 5. 制作ツール

| ツール | 版 | 確認 |
|---|---|---|
| Blender（ZIP 版、システムに未登録） | 5.3.0（2026-11-10、GPL-3.0、無料） | 公式の SHA-256 と一致 |
| Python（制作用 venv） | uharfbuzz 0.57.0、fonttools 4.69.1、numpy 2.5.5、Pillow 13.0.0（各最新安定版を pip で確認） | — |
| Chromium（Playwright） | 既存のもの | ラスタライズ・確認用画面 |
| 書体 | Archivo（可変）、IBM Plex Mono、Space Grotesk、Instrument Serif（比較用） | すべて SIL OFL 1.1 |
| github-markdown-css | 5.9.0（MIT） | 確認用画面のみ。公開物には入れない |
| Figma | 未接続（認証が必要） | 使っていない |

## 6. 改訂（2026-12-07）：見た目の手本と既存素材

ユーザーの指示「自分で考えて作るのではなく、既存の格好良いものを集めて上手く利用する」により追加。
手本は見た目の参考だけで、素材は使っていない（いずれも有料・要ライセンス）。

| 手本 | 共通する要素 |
|---|---|
| クロームの Möbius ループ（Adobe Stock）https://stock.adobe.com/video/chrome-mesh-mobius-loop-spinning-in-a-continuous-3d-cycle-clean-minimal-and-modern-suitable-for-tech-intros-digital-art-or-conceptual-design/1589398219 | 帯状の金属が止まらずに回る |
| 3D Mesh Loop Animation（Awwwards）https://www.awwwards.com/inspiration/3d-mesh-loop-animation | 形が変わり続けるループ、黒地に 1 つの立体 |
| 3D loop renders（Dribbble）https://dribbble.com/Nikxith/collections/5656727-3d-loop-renders | Blender / C4D の変形ループ |
| Chrome Morph（Framer）https://www.framer.com/community/marketplace/components/chrome-morph/ | 色付きクロームとスタジオの映り込み |
| Morphing Effects（Awwwards）https://www.awwwards.com/inspiration/morphing-effects-in-about-page-dan-paris | 変形を主役にした見せ方 |

使った既存素材: Poly Haven「Studio Small 09」HDRI（CC0、スタジオ HDRI で 2 番目にダウンロードが多い。API で確認）、
Simple Icons 16.40.0（CC0）。試した案: 液体金属（メタボール）と、その輪切り — 細胞や木の実のように見えて不採用。
