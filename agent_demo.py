"""
AIエージェントデモ｜SQLite × Tool use
エージェントが自分でテーブル構造を確認し、SQLを組んでDBを調べ、回答を生成する。
"""
import streamlit as st
import sqlite3
import json
import os
import time

DB_PATH = "demo.db"

# ============================================
# Tool定義（Anthropic API Tool use形式）
# ============================================
TOOLS = [
    {
        "name": "list_tables",
        "description": "データベースのテーブル一覧を返す。最初にこれでどんなテーブルがあるか確認する。",
        "input_schema": {
            "type": "object",
            "properties": {},
            "required": []
        }
    },
    {
        "name": "describe_table",
        "description": "指定したテーブルのカラム名・型・サンプルデータを返す。SQLを書く前にテーブル構造を確認する。",
        "input_schema": {
            "type": "object",
            "properties": {
                "table_name": {
                    "type": "string",
                    "description": "確認したいテーブル名"
                }
            },
            "required": ["table_name"]
        }
    },
    {
        "name": "query_database",
        "description": "SQLiteデータベースにSELECTクエリを実行して結果を返す。SELECTのみ実行可能（INSERT/UPDATE/DELETEは不可）。",
        "input_schema": {
            "type": "object",
            "properties": {
                "sql": {
                    "type": "string",
                    "description": "実行するSELECTクエリ"
                }
            },
            "required": ["sql"]
        }
    }
]

# ============================================
# Tool実行
# ============================================
def execute_tool(name, input_data):
    """ツールを実行して結果を返す"""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    c = conn.cursor()

    try:
        if name == "list_tables":
            c.execute("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name")
            tables = [row["name"] for row in c.fetchall()]
            return json.dumps({"tables": tables}, ensure_ascii=False)

        elif name == "describe_table":
            table = input_data["table_name"]
            # テーブル名のバリデーション（SQLインジェクション対策）
            c.execute("SELECT name FROM sqlite_master WHERE type='table' AND name=?", (table,))
            if not c.fetchone():
                return json.dumps({"error": f"テーブル '{table}' は存在しません"}, ensure_ascii=False)

            c.execute(f"PRAGMA table_info({table})")
            columns = [{"name": row["name"], "type": row["type"], "notnull": bool(row["notnull"])} for row in c.fetchall()]

            c.execute(f"SELECT * FROM {table} LIMIT 3")
            samples = [dict(row) for row in c.fetchall()]

            return json.dumps({"table": table, "columns": columns, "sample_data": samples}, ensure_ascii=False, default=str)

        elif name == "query_database":
            sql = input_data["sql"].strip()

            # SELECTのみ許可（安全対策）
            if not sql.upper().startswith("SELECT"):
                return json.dumps({"error": "SELECTクエリのみ実行可能です"}, ensure_ascii=False)

            # 入力長チェック
            if len(sql) > 1000:
                return json.dumps({"error": "クエリが長すぎます（1000文字以内）"}, ensure_ascii=False)

            c.execute(sql)
            rows = [dict(row) for row in c.fetchall()]
            return json.dumps({"row_count": len(rows), "results": rows[:50]}, ensure_ascii=False, default=str)

        else:
            return json.dumps({"error": f"不明なツール: {name}"}, ensure_ascii=False)

    except Exception as e:
        return json.dumps({"error": str(e)}, ensure_ascii=False)
    finally:
        conn.close()

# ============================================
# エージェントループ
# ============================================
def run_agent(query, api_key, model_id, max_turns=8):
    """エージェントがツールを使いながら自律的に回答する"""
    import anthropic

    client = anthropic.Anthropic(api_key=api_key)
    messages = [{"role": "user", "content": query}]

    system_prompt = """あなたは製造業の在庫管理データベースを調査するAIエージェントです。

ユーザーの質問に答えるために、以下の手順で自律的に行動してください：
1. まず list_tables でテーブル一覧を確認する
2. 必要なテーブルの構造を describe_table で確認する
3. query_database でSQLを実行してデータを取得する
4. 必要に応じて追加のクエリを実行する
5. 取得したデータに基づいて回答する

重要：ツールは1回に1つだけ呼ぶこと。結果を確認してから次のツールを呼ぶ。

回答のルール：
- データベースから取得した事実のみに基づいて回答すること
- 推測する場合は「推測ですが」と明記すること
- 回答の末尾に【参照テーブル】として使用したテーブル名を記載すること
- 具体的な数値や商品コードを含めて回答すること"""

    steps = []
    total_inp, total_out = 0, 0
    t_start = time.time()

    for turn in range(max_turns):
        response = client.messages.create(
            model=model_id,
            max_tokens=1500,
            system=system_prompt,
            tools=TOOLS,
            messages=messages,
        )

        total_inp += response.usage.input_tokens
        total_out += response.usage.output_tokens

        # まず全ブロックを走査してテキストとツール呼び出しを分ける
        tool_calls = []
        for block in response.content:
            if block.type == "text" and block.text:
                steps.append({"type": "text", "content": block.text, "turn": turn + 1})
            elif block.type == "tool_use":
                tool_calls.append(block)

        # ツール呼び出しがなければ最終回答
        if not tool_calls:
            break

        # 1回に1つだけ処理（順次実行を強制）
        block = tool_calls[0]
        tool_name = block.name
        tool_input = block.input
        tool_id = block.id

        # assistantメッセージは最初の1ツールだけ含める
        assistant_content = []
        for b in response.content:
            if b.type == "text":
                assistant_content.append(b)
            elif b.type == "tool_use" and b.id == tool_id:
                assistant_content.append(b)
                break
        messages.append({"role": "assistant", "content": assistant_content})

        steps.append({
            "type": "tool_call",
            "tool": tool_name,
            "input": tool_input,
            "turn": turn + 1,
        })

        result = execute_tool(tool_name, tool_input)

        steps.append({
            "type": "tool_result",
            "tool": tool_name,
            "result": result,
            "turn": turn + 1,
        })

        # ツール結果を返す
        messages.append({
            "role": "user",
            "content": [{"type": "tool_result", "tool_use_id": tool_id, "content": result}]
        })

    elapsed = time.time() - t_start
    return steps, total_inp, total_out, elapsed

