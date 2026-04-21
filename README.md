# FANZA Real Video Prototype

FANZAの実写動画アフィリエイトサイトを、`出演者 / メーカー / ジャンル / セール / ランキング` で入口設計する前提の単体プロトタイプです。

## Files

- `index.html`: 単体で開けるUIモック
- `data.js`: 画面に流し込む架空データ
- `real-data.local.example.js`: 手元の実データ差し込み用テンプレート
- `fanza_realvideo_material_collection_runbook_2026-04-15.md`: 素材収集と掲載ルールのランブック
- `docs/implementation_task_breakdown_2026-04-15.md`: 実装タスクへの分解
- `docs/data_model_schema_2026-04-15.md`: MVP向けデータモデル設計
- `docs/automation_boundary_2026-04-15.md`: 自動化と手動運用の切り分け

## Notes

- サンプル作品・出演者・メーカー名はすべて架空です。
- 露骨な表現は避け、合法な成人向け配信の情報設計に寄せています。
- `FANZA TV` ではなく、作品単位の一覧導線を作りやすい `FANZA動画` 系のカタログを想定しています。
- 実運用設計では、商品メイン画像と公式の無料動画埋め込みを初期対象にし、サンプル静止画や動画キャプチャ運用は保留にしています。

## Local Override

- `index.html` は起動時に `real-data.local.js` があればそれを優先して読み込みます。
- 実データを流し込みたい場合は `real-data.local.example.js` を複製して `real-data.local.js` を作り、同じディレクトリに置いてください。
- ローカル上書きファイルが無い場合は、従来どおり `data.js` の架空データを表示します。
