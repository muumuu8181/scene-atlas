window.realPrototypeData = {
  brand: {
    name: "Scene Atlas",
    label: "Local Real Data Preview",
    statement: "手元の実データを優先表示するローカル用オーバーライド。",
  },
  metrics: [
    { value: "3", label: "投入作品", note: "まずは数本だけで見え方を確認" },
    { value: "3", label: "詳細ページ", note: "作品単位の導線を確認" },
    { value: "2", label: "一覧軸", note: "ランキング / 出演者など最小で開始" },
    { value: "1", label: "動画面", note: "埋め込みの見え方を確認" },
  ],
  feeds: [
    {
      id: "ranking",
      label: "テスト表示",
      description: "ここに手元で確認した実作品データを入れて見え方を確認する。",
    },
  ],
  works: [
    {
      id: "replace-01",
      title: "REPLACE_WITH_REAL_TITLE",
      feed: "ranking",
      performer: "REPLACE_WITH_PERFORMER",
      maker: "REPLACE_WITH_MAKER",
      series: "REPLACE_WITH_SERIES",
      price: "¥0,000",
      badge: "確認用",
      runtime: "000 min",
      tone: "短い説明",
      tags: ["タグ1", "タグ2"],
      summary: "ここに自作の短い紹介文を入れる。",
    },
  ],
  performers: [
    {
      name: "REPLACE_WITH_PERFORMER",
      role: "出演者導線",
      lead: "代表作やメーカー横断の導線確認に使う。",
      stats: "代表作 1 / 対応メーカー 1 / セール掲載 0",
    },
  ],
  makers: [
    {
      name: "REPLACE_WITH_MAKER",
      focus: "メーカー説明",
      note: "比較導線に使う。",
    },
  ],
  campaigns: [
    {
      title: "ローカル確認用ブロック",
      body: "比較記事やセール特集の代替として最低限だけ置く。",
    },
  ],
  blueprint: [
    {
      axis: "出演者",
      count: "1",
      template: "/performers/{slug}",
      purpose: "手元データでURL設計を確認する。",
    },
  ],
  detail: {
    title: "REPLACE_WITH_REAL_TITLE",
    performer: "REPLACE_WITH_PERFORMER",
    maker: "REPLACE_WITH_MAKER",
    series: "REPLACE_WITH_SERIES",
    releaseDate: "2026-04-15",
    price: "¥0,000",
    runtime: "000 min",
    tags: ["タグ1", "タグ2"],
    bullets: [
      "ここは自作紹介文の要点に差し替える。",
      "関連作品や出演者一覧へ戻る導線を確認する。",
      "CTAと埋め込みの位置関係を確認する。",
    ],
    sampleVideo: {
      label: "Sample Movie Slot",
      caption: "公式の無料動画埋め込みを使う場合の見え方確認用。",
      note: "このファイルはローカル専用。公開前に実データが混ざっていないか確認する。",
    },
    sampleStills: [
      { title: "Still 01", tone: "未使用" },
      { title: "Still 02", tone: "未使用" },
      { title: "Still 03", tone: "未使用" },
      { title: "Still 04", tone: "未使用" },
    ],
  },
};
