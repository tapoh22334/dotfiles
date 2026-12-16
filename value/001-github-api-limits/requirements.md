# requirements — EARS の要求

articulation は置かない。受入条件はすべて core として扱う。

| ID | 要求 | 出どころ |
|---|---|---|
| REQ-1 | apply.sh は、どのモードでも GraphQL を呼ばない。GitHub の呼び出しは REST だけにする | #153 |
| REQ-2 | verify は、ボードに載っているかを Project の側の項目で判定する。Organization のリポジトリの Issue がユーザーの Project に載っているときは ✓、載っていないときは ✗ を返す | #153 受入条件 1、#154 |
| REQ-3 | ボードの項目の読み取りは、実行ごとに 1 回(ページの数だけの呼び出し)にする | #154 完了条件 2 |
| REQ-4 | GitHub が上限を返したとき(403・429 と X-RateLimit-Remaining が 0 か Retry-After、本文の rate limit、GraphQL の type RATE_LIMIT)、preflight と verify は「GitHub API rate limit」と表示し、番号の誤り・認証の問題・到達できない Project として表示しない | #153 受入条件 2、#155 |
| REQ-5 | 上限が 300 秒以内に解除されるときは待ち、再試行する。再試行は 3 回までにする。解除されるのがそれより先か、回数を使い切ったら、解除される時刻の目安を表示し、終了コード 75 で止まる | #153 受入条件 3、#155 |
| REQ-6 | apply は、作った Issue の番号を、作った直後に manifest の節に書き戻す | #69 |
| REQ-7 | verify は、番号のない節を、閉じた Issue を含めて題で探す。同じ題が 2 件以上なら ✗ を返し、番号を書くよう求める | 提案 apply-verify-closed-unpinned-c763・apply-verify-no-issue-after-close-673d |
| REQ-8 | CI を待つコマンドは REST だけを使い、確かめる間隔を 60 秒以上にする | #156 |
| REQ-9 | CI を待つコマンドは、チェックが 1 件以上あり、check-runs が success・neutral・skipped、commit status が success のときだけ終了コード 0 で終わる。0 件のまま猶予を過ぎたら 3、時間切れなら 124 で終わる | #156、#165 の完了の条件 |
| REQ-10 | グローバルの CLAUDE.md の CI の項に、待ち方・間隔の下限・コマンドがないときの代わりを書く | #156 |
