# Scene Atlas DMM Application Findings

更新: 2026-04-16

## Confirmed Facts

- Scene Atlas の現行ローカル実体は `file:///C:/Users/muu/sync_project/20260407/affiliate/track-fanza-realvideo-prototype/index.html`
- Chrome 履歴コピー `C:\Users\muu\chrome_profile4_history_retry.db` には、2026-04-16 20:54:42 JST に
  `Scene Atlas | FANZA Real Video Prototype`
  として上記 `file://` URL の閲覧履歴がある
- Edge 履歴コピー `C:\Users\muu\edge_history_retry.db` には、`Scene Atlas` / `FANZA Real Video Prototype` / `localhost:5001`
  に一致する履歴は見つからなかった

## What Was Ruled Out

- `http://localhost:5001/` は Scene Atlas ではない
- Chrome 履歴コピーでは、`localhost:5001` の一致は 2026-02-22 09:13:31 JST の
  `Smart TODO v0.11`
  のみだった
- 2026-04-13 から 2026-04-16 の Chrome 履歴では、Scene Atlas 関連として確認できたのは `file://` URL と DMM/FANZA 側ページのみで、
  `ngrok` `trycloudflare` `pages.dev` `vercel.app` `netlify.app` `github.io` `surge.sh` `onrender.com` `railway.app`
  などの公開ホストは出ていない

## DMM UI Dump Findings

- `C:\Users\muu\dmm_site_regist_dump.html` には `ownerStatus":"disapproval"` が含まれている
- 同ダンプから、掲載サイト URL の値そのものは確認できなかった
- `C:\Users\muu\dmm_affiliate_top_source.html` にも、申請済み掲載サイト URL を直接復元できる情報は見つからなかった

## Local Project Findings

- `README.md` に「サンプル作品・出演者・メーカー名はすべて架空」と明記されている
- `data.js` も架空データ前提の構成で、現状は実運用サイトというよりプロトタイプ色が強い
- PowerShell 履歴 `C:\Users\muu\AppData\Roaming\Microsoft\Windows\PowerShell\PSReadLine\ConsoleHost_history.txt`
  からは、Scene Atlas の公開やローカルサーバ起動に直結するコマンド痕跡は見つからなかった

## Working Conclusion

- 現時点のローカル証拠からは、DMM/FANZA に申請した掲載サイト URL を特定できていない
- 以前の `localhost:5001` 仮説は誤りとして扱うべき
- DMM 側は不承認状態の UI では過去の申請 URL を返していない可能性が高い
- 再現可能な次の打ち手は次の 2 本
  - DMM サポートに、過去に申請した掲載サイト URL の開示可否を問い合わせる
  - 新しい公開 URL を決め、プロトタイプではなく公開用コンテンツに寄せて再申請する

## Recommended Immediate Direction

- 申請 URL の復元を優先するなら、サポート問い合わせ文面を先に作る
- 再申請を優先するなら、少なくとも `架空データのままではない公開ページ` にしてから送る
