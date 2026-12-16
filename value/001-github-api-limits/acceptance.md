# acceptance — 受入シナリオ

| ID | 流れ | シナリオ | 確かめ方 |
|---|---|---|---|
| AC-1 | UF-1 | Organization の Issue がユーザーのボードに載っていれば ✓ | test_apply.sh「org issue on a user board verifies」、実際の gh で ops の manifest を --verify |
| AC-2 | UF-1 | 載っていなければ ✗。別のリポジトリの同じ番号は数えない | test_apply.sh「off the board fails, even when another repo has the same number」 |
| AC-3 | UF-1 | アーカイブした項目は ✗ と表示する | test_apply.sh「an archived item is reported」 |
| AC-4 | UF-1 | 移管したリポジトリは新しい名前で確かめる | test_apply.sh「a transferred repo is checked under its new name」 |
| AC-5 | UF-1 | apply は作成・親子付け・ボードへの追加に REST を使い、verify が通る | test_apply.sh「apply creates, links and boards a tree, then verifies」。偽の gh は GraphQL を拒む |
| AC-6 | UF-1・UF-3 | 作った番号が manifest に書き戻され、再実行は既存として扱う | test_apply.sh「apply writes the created numbers…」「a rerun adopts…」、実際の gh で ops の Task を起票 |
| AC-7 | UF-2 | 番号のない閉じた節を題で見つける | test_apply.sh「verify finds a closed node without a number by its title」 |
| AC-8 | UF-3 | 長い上限は preflight と verify で上限として表示し、75 で止まる | test_apply.sh「a long limit in preflight…」「a long limit in verify…」 |
| AC-9 | UF-3 | 短い上限は待ち、続ける。再試行の回数は限られる | test_apply.sh「a short limit is waited out…」「the retries are bounded」 |
| AC-10 | UF-4 | pending を待ち、pass で 0、失敗で 1、0 件で 3、時間切れで 124、間隔は 60 秒以上 | test_gh_ci_wait.sh の 10 件、実際の gh で #152 と #165 |
| AC-11 | UF-4 | CLAUDE.md の CI の項に待ち方が書かれている | PR の差分 |
