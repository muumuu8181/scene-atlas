# Data Model Schema

更新日: 2026-04-15

## 設計方針

このプロトタイプの保存設計は、次の分離を前提にします。

- `取得した事実` と `公開してよい表示データ` を分ける
- `APIで自動取得できる値` と `手動確認が必要な値` を分ける
- `作品` と `出演者 / メーカー / シリーズ / ジャンル` を正規化する
- `サンプル静止画` は初期スキーマに入れない

## コアエンティティ

### `works`

| column | type | required | note |
|---|---|---:|---|
| `id` | uuid | yes | 内部ID |
| `content_id` | text | yes | DMM系の作品識別子。重複排除の主軸 |
| `product_id` | text | yes | 商品識別子 |
| `title` | text | yes | 作品タイトル |
| `slug` | text | yes | 詳細ページURL用 |
| `floor` | text | yes | 初期は `videoa` 固定想定 |
| `service` | text | yes | `fanza_video` など内部分類 |
| `maker_id` | uuid | no | メーカー参照 |
| `series_id` | uuid | no | シリーズ参照 |
| `release_date` | date | no | 発売日 |
| `runtime_minutes` | integer | no | 再生時間 |
| `price_current` | integer | no | 現在価格を整数で保持 |
| `price_list` | integer | no | 通常価格 |
| `product_url` | text | no | APIや公式導線の基準URL |
| `affiliate_url` | text | no | 最終的に使う送客URL |
| `main_image_url` | text | no | 商品メイン画像 |
| `large_image_url` | text | no | 拡大画像。利用可能時のみ |
| `sample_movie_embed_html` | text | no | PC共有機能由来の埋め込みコード |
| `sample_capture_allowed` | boolean | yes | 初期値 `false` |
| `copy_status` | text | yes | `draft / reviewed / approved` |
| `affiliate_status` | text | yes | `unknown / confirmed / blocked` |
| `media_status` | text | yes | `image_only / embed_ready / blocked` |
| `publish_status` | text | yes | `draft / review / published / blocked` |
| `introduced_copy` | text | no | 自作紹介文 |
| `raw_source_updated_at` | timestamptz | no | APIソース更新時刻 |
| `imported_at` | timestamptz | yes | 取り込み時刻 |
| `updated_at` | timestamptz | yes | 最終更新 |

推奨制約:

- unique: `content_id`
- unique: `product_id`
- index: `slug`
- index: `maker_id, release_date desc`
- index: `publish_status, affiliate_status`

### `performers`

| column | type | required | note |
|---|---|---:|---|
| `id` | uuid | yes | 内部ID |
| `name` | text | yes | 表示名 |
| `slug` | text | yes | 一覧URL用 |
| `status` | text | yes | `active / hidden` |
| `note` | text | no | 内部メモ |
| `created_at` | timestamptz | yes | 作成時刻 |
| `updated_at` | timestamptz | yes | 更新時刻 |

注意:

- 顔写真の保存列は持たない

### `makers`

| column | type | required | note |
|---|---|---:|---|
| `id` | uuid | yes | 内部ID |
| `name` | text | yes | メーカー名 |
| `slug` | text | yes | 一覧URL用 |
| `status` | text | yes | `active / hidden` |
| `capture_policy` | text | yes | `unknown / allowed / disallowed` |
| `note` | text | no | メーカー別ルールメモ |
| `created_at` | timestamptz | yes | 作成時刻 |
| `updated_at` | timestamptz | yes | 更新時刻 |

### `series`

| column | type | required | note |
|---|---|---:|---|
| `id` | uuid | yes | 内部ID |
| `maker_id` | uuid | no | 所属メーカー |
| `name` | text | yes | シリーズ名 |
| `slug` | text | yes | 一覧URL用 |
| `status` | text | yes | `active / hidden` |
| `created_at` | timestamptz | yes | 作成時刻 |
| `updated_at` | timestamptz | yes | 更新時刻 |

### `genres`

| column | type | required | note |
|---|---|---:|---|
| `id` | uuid | yes | 内部ID |
| `name` | text | yes | ジャンル名 |
| `slug` | text | yes | タグ一覧URL用 |
| `status` | text | yes | `active / hidden` |

## 中間テーブル