# ============================================
# コスト計算
# ============================================
def calc_cost(inp, out, model):
    rates = {"haiku": {"i": 1.0, "o": 5.0}, "sonnet": {"i": 3.0, "o": 15.0}}
    r = rates.get(model, rates["haiku"])
    usd = (inp / 1e6) * r["i"] + (out / 1e6) * r["o"]
    return round(usd * 150, 2)

# ============================================
# Streamlit UI
# ============================================
def main():
    st.set_page_config(page_title="AIエージェントデモ", page_icon="🤖", layout="wide")
    st.title("🤖 AIエージェントデモ")
    st.caption("SQLite × Tool use｜エージェントが自律的にDBを調査して回答する")

    # DB存在チェック
    if not os.path.exists(DB_PATH):
        st.error(f"データベースが見つかりません。先に `python setup_db.py` を実行してください。")
        return

    # サイドバー
    with st.sidebar:
        st.header("⚙️ 設定")
        model_choice = st.radio("モデル", ["Haiku（低コスト）", "Sonnet（高精度）"], index=0)
        model_map = {"Haiku（低コスト）": "claude-haiku-4-5-20251001", "Sonnet（高精度）": "claude-sonnet-4-6"}
        model_id = model_map[model_choice]
        model_short = "haiku" if "haiku" in model_id else "sonnet"

        api_key = os.environ.get("ANTHROPIC_API_KEY", "")
        if not api_key:
            api_key = st.text_input("Anthropic APIキー", type="password")
        if api_key:
            st.success("API設定済み ✓")
        else:
            st.warning("APIキーを入力してください")

        st.divider()

        # DB情報
        st.header("📊 データベース情報")
        conn = sqlite3.connect(DB_PATH)
        c = conn.cursor()
        c.execute("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name")
        tables = [row[0] for row in c.fetchall()]
        for t in tables:
            c.execute(f"SELECT COUNT(*) FROM {t}")
            count = c.fetchone()[0]
            st.caption(f"📋 {t}（{count}件）")
        conn.close()

        st.divider()
        st.header("🔧 ツール一覧")
        st.caption("エージェントが使えるツール：")
        st.caption("1. **list_tables** — テーブル一覧")
        st.caption("2. **describe_table** — テーブル構造確認")
        st.caption("3. **query_database** — SQL実行（SELECTのみ）")

    # メイン
    st.markdown("---")

    # サンプル質問
    samples = [
        "在庫が発注点を割っている商品を教えて",
        "今発注中の商品はいくつある？合計金額は？",
        "ABC-1234の在庫状況と最近の発注履歴を調べて",
        "取引先の評価が低いところはどこ？",
        "来週届く予定の発注はある？",
        "保護具の在庫は十分？",
        "一番高い発注はどれ？",
    ]
    selected = st.selectbox("サンプル質問", ["（自由入力）"] + samples)
    query = st.text_input("質問を入力", value="" if selected == "（自由入力）" else selected)

    if not query:
        st.caption("質問を入力するか、サンプルを選んでください。")
        return

    if len(query) > 500:
        st.error("質問は500文字以内にしてください。")
        return

    if not api_key:
        st.warning("サイドバーでAPIキーを設定してください。")
        return

    if st.button("🤖 エージェント実行", type="primary", use_container_width=True):

        with st.spinner("エージェントがDBを調査中..."):
            steps, total_inp, total_out, elapsed = run_agent(query, api_key, model_id)

        # 結果表示
        st.markdown("---")

        # エージェントの思考過程
        st.subheader("🔍 エージェントの行動ログ")
        for step in steps:
            if step["type"] == "tool_call":
                tool = step["tool"]
                inp_data = step["input"]
                if tool == "query_database":
                    st.code(inp_data.get("sql", ""), language="sql")
                elif tool == "describe_table":
                    st.markdown(f"🔧 **{tool}**(`{inp_data.get('table_name', '')}`)")
                else:
                    st.markdown(f"🔧 **{tool}**()")

            elif step["type"] == "tool_result":
                with st.expander(f"📋 {step['tool']} の結果", expanded=False):
                    try:
                        result = json.loads(step["result"])
                        st.json(result)
                    except:
                        st.text(step["result"])

            elif step["type"] == "text":
                st.markdown(step["content"])

        # 速度・コスト
        st.markdown("---")
        st.subheader("⏱️ 速度とコスト")
        c1, c2, c3, c4 = st.columns(4)

        tool_calls = len([s for s in steps if s["type"] == "tool_call"])
        cost = calc_cost(total_inp, total_out, model_short)

        c1.metric("処理時間", f"{elapsed:.1f}秒")
        c2.metric("ツール呼び出し", f"{tool_calls}回")
        c3.metric("トークン", f"入{total_inp} / 出{total_out}")
        c4.metric("API費用", f"¥{cost}")

        # 月間試算
        with st.expander("💰 月間コスト試算"):
            for vol in [100, 500, 1000, 3000]:
                monthly = round(cost * vol, 0)
                st.markdown(f"月{vol}回: **¥{monthly:,.0f}**")

    # フッター
    st.markdown("---")
    st.caption("※ PoCデモです。エージェントはSELECTのみ実行可能（データ変更不可）。データはダミーです。")

if __name__ == "__main__":
    main()
