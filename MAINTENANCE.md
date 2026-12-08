# 保守・更新・復旧

このリポジトリは GitHub のプロフィールに表示される README です。

## 構成

| パス | 内容 | 更新 |
|---|---|---|
| `README.md` | 表示する 4 枚（表紙・About・Tech Stack・Activity） | 手作業 |
| `assets/cover/` | 表紙（動き・静止画・スマホ用） | 手作業（`design/source/cover.py`） |
| `assets/about/`, `assets/stack/` | About と Tech Stack（ダーク・ライト・スマホ用） | 手作業（`design/source/sections.py`） |
| `assets/generated/` | Activity の図（4 種） | **毎日自動** |
| `data/activity.json` | 図の元データ（日付と件数だけ） | **毎日自動** |
| `scripts/` | 取得・描画・検査 | — |
| `fonts/` | 毎日の描画に使う書体（SIL OFL 1.1） | — |
| `design/` | 設計メモ・制作用スクリプト（3D、表紙の合成） | — |

## 毎日の自動更新

`.github/workflows/update-activity.yml` が毎日 03:17（日本時間）に動きます。

1. GitHub GraphQL API から、公開プロフィールと同じコントリビューションの暦（日付と件数）を取得する
2. 件数・日付の連続・合計を検査する
3. 4 種の SVG を描き、スクリプトや外部参照がないことを検査する
4. 暦が前回と変わっていれば、`github-actions[bot]` の名義でコミットする

どこかで失敗すると何もコミットせず、前回の画像がそのまま残ります。
bot のコミットは持ち主のコントリビューションに数えられません。使うのは標準の `GITHUB_TOKEN` だけです。

### 手で更新する

Actions タブ → **Update activity** → **Run workflow**。

### 止める・再開する

Actions タブ → **Update activity** → 右上の「…」→ **Disable workflow**（再開は **Enable workflow**）。
公開リポジトリでは、60 日間リポジトリに動きがないと GitHub が定期実行を止めます。止まっていたら Enable で再開します。

## 失敗したとき

| 症状 | 確かめること | 対処 |
|---|---|---|
| Actions が赤い | 実行ログの最後の行（`activity update failed, nothing changed: …`） | 一時的なネットワークの失敗なら次の日に自動で直る。続く場合は手で再実行 |
| 図が古いまま | Actions が無効になっていないか | Enable workflow |
| 図がおかしい | `data/activity.json` と直前のコミット | おかしいコミットを `git revert` する（履歴を書き換えない） |

## 手元での確認

```bash
python -m pip install --require-hashes --no-deps -r requirements.txt
python -m unittest discover -s tests -v
python scripts/validate.py data assets
python scripts/update_activity.py --login Akabeko-1460 --input tests/fixtures/activity-2026-12-07.json --data /tmp/a.json --out /tmp/svg
```

## 表紙・About・Tech Stack を作り直す

制作用のスクリプトは `design/source/` にあります（3D は Blender 5.3、表紙の合成は Pillow と numpy、ラスタライズは Playwright）。
照明の HDRI と表紙専用の書体はリポジトリに含めていません。入手先は `THIRD_PARTY_NOTICES.md` にあります。

```bash
BLENDER=/path/to/blender bash design/source/3d/render_ring.sh desktop   # 160 コマ（スマホ用は mobile）
python design/source/cover.py anim        # still / mobile / mobile-anim も同様
python design/source/sections.py assets   # About と Tech Stack
```

## 変えないこと

- プロフィール画像、Name・Bio・Location・Website、Pinned、Private contributions と Activity overview の設定は、この README から変えない。
- 表紙の名前は「beco」。紅べこの読み方は固定しない（ローマ字の読みを表紙に書かない）。
- 装飾のための人工的なコミットはしない。自動更新は Activity の図とそのデータだけ。
