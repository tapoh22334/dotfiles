---
id: how-to-know-secret-scan-ran
kind: question
parent: 002-global-secret-hooks-build
themes: [secret-check-hooks]
title: "検査が最後まで実行されたことを、全体のフックはどうすれば確かめられるか"
status: answered
date: 2026-12-25
sources: ["https://github.com/tapoh22334/dotfiles/issues/242"]
---

全体のフックは gitleaks の終了コードだけで判定していた。検査が実行されなかった push も、成功で終わることがあった。
達成の条件: 検査が実行されなかったときに止まり、警告が出ただけの普通の push は通る方法を、一時のリポジトリで確かめる。
