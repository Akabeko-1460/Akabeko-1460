# プロフィール README の設計

## 変えないもの（2026-12-07 確定）

赤べこのアイコン、Name（紅べこ）・Bio・Location・Website、Pinned（対象・順番・説明）、
Private contributions と Activity overview の設定、ポートフォリオと各リポジトリ。
装飾は全員に見える README だけで行い、人工のコミットはしない。

## 方針（2026-12-07 改訂）

- 閲覧者が読んで意味の分かる言葉だけを置く。企画名（CRIMSON SIGNAL）や雑誌風の飾りの文言は使わない。
- 見た目は、評価の高い既存の作例に共通する要素と、実績のある既存の素材で作る。
- README は 4 枚：表紙 → About → Tech Stack → Activity。作品は Pinned に任せる。

## 表紙

- 見出しは「beco」（Instrument Serif、2026-12-08 ユーザー指定）。紅べこの読み方（Akabeko、Curenaibeko、Benibeko など）は
  固定しないため、ローマ字の読みとユーザー名は表紙に出さない。
- 左上に Bio と同じ肩書き。下に分野（Engineering / Research / Management）と目指す職種、ポートフォリオの URL。
- 立体：深紅のクロームの輪（3 回ねじれた帯）が、形を変えずに回転する（72 コマ、90 ms/コマ）。
  1 周で、わずかに傾いた縦の軸まわりに 360°、輪自身の軸まわりに 120°（帯が 120° ごとに同じ形になるので、ループの継ぎ目が出ない）。
  形を変える版は、帯の向きの計算が途中で切り替わって「ガクッ」と跳ねたため廃止。
- 輪は文字のない右側に置き、どのコマでも文字に重ならない。
- 照明：Poly Haven「Studio Small 09」（CC0）。手本にした作例は design/references.md。

## About

3 分野（Engineering / Research / Management）と、それぞれ 2 行の内容。肩書きは表紙と Bio にあるので繰り返さない。

## Tech Stack

Simple Icons（CC0）の単色アイコンと技術名。C# と Java のロゴは Simple Icons にないため、Java は OpenJDK のアイコン、C# は文字だけ。

## Activity（毎日更新）

公開ページと同じ値（非公開リポジトリの分は件数だけ）を、稜線の地形で描く。

| データ | 表現 |
|---|---|
| 週 | 横の位置（左が古い） |
| 曜日 | 奥行き（日曜が奥）。透視投影 |
| 日別の件数 | 高さ `√(件数 / 最大) × H`。各日は自分の週を中心にした細い釣鐘形で、重なりは最大値をとる |
| 強さ | 稜線の色（グラファイト → 深紅 → 明るい赤） |
| 合計・活動日・最も多い日・期間・更新日 | 丸めない数値 |

## 色と書体

黒 #0A0A0C、プラチナ #EDECE8、深紅 #C81A2C（アイコンの赤 #CF2832 に寄せた値）、明るい赤 #FF5367、ライト用の地は白 #FFFFFF（くすんだ紙の色は使わない）。
Instrument Serif（「beco」だけ）、Archivo（Expanded 800）、IBM Plex Mono。文字はすべて輪郭（パス）にする。

## 自動更新（Phase 5 で実装）

1 日 1 回と手動。権限は `contents: write` だけ、標準の `GITHUB_TOKEN`。日別の件数が変わった日だけ
github-actions[bot] の名義でコミットする。取得・検証・生成のどれかが失敗したら何もコミットしない。
