# Part 3 : Streamlit in Snowflake で不良リスクから対処までを進める（45分）

## シナリオ

Part 2 で、未検査ロットの不良確率（`MFG_HANDSON_DB.ML.LOT_DEFECT_PREDICTIONS`）を予測しました。
しかし、品質担当が毎朝知りたいのは、確率の一覧ではなく **「何をすればよいか」** です。

この Part では、品質担当が次の順に業務を進めるアプリを、CoCo に Streamlit in Snowflake で作らせます。

| 画面（タブ） | 品質担当がすること |
|---|---|
| 1. リスク一覧 | 不良確率のしきい値で絞り、危ないロットを見る |
| 2. 要因 | ロットごとに「なぜ危ないか」を見る。ライン・材料ロット単位でまとめて対処できる対象を見つける |
| 3. 対処 | 推奨の対処を選び、依頼先・期限・依頼文を決めて依頼する |
| 4. 対処の状況 | 依頼した対処を、未着手・対応中・完了で更新する |

使うテーブルとビューは次のとおりです。

| 名前 | 内容 | 作るところ |
|---|---|---|
| `ML.LOT_DEFECT_PREDICTIONS` | 未検査ロットの不良確率 | Part 2 |
| `DEV.FCT_LOT_FEATURES` | ロット単位の特徴量（材料ロットを含む） | Part 1 |
| `ML.LOT_RISK_FACTORS` | ロットごとの不良の要因（金型温度のずれ・樹脂の水分・保全からの日数） | この Part の手順 1 |
| `ML.ACTION_CATALOG` | 要因ごとの推奨の対処と、依頼文のテンプレート | `setup.sql`（作成済み） |
| `ML.ACTION_REQUESTS` | アプリから出した依頼と、その状況 | `setup.sql`（作成済み。最初は 0 件） |

```sql
-- コンテキスト設定
USE ROLE ACCOUNTADMIN;
USE WAREHOUSE MFG_HANDSON_WH;
USE SCHEMA MFG_HANDSON_DB.ML;
```

```sql
-- 推奨の対処のマスタ
SELECT action_id, factor, target_level, action_name, owner_team
FROM action_catalog
ORDER BY action_id;
```

> `LOT_DEFECT_PREDICTIONS` がない場合は、Part 2 の正解例 `answers/part2_ml_answer.ipynb` を実行してください。

---
## 1. 要因を判定するビューを作る（5分）

`answers/streamlit_app/risk_factors.sql` を開き、「すべて実行」します。
未検査ロットごとに、次の基準に当てはまる要因を 1 行ずつ出すビュー `LOT_RISK_FACTORS` ができます。

| 要因 | 基準（演習用の例） | 理由 |
|---|---|---|
| 金型温度のずれ | 目標から 3℃ 以上ずれている | 金型温度が適切でないと、ショートショット・ヒケ・ソリなどが出る |
| 樹脂の水分 | 吸湿する樹脂（PBT・ABS・PC）で、水分が 0.18% 以上 | 乾燥が足りないと、シルバー（銀条）・気泡・強度の低下が出る。PP・POM は吸湿しにくいので対象にしない |
| 保全からの日数 | 前回の保全から 35 日以上 | ヒーターの断線やベント（ガス抜き）の詰まりが、ショートショットやガス焼けにつながる |

> 基準の数値は演習用の例です。実際の案件では、製品と材料ごとの管理基準（材料メーカーの推奨条件など）に合わせます。

---
## 2. Streamlit のアプリを作り、リスク一覧を作らせる（10分）

1. Workspaces のファイル一覧の上で **+ Add new » Streamlit app** を選ぶ
2. アプリのフォルダができ、ひな形のコード（`streamlit_app.py`）が開く。**Run** でひな形が表示されることを確かめる
3. 画面右側の **CoCo** のパネルを開き、次の依頼文を送る