### `work_performers`

| column | type | required | note |
|---|---|---:|---|
| `work_id` | uuid | yes | `works.id` |
| `performer_id` | uuid | yes | `performers.id` |
| `sort_order` | integer | yes | 表示順 |
| `created_at` | timestamptz | yes | 作成時刻 |

制約:

- primary key: `work_id, performer_id`

### `work_genres`

| column | type | required | note |
|---|---|---:|---|
| `work_id` | uuid | yes | `works.id` |
| `genre_id` | uuid | yes | `genres.id` |
| `created_at` | timestamptz | yes | 作成時刻 |

制約:

- primary key: `work_id, genre_id`

## 補助テーブル

### `affiliate_checks`

作品の `affiliate_url` を採用してよいかの確認履歴を残します。

| column | type | required | note |
|---|---|---:|---|
| `id` | uuid | yes | 内部ID |
| `work_id` | uuid | yes | 対象作品 |
| `check_source` | text | yes | `official_tool / manual_note` |
| `result` | text | yes | `confirmed / blocked / unknown` |
| `checked_at` | timestamptz | yes | 確認時刻 |
| `checked_by` | text | no | 手動確認者 |
| `memo` | text | no | 補足 |

### `manual_review_queue`

手動確認が必要な項目をまとめて拾うためのキューです。

| column | type | required | note |
|---|---|---:|---|
| `id` | uuid | yes | 内部ID |
| `work_id` | uuid | yes | 対象作品 |
| `review_type` | text | yes | `sample_movie / affiliate / copy / publish_check` |
| `status` | text | yes | `open / in_progress / done / skipped` |
| `priority` | text | yes | `low / medium / high` |
| `reason` | text | yes | キュー化理由 |
| `created_at` | timestamptz | yes | 作成時刻 |
| `resolved_at` | timestamptz | no | 解決時刻 |

### `import_runs`

取得ジョブ単位の監査ログです。

| column | type | required | note |
|---|---|---:|---|
| `id` | uuid | yes | 内部ID |
| `source_type` | text | yes | `new / ranking / performer / maker / series / genre / sale` |
| `requested_at` | timestamptz | yes | 実行開始 |
| `finished_at` | timestamptz | no | 実行完了 |
| `status` | text | yes | `running / succeeded / failed` |
| `fetched_count` | integer | yes | 取得件数 |
| `upserted_count` | integer | yes | 保存件数 |
| `error_message` | text | no | 失敗時メモ |

## フロント投影用ビュー

フロント側では、正規化テーブルをそのまま読むより、次の投影を返すほうが扱いやすいです。

### 一覧カード用

```json
{
  "id": "work-uuid",
  "slug": "hotel-lounge-reunion",
  "title": "ホテルラウンジの再会",
  "performers": ["Airi K."],
  "maker": "Nocturne Films",
  "series": "Velvet Return",
  "price": 2280,
  "releaseDate": "2026-04-12",
  "mainImageUrl": "https://...",
  "tags": ["人妻", "ドラマ", "長編"],
  "affiliateStatus": "confirmed",
  "publishStatus": "published"
}
```

### 詳細ページ用

```json
{
  "id": "work-uuid",
  "slug": "hotel-lounge-reunion",
  "title": "ホテルラウンジの再会",
  "performers": ["Airi K."],
  "maker": "Nocturne Films",
  "series": "Velvet Return",
  "genres": ["人妻", "ドラマ", "長編"],
  "releaseDate": "2026-04-12",
  "priceCurrent": 2280,
  "priceList": 2980,
  "productUrl": "https://...",
  "affiliateUrl": "https://...",
  "mainImageUrl": "https://...",
  "largeImageUrl": "https://...",
  "sampleMovieEmbedHtml": "<iframe ...></iframe>",
  "introducedCopy": "自作紹介文",
  "affiliateStatus": "confirmed",
  "mediaStatus": "embed_ready",
  "publishStatus": "published"
}
```

## 初期スキーマから外すもの

- サンプル静止画
- 女優顔写真
- 商品紹介文原文
- ユーザーレビュー本文
- キャプチャ素材の派生画像

理由:

- 規約解釈が不安定
- MVPの送客構造には必須ではない
- 手動審査の負荷だけ増える
