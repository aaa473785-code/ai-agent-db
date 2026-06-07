# AIエージェント × SQLite デモ
@"
# AIエージェント × SQLite デモ

Tool useで自律的にDBを調査して回答するAIエージェントのPoC。

## 構成

- agent_demo.py — エージェント本体（Streamlit）
- setup_db.py — デモ用DB初期化（商品・在庫・発注・取引先の4テーブル）

## セットアップ

```powershell
python -m venv venv
venv\Scripts\Activate.ps1
pip install -r requirements.txt
python setup_db.py
streamlit run agent_demo.py
```

## ツール（エージェントが自律的に使い分ける）

1. list_tables — テーブル一覧を確認
2. describe_table — テーブル構造を確認
3. query_database — SQL実行（SELECTのみ）

## モデル選択

Haiku（低コスト） / Sonnet（高精度）を切り替え可能。

## 安全対策

- SELECT以外のSQL実行を拒否
- テーブル名バリデーション
- 入力長500文字・クエリ長1000文字制限