```text
このフォルダの streamlit_app.py を、品質担当向けのアプリに書き換えてください。

- 画面を 4 つのタブ（1. リスク一覧、2. 要因、3. 対処、4. 対処の状況）に分ける。この依頼では 1 だけを作る
- データは MFG_HANDSON_DB.ML.LOT_DEFECT_PREDICTIONS と MFG_HANDSON_DB.DEV.FCT_LOT_FEATURES を LOT_ID で結合して読む
- 画面の上部に、不良確率のしきい値のスライダー（0〜1、既定 0.3）を置き、すべてのタブで使う
- 1. リスク一覧: 未検査ロット数、しきい値以上のロット数を表示し、しきい値以上のロットを不良確率の高い順に一覧にする。ライン別のロット数を棒グラフにする
- データは st.connection("snowflake") で読む
- 追加のパッケージは使わない（pyproject.toml は変えない）
- 書き換える前に、画面の構成を見せて確認を取る
```

CoCo が示した画面の構成を読んでから承認し、**Run** でアプリを表示します。
しきい値を動かすと、件数・一覧・グラフが変わることを確かめてください。

> 追加のパッケージを使うと、PyPI からパッケージを取得するための外部アクセス統合（EAI）が必要になります。
> 依頼文で「追加のパッケージは使わない」と指定しているのはこのためです。

---
## 3. CoCo に要因と対処のタブを作らせる（15分）

```text
2. 要因 と 3. 対処 のタブを作ってください。

2. 要因
- MFG_HANDSON_DB.ML.LOT_RISK_FACTORS（LOT_ID, LINE_ID, MATERIAL_LOT, FACTOR, FACTOR_LABEL, EVIDENCE, DEFECT_PROBABILITY）を使う
- しきい値以上のロットについて、同じ要因のロットを、金型温度のずれ（MOLD_TEMP）と保全からの日数（MAINTENANCE）はラインごと、
  樹脂の水分（MOISTURE）は材料ロットごとにまとめ、ロット数と平均不良確率の多い順に「まとめて対処できる対象」として表示する
- その下に、ロットごとの要因と根拠を表示する

3. 対処
- 2 のまとめた対象から 1 つを選ぶと、MFG_HANDSON_DB.ML.ACTION_CATALOG から、その要因（FACTOR）の推奨の対処を選べるようにする
- ロット単位で対処する場合は、FACTOR が COMMON の対処（全数検査・出荷の保留など）を選べるようにする
- 依頼先（OWNER_TEAM）、期限、依頼文を入力する。依頼文の初期値は、ACTION_CATALOG の REQUEST_TEMPLATE の
  {target}・{n_lots}・{avg_prob}・{evidence} に値を入れたものにする
- 「依頼する」で MFG_HANDSON_DB.ML.ACTION_REQUESTS に保存する。CREATED_BY には st.user のユーザー名を入れる
- 入力値は SQL の文字列に埋め込まず、パラメータで渡す
```

アプリを **Run** し、次のことを確かめてください。

- 「まとめて対処できる対象」の上位に、**ライン L03 の金型温度のずれ** と、**PBT や ABS の材料ロットの樹脂の水分** が出る
- ロットごとに対処するのではなく、ライン 1 つ・材料ロット 1 つに対処すれば、まとめて何件のロットのリスクを下げられるかが分かる

> 「入力値をパラメータで渡す」は、入力された文字列で SQL が書き換えられる問題（SQL インジェクション）を防ぐための指定です。
> CoCo が作ったコードで、`INSERT` 文に入力値が直接つながれていないかを確認してください。

---
## 4. CoCo に対処の状況のタブを作らせ、依頼を出す（10分）

```text
4. 対処の状況 のタブを作ってください。
- MFG_HANDSON_DB.ML.ACTION_REQUESTS を ACTION_CATALOG と結合し、対処の名前・対象・依頼先・期限・依頼文・状況を新しい順に一覧にする
- 状況（STATUS）だけを、未着手・対応中・完了 から選んで変えられるようにし、「状況を保存」で UPDATE する
```

1. 3. 対処 のタブで、ライン L03 の金型温度のずれと、材料ロットの樹脂の水分について、1 件ずつ依頼を出す
2. 4. 対処の状況 のタブで、片方の状況を「対応中」に変えて保存する
3. 次の SQL で、依頼と状況がテーブルに入ったことを確かめる

```sql
-- アプリから出した依頼と、その状況
SELECT r.status, c.action_name, r.target_level, r.target_id, r.lot_count, r.owner_team, r.due_date, r.created_by, r.created_at
FROM MFG_HANDSON_DB.ML.action_requests AS r
JOIN MFG_HANDSON_DB.ML.action_catalog AS c ON c.action_id = r.action_id
ORDER BY r.created_at DESC;
```

