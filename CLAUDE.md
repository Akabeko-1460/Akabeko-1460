# CLAUDE.md — プロフィール README

共通ルールは code-workspace の CLAUDE.md・GITHUB_RULES.md を継承する。ここにはこのリポジトリ固有のことだけを書く。

- この README から、プロフィール画像・Name・Bio・Location・Website・Pinned・Private contributions と Activity overview の設定を変えない。
- 表紙の名前は「beco」。紅べこの読み方（Akabeko、Curenaibeko、Benibeko など）を固定しない。ローマ字の読みを表紙に書かない。
- 閲覧者が読んで意味の分かる言葉だけを置く。企画名や飾りの文言を入れない。
- ライトモードの地は白（#FFFFFF）。
- 装飾のための人工的なコミットをしない。自動更新は `assets/generated/` と `data/` だけ。
- README の `<source media>` に `prefers-color-scheme` を書かない（GitHub が書き換える）。テーマはリンクの href の `#gh-dark-mode-only` で分ける。
- 変更後は `python -m unittest discover -s tests` と `python scripts/validate.py data assets` を通す。保守の手順は MAINTENANCE.md。