> **CoCo で作成できなかった場合:** `answers/streamlit_app/streamlit_app.py` の内容を、
> 手順 2 で作った `streamlit_app.py` に貼り付けて **Run** してください。

---
## 5. アプリを公開する（5分）

1. エディタ右上の **Deploy** を選ぶ
2. 保存先に `MFG_HANDSON_DB.ML`、クエリ用のウェアハウスに `MFG_HANDSON_WH` を選び、デプロイする
3. 表示された URL を開き、Workspaces の外でもアプリが使えることを確かめる

ほかのユーザーに使ってもらうには、アプリの所有ロールから、使う人のロールに USAGE 権限を付けます。

---
## 発展課題（テンプレートを使う・任意）

時間が余った場合は、次の 2 つのテンプレートを CoCo に渡して、機能を足させてください。

### A. AI で依頼文を整える

正解例の `answers/streamlit_app/streamlit_app.py` には、テンプレートから作った依頼文を `AI_COMPLETE` で整えるボタンがあります。

```text
3. 対処 のタブに「AI で依頼文を整える」ボタンを足してください。
answers/streamlit_app/streamlit_app.py の「AI で依頼文を整える」の部分と同じように、
SELECT AI_COMPLETE(?, ?) にモデル名とプロンプトをパラメータで渡し、結果を依頼文の欄に入れてください。
プロンプトでは「事実と数値は変えない」ことを指示してください。
```

> AI が整えた依頼文は、依頼する前に必ず読み、事実と数値が変わっていないかを確認してください。
> 使える AI のモデルは、リージョンとアカウントの設定で変わります。

### B. 条件を変えたら不良確率がどうなるか

`answers/streamlit_app/templates/what_if.py` は、Part 2 で登録したモデルを SQL（`MODEL(...)!PREDICT_PROBA`）で呼び、
金型温度のずれ・樹脂の水分・保全からの日数を変えたときの不良確率を計算する例です。

```text
answers/streamlit_app/templates/what_if.py を読んで、2. 要因 のタブでロットを 1 つ選ぶと、
what_if_section() で条件を変えたときの不良確率が見られるようにしてください。
```

> このテンプレートは、Part 2 の正解例のモデル（入力の列が `make_features()` と同じ）を前提にしています。
> 自分で CoCo に作らせたモデルを使う場合は、`SHOW FUNCTIONS IN MODEL MFG_HANDSON_DB.ML.LOT_DEFECT_MODEL` で入力の列を確かめ、合わせてください。

---
## この Part で分かること

| 観点 | Part 2 までの状態 | Part 3 の後 |
|---|---|---|
| 予測結果を見る人 | SQL を書けるデータ担当 | SQL を書かない現場の品質担当 |
| 分かること | ロットごとの不良確率 | なぜ危ないか、どこにまとめて対処すればよいか |
| 対処の記録 | 残らない（会議のメモや口頭） | 依頼と状況がテーブルに残り、集計や効果の確認に使える |

次の講師デモでは、同じ予測結果を App Runtime のアプリで表示し、Streamlit in Snowflake との使い分けを説明します。

### 参考にした資料

- 樹脂の乾燥: PBT・PC・ABS などの吸湿性の樹脂は成形前の乾燥が要り、PP は吸湿しにくい
  （[旭化成 Polypropylene Processing Guidelines](https://www.asahi-kasei-plastics.com/wp-content/uploads/2024/07/asahikasei_polypropyleneprocessingguide_2018_0.pdf)、
  [射出成形の不良改善について（射出成形.jp）](https://www.injection-molding.jp/solution/how-to-improve-the-defects-of-injection-molded-products)）
- 成形不良の原因と対策: 金型温度・ヒーター・ベントと、ショートショット・ヒケ・ガス焼けなどの関係
  （[旭化成 トラブル対策（射出成形編）](https://www.asahi-kasei.co.jp/suntec/ja/trouble/pdf/trouble-SyasyutsuSeikei.pdf)、
  [射出成形における成形不良の原因と対策まとめ（日邦産業）](https://www.nip.co.jp/nippotech/imperfectmolding/2858658.html)）
