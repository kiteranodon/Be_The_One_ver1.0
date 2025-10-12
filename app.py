from flask import (
    Flask,
    redirect,
    url_for,
    render_template,
    request,
    flash,
    session,
    jsonify,
)
from peewee import (
    SqliteDatabase,
    Model,
    AutoField,
    CharField,
    DateTimeField,
    IntegrityError,
)
from datetime import datetime
import os
import re
from openai import OpenAI
from dotenv import load_dotenv

load_dotenv()  # .envからAPIキーをロード
client = OpenAI()

# Flaskの初期化
app = Flask(__name__)
app.secret_key = "your_secret_key"  # セッション利用のため

# データベース設定
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
db_path = os.path.join(BASE_DIR, "peewee_db.sqlite")
db = SqliteDatabase(db_path)


# Peewee Userモデル
class User(Model):
    id = AutoField()
    username = CharField(max_length=50, unique=True)
    password = CharField(max_length=100)
    created_at = DateTimeField(default=datetime.now)

    class Meta:
        database = db
        table_name = "users"


# 分析結果保存用モデル
class AnalysisResult(Model):
    id = AutoField()
    user_id = CharField(max_length=50)  # ユーザーネーム
    speaker_name = CharField(max_length=100)  # 話者名（1人目/2人目）
    character = CharField(max_length=1000)  # 性格分析
    tone = CharField(max_length=1000)  # 口調分析
    mannerism = CharField(max_length=1000)  # 口癖分析
    relation = CharField(max_length=1000)  # 関係性分析
    summary = CharField(max_length=1000)  # 会話要約
    error_message = CharField(max_length=500, null=True)  # エラーメッセージ
    created_at = DateTimeField(default=datetime.now)

    class Meta:
        database = db
        table_name = "analysis_results"


# Beフレキャラクター保存用モデル
class Befriend(Model):
    id = AutoField()
    name = CharField(max_length=50)  # フレンド名
    user_id = CharField(max_length=50)  # ユーザーネーム
    character = CharField(max_length=2000)  # 融合した性格
    tone = CharField(max_length=2000)  # 併せ持つ口調
    mannerism = CharField(max_length=2000)  # 併せ持つ口癖
    relation = CharField(max_length=2000)  # 併せ持つ関係性
    created_at = DateTimeField(default=datetime.now)

    class Meta:
        database = db
        table_name = "befriend"


def save_analysis_result(user_name, speaker_name, analysis_data):
    """分析結果をデータベースに保存"""
    try:
        AnalysisResult.create(
            user_id=user_name,
            speaker_name=speaker_name,
            character=analysis_data.get("character", ""),
            tone=analysis_data.get("tone", ""),
            mannerism=analysis_data.get("mannerism", ""),
            relation=analysis_data.get("relation", ""),
            summary=analysis_data.get("summary", ""),
            error_message=analysis_data.get("error", ""),
        )
        return True
    except Exception as e:
        print(f"分析結果保存エラー: {e}")
        return False


def save_befriend(user_name, betheone_data):
    """Beフレキャラクターをデータベースに保存"""
    try:
        # 既存のBeフレデータがあれば削除（ユーザーごとに1つのみ）
        Befriend.delete().where(Befriend.user_id == session["user_id"]).execute()

        # 新しいBeフレデータを保存
        Befriend.create(
            name=user_name,
            user_id=session["user_id"] if "user_id" in session else "",
            character=betheone_data.get("character", ""),
            tone=betheone_data.get("tone", ""),
            mannerism=betheone_data.get("mannerism", ""),
            relation=betheone_data.get("relation", ""),
        )
        print(f"Debug: Beフレキャラクターを保存しました - user_id: {user_name}")
        return True
    except Exception as e:
        print(f"Beフレキャラクター保存エラー: {e}")
        return False


def create_betheone_character(analyze1, analyze2, user_name):
    """2人の分析結果からBeフレキャラクターを生成

    character: 2人の特徴を融合させた新しい性格を生成
    tone, mannerism, relation: 2人の特徴を併せ持つ状態にする
    """
    try:
        # 性格：2人の特徴を融合させて新しいキャラクターを生成
        char1 = analyze1.get("character", "").strip()
        char2 = analyze2.get("character", "").strip()

        if char1 and char2:
            # 2人の性格を融合した新しい性格として表現
            combined_character = (
                f"{char1}の要素と{char2}の要素が融合した、両者の良さを兼ね備えた個性"
            )
        elif char1:
            combined_character = char1
        elif char2:
            combined_character = char2
        else:
            combined_character = "親しみやすく、バランスの取れた性格"

        # 口調：2人の口調を併せ持つ（切り替えられる状態）
        tone1 = analyze1.get("tone", "").strip()
        tone2 = analyze2.get("tone", "").strip()

        if tone1 and tone2:
            # 両方の口調を持っていることを明示
            combined_tone = f"【1人目の口調】{tone1} 【2人目の口調】{tone2} ※状況に応じて両方の口調を使い分けます"
        elif tone1:
            combined_tone = tone1
        elif tone2:
            combined_tone = tone2
        else:
            combined_tone = "親しみやすい口調"

        # 口癖：2人の口癖を併せ持つ（両方使える状態）
        mannerism1 = analyze1.get("mannerism", "").strip()
        mannerism2 = analyze2.get("mannerism", "").strip()

        if mannerism1 and mannerism2:
            # 両方の口癖を持っていることを明示
            combined_mannerism = f"【1人目の口癖】{mannerism1} 【2人目の口癖】{mannerism2} ※両方の口癖を自然に織り交ぜて使います"
        elif mannerism1:
            combined_mannerism = mannerism1
        elif mannerism2:
            combined_mannerism = mannerism2
        else:
            combined_mannerism = "特徴的な口癖を持つ"

        # 関係性：2人との関係性を併せ持つ
        relation1 = analyze1.get("relation", "").strip()
        relation2 = analyze2.get("relation", "").strip()

        if relation1 and relation2:
            # 両方の関係性を理解していることを明示
            combined_relation = f"【1人目との関係性】{relation1} 【2人目との関係性】{relation2} ※{user_name}さんとは両方の関係性の良い部分を持った関係を築きます"
        elif relation1:
            combined_relation = f"{user_name}さんとは{relation1}"
        elif relation2:
            combined_relation = f"{user_name}さんとは{relation2}"
        else:
            combined_relation = f"{user_name}さんとは親しい友人関係"

        return {
            "character": combined_character,
            "tone": combined_tone,
            "mannerism": combined_mannerism,
            "relation": combined_relation,
            "original_analysis1": analyze1,
            "original_analysis2": analyze2,
        }
    except Exception as e:
        print(f"Beフレキャラクター生成エラー: {e}")
        return {
            "character": "キャラクター生成に失敗しました",
            "tone": "",
            "mannerism": "",
            "relation": "",
            "original_analysis1": analyze1,
            "original_analysis2": analyze2,
        }


def get_greeting():
    """今の時間帯に応じた日本語挨拶を返す"""
    now = datetime.now().hour
    if 5 <= now < 12:
        return "おはようございます"
    elif 12 <= now < 18:
        return "こんにちは"
    else:
        return "こんばんは"


@app.route("/")
def index():
    return redirect(url_for("login"))


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form.get("username")
        password = request.form.get("password")
        if not username or not password:
            flash("ユーザーネームまたはパスワードが未入力です")
            return render_template("login.html")
        try:
            db.connect(reuse_if_open=True)
            user = (
                User.select()
                .where((User.username == username) & (User.password == password))
                .first()
            )
            db.close()
            if user:
                session["user_id"] = user.id
                session["user_name"] = user.username  # ユーザー名もセッションに保存
                flash(f"ようこそ、{user.username}さん")
                return redirect(url_for("dashboard"))
            else:
                flash("ユーザーネームまたはパスワードが違います")
                return render_template("login.html")
        except Exception as e:
            db.close()
            flash(f"エラーが発生しました: {e}")
            return render_template("login.html")
    if "user_id" in session:
        return redirect(url_for("dashboard"))
    return render_template("login.html")


@app.route("/signup", methods=["GET", "POST"])
def signup():
    if request.method == "POST":
        username = request.form.get("username")
        password = request.form.get("password")
        if not username or not password:
            flash("ユーザーネームまたはパスワードが未入力です")
            return render_template("signup.html")
        try:
            db.connect(reuse_if_open=True)
            User.create(username=username, password=password)
            db.close()
            flash("新規登録が完了しました。ログインしてください")
            return redirect(url_for("login"))
        except IntegrityError:
            db.close()
            flash("そのユーザーネームは既に使われています")
            return render_template("signup.html")
        except Exception as e:
            db.close()
            flash(f"エラーが発生しました: {e}")
            return render_template("signup.html")
    if "user_id" in session:
        return redirect(url_for("dashboard"))
    return render_template("signup.html")


@app.route("/logout")
def logout():
    """ログアウト処理"""
    session.clear()  # セッションをすべてクリア
    flash("ログアウトしました", "success")
    return redirect(url_for("login"))


@app.route("/dashboard")
def dashboard():
    if "user_id" not in session:
        return redirect(url_for("login"))
    try:
        db.connect(reuse_if_open=True)
        user = User.get(User.id == session["user_id"])
        db.close()
    except Exception:
        db.close()
        session.pop("user_id", None)
        return redirect(url_for("login"))
    greeting = get_greeting()
    return render_template(
        "dashboard/dashboard.html", greeting=greeting, username=user.username
    )


def detect_conversation_format(text):
    """会話データの形式を自動検出"""
    lines = text.splitlines()[:30]  # 最初の30行をチェック

    formats = {
        "line_format": 0,  # LINE形式: 時時:分分\t話者\t会話本文
        "tab_separated": 0,  # タブ区切り: 話者名\tメッセージ
        "colon_separated": 0,  # コロン区切り: 話者名: メッセージ
        "bracket_separated": 0,  # 括弧区切り: [話者名] メッセージ
        "timestamp_format": 0,  # タイムスタンプ付き: 2024/01/01 12:00 話者名 メッセージ
    }

    for i, line in enumerate(lines):
        line_stripped = line.strip()
        if not line_stripped:
            continue

        # LINE形式の検出: 時時:分分\t話者\t会話本文
        if "\t" in line:
            parts = line.split("\t")
            if len(parts) >= 3:
                # 時間:分の形式かチェック
                time_pattern = r"^\d{1,2}:\d{2}$"
                if re.match(time_pattern, parts[0].strip()):
                    formats["line_format"] += 1
                    continue
            elif len(parts) >= 2:
                formats["tab_separated"] += 1

        # 日付行の検出（LINE形式の特徴）
        date_patterns = [
            r"^\d{4}/\d{1,2}/\d{1,2}\([月火水木金土日]\)$",  # 2014/10/13(月)
            r"^\d{4}年\d{1,2}月\d{1,2}日\([月火水木金土日]\)$",  # 2014年10月13日(月)
        ]
        for pattern in date_patterns:
            if re.match(pattern, line_stripped):
                formats["line_format"] += 1
                break

        # コロン区切り
        if ":" in line and not line.startswith("http"):
            parts = line.split(":", 1)
            if len(parts) == 2 and parts[0].strip() and parts[1].strip():
                formats["colon_separated"] += 1

        # 括弧区切り
        if line_stripped.startswith("[") and "]" in line_stripped:
            formats["bracket_separated"] += 1

        # タイムスタンプ付き
        if re.match(r"\d{4}[/-]\d{1,2}[/-]\d{1,2}", line_stripped):
            formats["timestamp_format"] += 1

    # 最も多く検出された形式を返す
    detected_format = max(formats, key=formats.get)
    return detected_format, formats[detected_format]


def validate_conversation_data(text, filename):
    """会話データの形式を検証"""
    try:
        lines = text.splitlines()
        if not lines:
            return False, "ファイルが空です"

        # 形式を自動検出
        detected_format, count = detect_conversation_format(text)
        print(
            f"Debug: {filename} - 検出された形式: {detected_format} (カウント: {count})"
        )

        # 各形式に応じて検証
        valid_speakers = set()

        for i, line in enumerate(lines[:20]):  # 最初の20行をチェック
            line = line.strip()
            if not line:
                continue

            speaker = None

            if detected_format == "line_format":
                # LINE形式: 時時:分分\t話者\t会話本文
                if "\t" in line and len(line.split("\t")) >= 3:
                    parts = line.split("\t")
                    # 最初の部分が時間:分の形式かチェック
                    if re.match(r"\d{1,2}:\d{2}", parts[0]):
                        speaker = parts[1].strip()

            elif detected_format == "tab_separated" and "\t" in line:
                parts = line.split("\t", 1)
                if len(parts) >= 2 and parts[0].strip():
                    speaker = parts[0].strip()

            elif detected_format == "colon_separated" and ":" in line:
                parts = line.split(":", 1)
                if len(parts) == 2 and parts[0].strip() and parts[1].strip():
                    speaker = parts[0].strip()

            elif (
                detected_format == "bracket_separated"
                and line.startswith("[")
                and "]" in line
            ):
                end_bracket = line.find("]")
                if end_bracket > 1:
                    speaker = line[1:end_bracket].strip()

            elif detected_format == "timestamp_format":
                # タイムスタンプを除去して話者名を抽出
                timestamp_pattern = r"\d{4}[/-]\d{1,2}[/-]\d{1,2}.*?\d{1,2}:\d{2}"
                line_without_timestamp = re.sub(timestamp_pattern, "", line).strip()
                if line_without_timestamp:
                    # 最初の単語を話者名として扱う
                    speaker = (
                        line_without_timestamp.split()[0]
                        if line_without_timestamp.split()
                        else None
                    )

            if speaker and len(speaker) < 50:  # 話者名が長すぎる場合は除外
                valid_speakers.add(speaker)

        if len(valid_speakers) < 2:
            return (
                False,
                f"話者が1人しか見つかりません（見つかった話者: "
                f"{list(valid_speakers)}）",
            )

        return (
            True,
            f"検証OK: {detected_format}形式で" f"{len(valid_speakers)}人の話者を検出",
        )

    except Exception as e:
        return False, f"ファイル検証エラー: {e}"


@app.route("/chat", methods=["GET", "POST"])
def chat():
    if request.method == "POST":
        file1 = request.files.get("file1")
        file2 = request.files.get("file2")
        if (
            file1
            and file2
            and file1.filename.endswith(".txt")
            and file2.filename.endswith(".txt")
        ):
            try:
                txt1 = file1.read().decode(errors="ignore")
                txt2 = file2.read().decode(errors="ignore")

                # 会話データの形式を検証
                valid1, msg1 = validate_conversation_data(txt1, file1.filename)
                valid2, msg2 = validate_conversation_data(txt2, file2.filename)

                if not valid1:
                    flash(
                        f"ファイル1（{file1.filename}）の形式が正しくありません: {msg1}",
                        "error",
                    )
                    return render_template("dashboard/chat_upload.html")

                if not valid2:
                    flash(
                        f"ファイル2（{file2.filename}）の形式が正しくありません: {msg2}",
                        "error",
                    )
                    return render_template("dashboard/chat_upload.html")

                # 検証成功時のみセッションに保存
                session["txt1"] = txt1
                session["txt2"] = txt2
                session["file1_name"] = file1.filename
                session["file2_name"] = file2.filename

                flash(f"ファイル検証成功: {msg1}, {msg2}", "success")
                return redirect(url_for("analyze"))

            except Exception as e:
                flash(f"ファイル読み込みエラー: {e}", "error")
        else:
            flash("両方のファイルを.txtで指定してください", "error")
    return render_template("dashboard/chat_upload.html")


def extract_balanced_json(text):
    """括弧のバランスを考慮してJSONを抽出"""
    try:
        start_idx = text.find("{")
        if start_idx == -1:
            return None

        brace_count = 0
        end_idx = start_idx

        for i, char in enumerate(text[start_idx:], start_idx):
            if char == "{":
                brace_count += 1
            elif char == "}":
                brace_count -= 1
                if brace_count == 0:
                    end_idx = i
                    break

        if brace_count == 0:
            return text[start_idx : end_idx + 1]
        return None
    except Exception:
        return None


def clean_json_string(json_str):
    """JSON文字列をクリーンアップ"""
    if not json_str:
        return json_str

    # 不要な文字を除去
    json_str = json_str.strip()

    # 既にエスケープされた改行文字を一旦元に戻す
    json_str = json_str.replace("\\n", "\n").replace("\\r", "\r")
    json_str = json_str.replace("\\t", "\t")

    # 実際の改行やタブがある場合は削除（JSONの値内ではない）
    # ただし、文字列値内の改行は保持したいので、慎重に処理
    # フォーマットされたJSONの改行とインデントを削除
    import json

    try:
        # まずそのままパース試行
        parsed = json.loads(json_str)
        # 成功したら再度文字列化（改行なし）
        return json.dumps(parsed, ensure_ascii=False)
    except json.JSONDecodeError:
        # パース失敗なら元の文字列を返す
        return json_str


def extract_fallback_analysis(text, speaker):
    """JSON解析に失敗した場合のフォールバック分析"""
    try:
        import re

        print(f"Debug: フォールバック分析開始 - 話者: {speaker}")
        print(f"Debug: フォールバック対象テキスト: {repr(text[:200])}...")

        # 複数のパターンで各項目を抽出
        patterns = {
            "character": [
                r"性格[：:]\s*([^\n\r]+)",
                r"性格.*?([^\n\r]+)",
                r"personality[：:]\s*([^\n\r]+)",
            ],
            "tone": [
                r"口調[：:]\s*([^\n\r]+)",
                r"tone[：:]\s*([^\n\r]+)",
                r"話し方[：:]\s*([^\n\r]+)",
            ],
            "mannerism": [
                r"口癖[：:]\s*([^\n\r]+)",
                r"mannerism[：:]\s*([^\n\r]+)",
                r"よく使う[：:]\s*([^\n\r]+)",
            ],
            "relation": [
                r"関係性[：:]\s*([^\n\r]+)",
                r"relation[：:]\s*([^\n\r]+)",
                r"関係[：:]\s*([^\n\r]+)",
            ],
            "summary": [
                r"要約[：:]\s*([^\n\r]+)",
                r"summary[：:]\s*([^\n\r]+)",
                r"まとめ[：:]\s*([^\n\r]+)",
            ],
        }

        result = {}
        for key, pattern_list in patterns.items():
            found = False
            for pattern in pattern_list:
                match = re.search(pattern, text, re.IGNORECASE)
                if match:
                    result[key] = match.group(1).strip()
                    found = True
                    print(f"Debug: {key}を抽出: {result[key]}")
                    break

            if not found:
                result[key] = ""
                print(f"Debug: {key}の抽出に失敗")

        # 何かしらの情報が抽出できた場合のみ返す
        if any(result.values()):
            result["error"] = ""
            print(f"Debug: フォールバック分析成功: {result}")
            return result
        else:
            print("Debug: フォールバック分析でも情報を抽出できませんでした")
            return None

    except Exception as e:
        print(f"Debug: フォールバック分析エラー: {e}")
        return None


def analyze_with_openai(msglist, speaker, other):
    import os

    try:
        api_key = os.getenv("OPENAI_API_KEY")
        if not api_key:
            return {
                "character": "",
                "tone": "",
                "mannerism": "",
                "relation": "",
                "summary": "",
                "error": "APIキーが未設定です (OPENAI_API_KEY)",
            }
        base_url = os.getenv(
            "OPENAI_BASE_URL"
        )  # 任意: 代替エンドポイントやプロキシを使う場合
        local_client = (
            OpenAI(api_key=api_key, base_url=base_url)
            if base_url
            else OpenAI(api_key=api_key)
        )

        prompt = f"""
以下の会話データから「{speaker}」さんを分析してください。

【会話データ】
{chr(10).join(msglist)}

【分析項目】
1. 性格：話し方や内容から読み取れる性格的特徴
2. 口調：敬語・タメ口・方言・語尾の特徴など
3. 口癖：よく使う表現や言葉のクセ
4. 関係性：相手「{other}」さんとの関係性（友達・家族・恋人・同僚など）
5. 要約：最近の会話で話題になっている内容（2〜3文で簡潔に）

【重要：出力形式】
以下のJSON形式で出力してください。説明文は一切含めず、JSONのみを出力してください：

{{"character": "性格の分析結果", "tone": "口調の特徴", "mannerism": "口癖やよく使う表現", "relation": "関係性の分析", "summary": "会話内容の要約"}}

【注意事項】
- 分析は会話データに基づいて客観的に行ってください
- 推測ではなく、実際の発言内容から読み取れる情報のみを記載してください
- 日本語で自然な文章で表現してください
- JSON以外の説明文は一切含めないでください
- 改行文字や特殊文字は適切にエスケープしてください
- 必ず有効なJSON形式で出力してください
"""
        # モデルの選択（o3はtemperatureをサポートしていないため）
        model = os.getenv("OPENAI_MODEL", "gpt-4o-mini")

        # モデルに応じてパラメータを設定
        api_params = {
            "model": model,
            "messages": [{"role": "user", "content": prompt}],
        }

        # o3以外のモデルの場合はtemperatureを設定
        if not model.startswith("o"):
            api_params["temperature"] = 0.6

        print(f"Debug: 使用モデル: {model}, パラメータ: {api_params.keys()}")

        res = local_client.chat.completions.create(**api_params)
        import json

        # OpenAIレスポンスから内容を取得
        fin = res.choices[0].message.content
        print(f"Debug: OpenAI生レスポンス: {repr(fin)}")

        out = None
        json_str = None

        try:
            # 複数のJSON抽出方法を試行
            extraction_methods = [
                # 方法1: 最初と最後の括弧で抽出
                lambda text: (
                    text[text.find("{") : text.rfind("}") + 1]
                    if "{" in text and "}" in text
                    else None
                ),
                # 方法2: 行ごとにJSONを探す
                lambda text: next(
                    (
                        line.strip()
                        for line in text.split("\n")
                        if line.strip().startswith("{") and line.strip().endswith("}")
                    ),
                    None,
                ),
                # 方法3: 正規表現で抽出（改良版）
                lambda text: (
                    re.search(r"\{[^{}]*(?:\{[^{}]*\}[^{}]*)*\}", text).group()
                    if re.search(r"\{[^{}]*(?:\{[^{}]*\}[^{}]*)*\}", text)
                    else None
                ),
                # 方法4: マルチライン対応の正規表現
                lambda text: (
                    re.search(r"\{.*?\}", text, re.DOTALL).group()
                    if re.search(r"\{.*?\}", text, re.DOTALL)
                    else None
                ),
                # 方法5: 括弧のバランスを考慮した抽出
                lambda text: extract_balanced_json(text),
            ]

            for i, method in enumerate(extraction_methods):
                try:
                    json_str = method(fin)
                    if json_str:
                        print(
                            f"Debug: 方法{i+1}でJSON抽出成功: "
                            f"{repr(json_str[:100])}..."
                        )

                        # 直接パースを試行
                        try:
                            out = json.loads(json_str)
                            print(f"Debug: JSON解析成功（方法{i+1}）: {out}")
                            break
                        except json.JSONDecodeError:
                            # パース失敗したらクリーンアップして再試行
                            cleaned = clean_json_string(json_str)
                            print(
                                f"Debug: クリーンアップ後再試行: "
                                f"{repr(cleaned[:100])}..."
                            )
                            out = json.loads(cleaned)
                            print(
                                f"Debug: JSON解析成功（方法{i+1}、"
                                f"クリーンアップ後）: {out}"
                            )
                            break

                except json.JSONDecodeError as e:
                    print(f"Debug: 方法{i+1}でJSON解析エラー: {e}")
                    continue
                except Exception as e:
                    print(f"Debug: 方法{i+1}でエラー: {e}")
                    continue

            if not out:
                print("Debug: すべてのJSON抽出方法が失敗しました")
                print(f"Debug: 元のテキスト全体: {repr(fin)}")

        except Exception as e:
            print(f"Debug: JSON処理全体でエラー: {e}")
            out = None

        if not out:
            # フォールバック: テキストから情報を抽出
            fallback_result = extract_fallback_analysis(fin, speaker)
            if fallback_result:
                out = fallback_result
            else:
                out = {
                    "character": "AI応答の解析に失敗しました",
                    "tone": "",
                    "mannerism": "",
                    "relation": "",
                    "summary": "分析結果の取得に失敗しました",
                    "error": "JSON解析エラー",
                }
        return out
    except Exception as e:
        # 例外メッセージをそのまま画面に出せるようにする
        return {
            "character": "",
            "tone": "",
            "mannerism": "",
            "relation": "",
            "summary": "",
            "error": f"{type(e).__name__}: {e}",
        }


@app.route("/analyze", methods=["GET", "POST"])
def analyze():
    # 1) POSTでファイルが来ていれば、その場で受け取って解析に使う
    uploaded_file1 = None
    uploaded_file2 = None
    if request.method == "POST":
        uploaded_file1 = request.files.get("file1")
        uploaded_file2 = request.files.get("file2")
        if (
            uploaded_file1
            and uploaded_file2
            and uploaded_file1.filename.endswith(".txt")
            and uploaded_file2.filename.endswith(".txt")
        ):
            try:
                txt1 = uploaded_file1.read().decode(errors="ignore")
                txt2 = uploaded_file2.read().decode(errors="ignore")
                file1_filename = uploaded_file1.filename
                file2_filename = uploaded_file2.filename
            except Exception:
                txt1 = txt2 = None
                file1_filename = file2_filename = None
        else:
            txt1 = txt2 = None
            file1_filename = file2_filename = None
    else:
        txt1 = txt2 = None
        file1_filename = file2_filename = None

    # 2) セッションにある場合はフォールバック
    if not txt1:
        txt1 = session.get("txt1")
    if not txt2:
        txt2 = session.get("txt2")
    if not file1_filename:
        file1_filename = session.get("file1_name")
    if not file2_filename:
        file2_filename = session.get("file2_name")

    # 3) A/B名・ユーザーネーム推定と直近発話抽出（既存ロジックを再利用）
    a_name = b_name = user_name = ""
    latest_msgs_a = []
    latest_msgs_b = []

    if txt1 and txt2:

        def guess_name_from_filename(fn):
            if not fn:
                return ""
            base = fn
            base = re.sub(r"\[LINE\] ", "", base)
            base = re.sub(r"とのトーク.*", "", base)
            base = re.sub(r"\..*$", "", base)
            # base = base.replace(" ", "").replace("　", "")
            return base.strip()

        a_name = guess_name_from_filename(file1_filename)
        b_name = guess_name_from_filename(file2_filename)

        print(f"Debug: ファイル名から推定 - a_name: '{a_name}', b_name: '{b_name}'")

        # 形式に応じて話者名抽出の正規表現を選択
        detected_format1, _ = detect_conversation_format(txt1)
        detected_format2, _ = detect_conversation_format(txt2)

        print(f"Debug: ファイル1の形式: {detected_format1}")
        print(f"Debug: ファイル2の形式: {detected_format2}")

        if detected_format1 == "line_format":
            # LINE形式: 時時:分分\t話者\t会話本文
            # 話者名に数字や記号も含む可能性があるため、より柔軟なパターン
            re_name1 = re.compile(r"^\d{1,2}:\d{2}\t([^\t]+)\t", re.MULTILINE)
        else:
            # 従来の形式: 話者名\tメッセージ
            re_name1 = re.compile(r"\t?([\wぁ-んァ-ヶ一-龠A-Za-z0-9]+)\t")

        if detected_format2 == "line_format":
            # LINE形式: 時時:分分\t話者\t会話本文
            # 話者名に数字や記号も含む可能性があるため、より柔軟なパターン
            re_name2 = re.compile(r"^\d{1,2}:\d{2}\t([^\t]+)\t", re.MULTILINE)
        else:
            # 従来の形式: 話者名\tメッセージ
            re_name2 = re.compile(r"\t?([\wぁ-んァ-ヶ一-龠A-Za-z0-9]+)\t")

        # テキスト全体から話者名を抽出（最初の50行）
        if detected_format1 == "line_format":
            names1 = re_name1.findall(txt1)
        else:
            names1 = re_name1.findall("\n".join(txt1.splitlines()[:50]))

        if detected_format2 == "line_format":
            names2 = re_name2.findall(txt2)
        else:
            names2 = re_name2.findall("\n".join(txt2.splitlines()[:50]))

        print(f"Debug: ファイル1の話者候補: {names1[:10]}")  # 最初の10個のみ表示
        print(f"Debug: ファイル2の話者候補: {names2[:10]}")  # 最初の10個のみ表示

        # ファイル内容のサンプルを表示（デバッグ用）
        print("Debug: ファイル1の最初の10行:")
        for i, line in enumerate(txt1.splitlines()[:10]):
            print(f"  {i+1}: {repr(line)}")
        print("Debug: ファイル2の最初の10行:")
        for i, line in enumerate(txt2.splitlines()[:10]):
            print(f"  {i+1}: {repr(line)}")

        # 正規表現のテスト
        print("Debug: 正規表現テスト:")
        if detected_format1 == "line_format":
            test_regex1 = re.compile(r"\d{1,2}:\d{2}\t([^\t]+)\t")
            print("Debug: ファイル1のLINE形式正規表現テスト:")
            for i, line in enumerate(txt1.splitlines()[:5]):
                matches = test_regex1.findall(line)
                print(f"  {i+1}: {repr(line)} -> マッチ: {matches}")
        else:
            test_regex1 = re.compile(r"\t?([\wぁ-んァ-ヶ一-龠A-Za-z0-9]+)\t")
            print("Debug: ファイル1の従来形式正規表現テスト:")
            for i, line in enumerate(txt1.splitlines()[:5]):
                matches = test_regex1.findall(line)
                print(f"  {i+1}: {repr(line)} -> マッチ: {matches}")

        if detected_format2 == "line_format":
            test_regex2 = re.compile(r"\d{1,2}:\d{2}\t([^\t]+)\t")
            print("Debug: ファイル2のLINE形式正規表現テスト:")
            for i, line in enumerate(txt2.splitlines()[:5]):
                matches = test_regex2.findall(line)
                print(f"  {i+1}: {repr(line)} -> マッチ: {matches}")
        else:
            test_regex2 = re.compile(r"\t?([\wぁ-んァ-ヶ一-龠A-Za-z0-9]+)\t")
            print("Debug: ファイル2の従来形式正規表現テスト:")
            for i, line in enumerate(txt2.splitlines()[:5]):
                matches = test_regex2.findall(line)
                print(f"  {i+1}: {repr(line)} -> マッチ: {matches}")

        set1 = set(names1)
        set2 = set(names2)
        user_candidates = [
            u
            for u in list(set1 & set2)
            if not u.isdigit() and not (len(u) > 1 and u.isnumeric())
        ]
        user_name = user_candidates[0] if user_candidates else ""

        print(f"Debug: 共通話者候補: {user_candidates}")
        print(f"Debug: 推定ユーザー名: '{user_name}'")

        # 名前の正規化関数（スペース、全角半角を削除）
        def normalize_name(name):
            if not name:
                return ""
            return name.replace(" ", "").replace("　", "").strip()

        # ファイル1から会話相手を選択
        if a_name == user_name:
            # user_name以外の話者を取得
            candidates1 = [n for n in set(names1) if n != user_name]
            if candidates1:
                a_name = candidates1[0]
            print(f"Debug: ファイル1からa_nameを選択: '{a_name}'")

        # ファイル2から会話相手を選択（a_nameと重複しないように）
        if b_name == user_name:
            # user_nameとa_nameを除外（正規化して比較）
            candidates2 = [
                n
                for n in set(names2)
                if n != user_name and normalize_name(n) != normalize_name(a_name)
            ]
            if candidates2:
                b_name = candidates2[0]
            else:
                # a_nameと重複しても仕方ない場合
                candidates2_fallback = [n for n in set(names2) if n != user_name]
                if candidates2_fallback:
                    b_name = candidates2_fallback[0]
            print(f"Debug: ファイル2からb_nameを選択: '{b_name}'")

        # 最終チェック: a_nameとb_nameが同じ場合の対処
        if normalize_name(a_name) == normalize_name(b_name):
            print(
                f"Warning: a_nameとb_nameが同一人物 - "
                f"a_name: '{a_name}', b_name: '{b_name}'"
            )
            # ファイル1から別の話者を探す
            other_speakers_1 = [
                n
                for n in set(names1)
                if normalize_name(n) != normalize_name(b_name) and n != user_name
            ]
            # ファイル2から別の話者を探す
            other_speakers_2 = [
                n
                for n in set(names2)
                if normalize_name(n) != normalize_name(a_name) and n != user_name
            ]

            if other_speakers_1:
                a_name = other_speakers_1[0]
                print(f"Debug: a_nameを変更: '{a_name}'")
            elif other_speakers_2:
                b_name = other_speakers_2[0]
                print(f"Debug: b_nameを変更: '{b_name}'")
            else:
                print(
                    "Warning: 異なる話者が見つかりませんでした。"
                    "同じ人物のデータが重複保存される可能性があります。"
                )

        print(f"Debug: 最終推定 - a_name: '{a_name}', b_name: '{b_name}'")

        def speaker_msgs(txt, speaker):
            msgs = []
            if not speaker:
                print(f"Debug: speaker_msgs - 話者名が空です: '{speaker}'")
                return msgs

            lines = txt.splitlines()
            total_lines = len(lines)
            processed_lines = 0
            filtered_by_date = 0
            matched_speaker = 0
            no_tab_lines = 0
            skipped_messages = 0

            print(f"Debug: speaker_msgs - 話者: '{speaker}', 総行数: {total_lines}")

            # 1年前の日付を計算
            from datetime import timedelta

            one_year_ago = datetime.now() - timedelta(days=365)

            # 形式を検出
            detected_format, _ = detect_conversation_format(txt)
            print(f"Debug: speaker_msgs - 検出された形式: {detected_format}")

            # 最初の10行を詳細にログ出力
            print("Debug: speaker_msgs - 最初の10行:")
            for i, line in enumerate(lines[:10]):
                print(f"  {i+1}: {repr(line)}")

            i = len(lines) - 1
            while i >= 0 and len(msgs) < 10:
                line = lines[i]
                processed_lines += 1

                if "\t" not in line:
                    no_tab_lines += 1
                    if processed_lines <= 10:
                        print(f"Debug: タブなし行 {processed_lines}: {repr(line)}")
                    i -= 1
                    continue

                # 日付フィルタリング
                line_date = None
                try:
                    date_patterns = [
                        r"(\d{4})[/-](\d{1,2})[/-](\d{1,2})",
                        r"(\d{4})年(\d{1,2})月(\d{1,2})日",
                    ]

                    for pattern in date_patterns:
                        match = re.search(pattern, line)
                        if match:
                            year, month, day = match.groups()
                            line_date = datetime(int(year), int(month), int(day))
                            break

                    if line_date and line_date < one_year_ago:
                        filtered_by_date += 1
                        if processed_lines <= 10:
                            print(
                                f"Debug: 日付フィルタ {processed_lines}: {repr(line)}"
                            )
                        i -= 1
                        continue

                except (ValueError, TypeError):
                    pass

                # 形式に応じて話者名とメッセージを抽出
                name = None
                msg = None

                if detected_format == "line_format":
                    parts = line.split("\t")
                    time_match = re.match(r"^\d{1,2}:\d{2}$", parts[0].strip())
                    if len(parts) >= 3 and time_match:
                        name = parts[1].strip()
                        msg = parts[2].strip()

                        # 複数行メッセージの処理
                        j = i + 1
                        while j < len(lines):
                            next_line = lines[j]
                            # 次の行がメッセージ行でない場合（タブがない、または時間で始まる）
                            if "\t" not in next_line:
                                # 複数行メッセージの続き
                                msg += "\n" + next_line
                                j += 1
                            elif re.match(r"^\d{1,2}:\d{2}\t", next_line):
                                # 次のメッセージ行
                                break
                            else:
                                j += 1
                                break

                        if processed_lines <= 10:
                            msg_preview = msg[:50] if len(msg) > 50 else msg
                            print(
                                f"Debug: LINE形式解析 {processed_lines}: "
                                f"話者='{name}', メッセージ='{msg_preview}'"
                            )
                else:
                    try:
                        name, msg = line.split("\t", 1)
                        name = name.strip()
                        msg = msg.strip()
                        if processed_lines <= 10:
                            msg_preview = msg[:50] if len(msg) > 50 else msg
                            print(
                                f"Debug: 従来形式解析 {processed_lines}: "
                                f"話者='{name}', メッセージ='{msg_preview}'"
                            )
                    except ValueError:
                        if processed_lines <= 10:
                            print(f"Debug: 分割エラー {processed_lines}: {repr(line)}")
                        i -= 1
                        continue

                # スキップすべきメッセージのチェック
                skip_patterns = [
                    "☎",
                    "[スタンプ]",
                    "[写真]",
                    "[ファイル]",
                    "[動画]",
                    "メッセージの送信を取り消しました",
                    "[ノート]",
                    "通話をキャンセルしました",
                    "通話時間",
                ]

                should_skip = any(pattern in line for pattern in skip_patterns)

                # 話者名のマッチング
                if name:
                    if processed_lines <= 10:
                        print(
                            f"Debug: マッチング確認 {processed_lines}: "
                            f"検索話者='{speaker}', 行話者='{name}', "
                            f"一致={name == speaker}, スキップ={should_skip}"
                        )

                    if name == speaker and not should_skip and msg:
                        matched_speaker += 1
                        msgs.append(msg)
                        print(f"Debug: マッチ成功 {matched_speaker}: '{msg[:50]}'")
                    elif should_skip:
                        skipped_messages += 1

                i -= 1

            print(
                f"Debug: {speaker} - 総行数: {total_lines}, "
                f"処理行数: {processed_lines}, タブなし: {no_tab_lines}, "
                f"日付フィルタ: {filtered_by_date}, スキップ: {skipped_messages}, "
                f"マッチ: {matched_speaker}, 最終取得: {len(msgs)}"
            )
            return msgs[::-1]

        latest_msgs_a = speaker_msgs(txt1, a_name)
        latest_msgs_b = speaker_msgs(txt2, b_name)

        # 4) OpenAIで分析（既存関数）
        analyze1 = analyze_with_openai(
            latest_msgs_a, a_name or "一人目", user_name or "ユーザー"
        )
        analyze2 = analyze_with_openai(
            latest_msgs_b, b_name or "二人目", user_name or "ユーザー"
        )

        # 5) 分析結果をデータベースに保存
        print(f"Debug: user_name = {user_name}")
        print(f"Debug: a_name = {a_name}, b_name = {b_name}")

        # セッションからユーザー名を取得（フォールバック）
        session_user = session.get("user_name", "")
        if not user_name and session_user:
            user_name = session_user
            print(f"Debug: セッションからユーザー名を取得: {user_name}")

        # 保存フラグ（再推定時の重複保存を防ぐ）
        saved_to_db = False

        if user_name:
            print("Debug: 分析結果をデータベースに保存中...")
            save_analysis_result(user_name, a_name or "一人目", analyze1)
            save_analysis_result(user_name, b_name or "二人目", analyze2)
            saved_to_db = True
            print("Debug: 分析結果の保存完了")
        else:
            print("Debug: user_nameが空のため保存をスキップ")
    else:
        user_candidates = []
        analyze1 = analyze2 = dict(
            character="", tone="", mannerism="", relation="", summary=""
        )
        saved_to_db = False

    # 1人め発話主の自動再推定（直近10発話が空なら多頻度話者でリトライ）
    from collections import Counter

    if a_name and not latest_msgs_a:
        # 一度も抽出できなかった場合のみ再推定
        print(
            f"Debug: 1人目の発話が0件のため再推定を開始 - " f"現在のa_name: '{a_name}'"
        )

        # 形式に応じて話者名抽出
        if detected_format1 == "line_format":
            # LINE形式: 時時:分分\t話者\t会話本文
            re_name = re.compile(r"^\d{1,2}:\d{2}\t([^\t]+)\t", re.MULTILINE)
            candidates = re_name.findall(txt1)
        else:
            # 従来の形式
            re_name = re.compile(r"\t?([\wぁ-んァ-ヶ一-龠A-Za-z0-9]+)\t")
            candidates = re_name.findall("\n".join(txt1.splitlines()[:150]))

        print(f"Debug: 抽出された候補: {candidates[:20]}")

        # ユーザーネーム（共通名）は除外
        filtered = [
            n
            for n in candidates
            if n != user_name and not n.isdigit() and not (len(n) > 1 and n.isnumeric())
        ]

        print(f"Debug: フィルタ後の候補: {filtered[:20]}")

        # 最頻出話者を取得
        most = Counter(filtered).most_common(2)
        if most:
            new_a_name = most[0][0]
            print(f"Debug: 最頻出話者: '{new_a_name}' " f"(出現回数: {most[0][1]})")

            # normalize関数を定義
            def normalize_name(name):
                if not name:
                    return ""
                return name.replace(" ", "").replace("　", "").strip()

            # b_nameと重複しないかチェック
            if normalize_name(new_a_name) == normalize_name(b_name):
                print(
                    f"Warning: new_a_nameがb_nameと重複: "
                    f"'{new_a_name}' == '{b_name}'"
                )
                # 2番目に多い話者を使用
                if len(most) > 1:
                    new_a_name = most[1][0]
                    print(f"Debug: 2番目の話者を使用: '{new_a_name}'")

            a_name = new_a_name
            latest_msgs_a = speaker_msgs(txt1, a_name)
            print(
                f"Debug: 再推定後のa_name: '{a_name}', " f"発話数: {len(latest_msgs_a)}"
            )

            # 再度分析
            if latest_msgs_a:
                analyze1 = analyze_with_openai(
                    latest_msgs_a, a_name or "一人目", user_name or "ユーザー"
                )
                # 再推定が必要だったということは、最初のa_nameが間違っていた
                # 古いa_nameで保存されたレコードを更新する
                if user_name and saved_to_db:
                    # 直近2件のレコードを取得
                    try:
                        latest_two = (
                            AnalysisResult.select()
                            .where(AnalysisResult.user_id == user_name)
                            .order_by(AnalysisResult.created_at.desc())
                            .limit(2)
                        )

                        # 1件目（index 0）が1人目のレコード
                        if latest_two.count() >= 1:
                            first_record = list(latest_two)[0]
                            # レコードを更新
                            first_record.speaker_name = a_name or "一人目"
                            first_record.character = analyze1.get("character", "")
                            first_record.tone = analyze1.get("tone", "")
                            first_record.mannerism = analyze1.get("mannerism", "")
                            first_record.relation = analyze1.get("relation", "")
                            first_record.summary = analyze1.get("summary", "")
                            first_record.save()
                            print(
                                f"Debug: 1人目のレコード"
                                f"（id={first_record.id}）を更新: "
                                f"{first_record.speaker_name}"
                            )
                    except Exception as e:
                        print(f"Debug: レコード更新エラー: {e}")
                elif user_name and not saved_to_db:
                    # まだ保存していない場合は通常保存
                    save_analysis_result(user_name, a_name or "一人目", analyze1)
        else:
            print("Debug: 再推定でも候補が見つかりませんでした")

    # 2人め発話主の自動再推定（直近10発話が空なら多頻度話者でリトライ）
    if b_name and not latest_msgs_b:
        # 一度も抽出できなかった場合のみ再推定
        print(
            f"Debug: 2人目の発話が0件のため再推定を開始 - " f"現在のb_name: '{b_name}'"
        )

        # 形式に応じて話者名抽出
        if detected_format2 == "line_format":
            # LINE形式: 時時:分分\t話者\t会話本文
            re_name = re.compile(r"^\d{1,2}:\d{2}\t([^\t]+)\t", re.MULTILINE)
            candidates = re_name.findall(txt2)
        else:
            # 従来の形式
            re_name = re.compile(r"\t?([\wぁ-んァ-ヶ一-龠A-Za-z0-9]+)\t")
            candidates = re_name.findall("\n".join(txt2.splitlines()[:150]))

        print(f"Debug: 抽出された候補: {candidates[:20]}")

        # ユーザーネーム（共通名）は除外
        filtered = [
            n
            for n in candidates
            if n != user_name and not n.isdigit() and not (len(n) > 1 and n.isnumeric())
        ]

        print(f"Debug: フィルタ後の候補: {filtered[:20]}")

        # 最頻出話者を取得
        most = Counter(filtered).most_common(2)
        if most:
            new_b_name = most[0][0]
            print(f"Debug: 最頻出話者: '{new_b_name}' " f"(出現回数: {most[0][1]})")

            # normalize関数を定義
            def normalize_name(name):
                if not name:
                    return ""
                return name.replace(" ", "").replace("　", "").strip()

            # a_nameと重複しないかチェック
            if normalize_name(new_b_name) == normalize_name(a_name):
                print(
                    f"Warning: new_b_nameがa_nameと重複: "
                    f"'{new_b_name}' == '{a_name}'"
                )
                # 2番目に多い話者を使用
                if len(most) > 1:
                    new_b_name = most[1][0]
                    print(f"Debug: 2番目の話者を使用: '{new_b_name}'")

            b_name = new_b_name
            latest_msgs_b = speaker_msgs(txt2, b_name)
            print(
                f"Debug: 再推定後のb_name: '{b_name}', " f"発話数: {len(latest_msgs_b)}"
            )

            # 再度分析
            if latest_msgs_b:
                analyze2 = analyze_with_openai(
                    latest_msgs_b, b_name or "二人目", user_name or "ユーザー"
                )
                # 再推定が必要だったということは、最初のb_nameが間違っていた
                # 古いb_nameで保存されたレコードを更新する
                if user_name and saved_to_db:
                    # 直近2件のレコードを取得
                    try:
                        latest_two = (
                            AnalysisResult.select()
                            .where(AnalysisResult.user_id == user_name)
                            .order_by(AnalysisResult.created_at.desc())
                            .limit(2)
                        )

                        # 2件目（index 1）が2人目のレコード
                        if latest_two.count() >= 2:
                            second_record = list(latest_two)[1]
                            # レコードを更新
                            second_record.speaker_name = b_name or "二人目"
                            second_record.character = analyze2.get("character", "")
                            second_record.tone = analyze2.get("tone", "")
                            second_record.mannerism = analyze2.get("mannerism", "")
                            second_record.relation = analyze2.get("relation", "")
                            second_record.summary = analyze2.get("summary", "")
                            second_record.save()
                            print(
                                f"Debug: 2人目のレコード"
                                f"（id={second_record.id}）を更新: "
                                f"{second_record.speaker_name}"
                            )
                    except Exception as e:
                        print(f"Debug: レコード更新エラー: {e}")
                elif user_name and not saved_to_db:
                    # まだ保存していない場合は通常保存
                    save_analysis_result(user_name, b_name or "二人目", analyze2)
        else:
            print("Debug: 再推定でも候補が見つかりませんでした")

    def extract_speaker_candidates(txt):
        import re
        from collections import Counter

        # 形式を検出
        detected_fmt, _ = detect_conversation_format(txt)

        if detected_fmt == "line_format":
            # LINE形式: 時時:分分\t話者\t会話本文
            re_name = re.compile(r"^\d{1,2}:\d{2}\t([^\t]+)\t", re.MULTILINE)
            names = re_name.findall(txt)
        else:
            # 従来の形式
            re_name = re.compile(r"\t?([\wぁ-んァ-ヶ一-龠A-Za-z0-9]{1,20})\t")
            names = re_name.findall(txt)

        # 数字単体・すでにユーザ名として推定されたもの・空を除外
        freq = Counter([n for n in names if n and not n.isdigit()])
        return freq.most_common()

    if txt1 and txt2:
        candidates_a = extract_speaker_candidates(txt1)
        candidates_b = extract_speaker_candidates(txt2)
    else:
        candidates_a = candidates_b = []

    return render_template(
        "dashboard/analyze_result.html",
        user_candidates=user_candidates if txt1 and txt2 else [],
        a_name=a_name,
        b_name=b_name,
        user_name=user_name,
        analyze1=analyze1,
        analyze2=analyze2,
        msgs_a=latest_msgs_a,
        msgs_b=latest_msgs_b,
        candidates_a=candidates_a,
        candidates_b=candidates_b,
        len_msgs_a=len(latest_msgs_a),
        len_msgs_b=len(latest_msgs_b),
    )


@app.route("/clear_chat_data", methods=["POST"])
def clear_chat_data():
    """発話記録を削除してダッシュボードに戻る"""
    # セッションからチャットデータを削除
    session.pop("txt1", None)
    session.pop("txt2", None)
    session.pop("file1_name", None)
    session.pop("file2_name", None)

    flash("発話記録を削除しました", "success")
    return redirect(url_for("dashboard"))


@app.route("/create_befriend", methods=["GET", "POST"])
def create_befriend():
    """分析結果から Beフレキャラクターを作成して保存"""
    # ログインチェック
    if "user_id" not in session:
        flash("ログインが必要です", "error")
        return redirect(url_for("login"))

    user_name = session.get("user_name", "")

    try:
        # 最新の分析結果2件を取得
        latest_analysis1 = (
            AnalysisResult.select()
            .where(AnalysisResult.user_id == session["user_id"])
            .order_by(AnalysisResult.created_at.desc())
            .limit(1)
            .first()
        )

        latest_analysis2 = (
            AnalysisResult.select()
            .where(AnalysisResult.user_id == session["user_id"])
            .order_by(AnalysisResult.created_at.desc())
            .offset(1)
            .limit(1)
            .first()
        )

        if not latest_analysis1 or not latest_analysis2:
            flash(
                "分析結果が見つかりません。まず2つのトークファイルを分析してください。",
                "error",
            )
            return redirect(url_for("dashboard"))

        # 分析結果を辞書形式に変換
        analyze1 = {
            "character": latest_analysis1.character,
            "tone": latest_analysis1.tone,
            "mannerism": latest_analysis1.mannerism,
            "relation": latest_analysis1.relation,
            "summary": latest_analysis1.summary,
            "error": latest_analysis1.error_message,
        }

        analyze2 = {
            "character": latest_analysis2.character,
            "tone": latest_analysis2.tone,
            "mannerism": latest_analysis2.mannerism,
            "relation": latest_analysis2.relation,
            "summary": latest_analysis2.summary,
            "error": latest_analysis2.error_message,
        }

        # Beフレキャラクターを生成
        betheone_data = create_betheone_character(analyze1, analyze2, user_name)

        # Befriend テーブルに保存
        if save_befriend(user_name, betheone_data):
            flash("Beフレキャラクターを作成しました！", "success")
        else:
            flash("Beフレキャラクターの保存に失敗しました。", "error")

        return redirect(url_for("betheone_character"))

    except Exception as e:
        print(f"Beフレ作成エラー: {e}")
        flash("Beフレキャラクターの作成に失敗しました。", "error")
        return redirect(url_for("dashboard"))


@app.route("/betheone_character")
def betheone_character():
    """Beフレキャラクター生成画面"""
    # ログインチェック
    if "user_id" not in session:
        flash("ログインが必要です", "error")
        return redirect(url_for("login"))

    # セッションから分析結果を取得

    user_name = User.select().where(User.id == session.get("user_id", ""))[0].username
    print(f"Debug: user_name = {user_name}")

    try:
        # まず Befriend テーブルから保存されたBeフレデータを取得
        befriend_data = (
            Befriend.select()
            .where(Befriend.user_id == session["user_id"])
            .order_by(Befriend.created_at.desc())
            .first()
        )

        if befriend_data:
            # Befriend テーブルにデータがある場合はそれを使用
            print(
                f"Debug: Befriendテーブルからデータを取得 - user_id: {session["user_id"]}"
            )

            # 元の分析結果も取得（表示用）
            latest_analysis1 = (
                AnalysisResult.select()
                .where(AnalysisResult.user_id == session["user_id"])
                .order_by(AnalysisResult.created_at.desc())
                .limit(1)
                .first()
            )

            latest_analysis2 = (
                AnalysisResult.select()
                .where(AnalysisResult.user_id == session["user_id"])
                .order_by(AnalysisResult.created_at.desc())
                .offset(1)
                .limit(1)
                .first()
            )

            betheone_data = {
                "character": befriend_data.character,
                "tone": befriend_data.tone,
                "mannerism": befriend_data.mannerism,
                "relation": befriend_data.relation,
                "original_analysis1": (
                    {
                        "character": (
                            latest_analysis1.character if latest_analysis1 else ""
                        ),
                        "tone": latest_analysis1.tone if latest_analysis1 else "",
                        "mannerism": (
                            latest_analysis1.mannerism if latest_analysis1 else ""
                        ),
                        "relation": (
                            latest_analysis1.relation if latest_analysis1 else ""
                        ),
                    }
                    if latest_analysis1
                    else {}
                ),
                "original_analysis2": (
                    {
                        "character": (
                            latest_analysis2.character if latest_analysis2 else ""
                        ),
                        "tone": latest_analysis2.tone if latest_analysis2 else "",
                        "mannerism": (
                            latest_analysis2.mannerism if latest_analysis2 else ""
                        ),
                        "relation": (
                            latest_analysis2.relation if latest_analysis2 else ""
                        ),
                    }
                    if latest_analysis2
                    else {}
                ),
            }

            return render_template(
                "dashboard/betheone_character.html",
                betheone_data=betheone_data,
                user_name=user_name,
            )

        # Befriend テーブルにデータがない場合は、AnalysisResult から生成
        print(f"Debug: Befriendテーブルにデータなし、AnalysisResultから取得")

        latest_analysis1 = (
            AnalysisResult.select()
            .where(AnalysisResult.user_id == user_name)
            .order_by(AnalysisResult.created_at.desc())
            .limit(1)
            .first()
        )

        latest_analysis2 = (
            AnalysisResult.select()
            .where(AnalysisResult.user_id == user_name)
            .order_by(AnalysisResult.created_at.desc())
            .offset(1)
            .limit(1)
            .first()
        )

        if latest_analysis1 and latest_analysis2:
            # 分析結果を辞書形式に変換
            analyze1 = {
                "character": latest_analysis1.character,
                "tone": latest_analysis1.tone,
                "mannerism": latest_analysis1.mannerism,
                "relation": latest_analysis1.relation,
                "summary": latest_analysis1.summary,
                "error": latest_analysis1.error_message,
            }

            analyze2 = {
                "character": latest_analysis2.character,
                "tone": latest_analysis2.tone,
                "mannerism": latest_analysis2.mannerism,
                "relation": latest_analysis2.relation,
                "summary": latest_analysis2.summary,
                "error": latest_analysis2.error_message,
            }

            # Beフレキャラクターを生成（保存はしない）
            betheone_data = create_betheone_character(analyze1, analyze2, user_name)

            return render_template(
                "dashboard/betheone_character.html",
                betheone_data=betheone_data,
                user_name=user_name,
            )
        else:
            print("Debug: 分析結果が見つかりません - デフォルトキャラクターを表示")
            # 分析結果がない場合でも、デフォルトのBeフレキャラクターを表示
            default_analyze1 = {
                "character": "明るく親しみやすい性格",
                "tone": "丁寧で温かい口調",
                "mannerism": "「〜ですね」「〜ですよ」をよく使う",
                "relation": "親しみやすい友人関係",
                "summary": "楽しい会話を心がけています",
                "error": "",
            }

            default_analyze2 = {
                "character": "優しく思いやりのある性格",
                "tone": "穏やかで落ち着いた口調",
                "mannerism": "「〜だと思います」「〜かもしれません」をよく使う",
                "relation": "信頼できる友人関係",
                "summary": "相手の気持ちを大切にした会話をします",
                "error": "",
            }

            # デフォルトのBeフレキャラクターを生成
            betheone_data = create_betheone_character(
                default_analyze1, default_analyze2, user_name
            )

            return render_template(
                "dashboard/betheone_character.html",
                betheone_data=betheone_data,
                user_name=user_name,
            )

    except Exception as e:
        print(f"Beフレキャラクター取得エラー: {e}")
        flash("Beフレキャラクターの生成に失敗しました。", "error")
        return redirect(url_for("dashboard"))


@app.route("/betheone_talk")
def betheone_talk():
    """Beフレとのチャット画面"""
    # ログインチェック
    if "user_id" not in session:
        flash("ログインが必要です", "error")
        return redirect(url_for("login"))

    user_name = session.get("user_name", "ユーザー")

    # 最新のBeフレキャラクター情報を取得
    try:
        # まず Befriend テーブルから保存されたBeフレデータを取得
        befriend_data = (
            Befriend.select()
            .where(Befriend.user_id == session["user_id"])
            .order_by(Befriend.created_at.desc())
            .first()
        )

        if befriend_data:
            # Befriend テーブルにデータがある場合はそれを使用
            betheone_data = {
                "character": befriend_data.character,
                "tone": befriend_data.tone,
                "mannerism": befriend_data.mannerism,
                "relation": befriend_data.relation,
            }
        else:
            # Befriend テーブルにデータがない場合は、AnalysisResult から生成
            latest_analysis1 = (
                AnalysisResult.select()
                .where(AnalysisResult.user_id == user_name)
                .order_by(AnalysisResult.created_at.desc())
                .limit(1)
                .first()
            )

            latest_analysis2 = (
                AnalysisResult.select()
                .where(AnalysisResult.user_id == user_name)
                .order_by(AnalysisResult.created_at.desc())
                .offset(1)
                .limit(1)
                .first()
            )

            if latest_analysis1 and latest_analysis2:
                # 分析結果を辞書形式に変換
                analyze1 = {
                    "character": latest_analysis1.character,
                    "tone": latest_analysis1.tone,
                    "mannerism": latest_analysis1.mannerism,
                    "relation": latest_analysis1.relation,
                    "summary": latest_analysis1.summary,
                    "error": latest_analysis1.error_message,
                }

                analyze2 = {
                    "character": latest_analysis2.character,
                    "tone": latest_analysis2.tone,
                    "mannerism": latest_analysis2.mannerism,
                    "relation": latest_analysis2.relation,
                    "summary": latest_analysis2.summary,
                    "error": latest_analysis2.error_message,
                }

                # Beフレキャラクターを生成
                betheone_data = create_betheone_character(analyze1, analyze2, user_name)
            else:
                # デフォルトキャラクター
                default_analyze1 = {
                    "character": "明るく親しみやすい性格",
                    "tone": "丁寧で温かい口調",
                    "mannerism": "「〜ですね」「〜ですよ」をよく使う",
                    "relation": "親しみやすい友人関係",
                    "summary": "楽しい会話を心がけています",
                    "error": "",
                }

                default_analyze2 = {
                    "character": "優しく思いやりのある性格",
                    "tone": "穏やかで落ち着いた口調",
                    "mannerism": "「〜だと思います」「〜かもしれません」をよく使う",
                    "relation": "信頼できる友人関係",
                    "summary": "相手の気持ちを大切にした会話をします",
                    "error": "",
                }

                betheone_data = create_betheone_character(
                    default_analyze1, default_analyze2, user_name
                )

        return render_template(
            "dashboard/betheone_talk.html",
            betheone_data=betheone_data,
            user_name=user_name,
        )

    except Exception as e:
        print(f"Beフレトーク取得エラー: {e}")
        flash("Beフレトークの生成に失敗しました。", "error")
        return redirect(url_for("dashboard"))


@app.route("/chat_with_betheone", methods=["POST"])
def chat_with_betheone():
    """BeフレとのチャットAPIエンドポイント"""
    try:
        # ログインチェック
        if "user_id" not in session:
            return jsonify({"success": False, "error": "ログインが必要です"})

        # リクエストデータを取得
        data = request.get_json()
        user_message = data.get("message", "").strip()
        chat_history = data.get("history", [])

        if not user_message:
            return jsonify({"success": False, "error": "メッセージが空です"})

        user_name = session.get("user_name", "ユーザー")

        # Beフレキャラクター情報を取得
        befriend_data = (
            Befriend.select()
            .where(Befriend.user_id == session["user_id"])
            .order_by(Befriend.created_at.desc())
            .first()
        )

        if befriend_data:
            character = befriend_data.character
            tone = befriend_data.tone
            mannerism = befriend_data.mannerism
            relation = befriend_data.relation
        else:
            # Befriend テーブルにデータがない場合は、AnalysisResult から生成
            latest_analysis1 = (
                AnalysisResult.select()
                .where(AnalysisResult.user_id == user_name)
                .order_by(AnalysisResult.created_at.desc())
                .limit(1)
                .first()
            )

            latest_analysis2 = (
                AnalysisResult.select()
                .where(AnalysisResult.user_id == user_name)
                .order_by(AnalysisResult.created_at.desc())
                .offset(1)
                .limit(1)
                .first()
            )

            if latest_analysis1 and latest_analysis2:
                analyze1 = {
                    "character": latest_analysis1.character,
                    "tone": latest_analysis1.tone,
                    "mannerism": latest_analysis1.mannerism,
                    "relation": latest_analysis1.relation,
                }

                analyze2 = {
                    "character": latest_analysis2.character,
                    "tone": latest_analysis2.tone,
                    "mannerism": latest_analysis2.mannerism,
                    "relation": latest_analysis2.relation,
                }

                betheone_data = create_betheone_character(analyze1, analyze2, user_name)
                character = betheone_data.get("character", "")
                tone = betheone_data.get("tone", "")
                mannerism = betheone_data.get("mannerism", "")
                relation = betheone_data.get("relation", "")
            else:
                # デフォルトキャラクター
                character = "明るく親しみやすい性格と優しく思いやりのある性格を併せ持つ"
                tone = "丁寧で温かい口調と穏やかで落ち着いた口調"
                mannerism = "「〜ですね」「〜ですよ」「〜だと思います」をよく使う"
                relation = f"{user_name}さんとは親しみやすく信頼できる友人関係"

        # OpenAI APIを使用してBeフレの応答を生成
        api_key = os.getenv("OPENAI_API_KEY")
        if not api_key:
            return jsonify(
                {"success": False, "error": "APIキーが未設定です (OPENAI_API_KEY)"}
            )

        base_url = os.getenv("OPENAI_BASE_URL")
        local_client = (
            OpenAI(api_key=api_key, base_url=base_url)
            if base_url
            else OpenAI(api_key=api_key)
        )

        # システムプロンプトを構築
        system_prompt = f"""あなたは「Beフレ」という名前のAIキャラクターです。
以下の特徴を持っています：

【性格】
{character}

【口調】
{tone}

【口癖】
{mannerism}

【{user_name}さんとの関係性】
{relation}

【重要な指示】
- 必ずこれらの特徴を守って会話してください
- {user_name}さんの友人として、親しみやすく自然な会話を心がけてください
- 口調と口癖を適切に使い分けて、キャラクターの個性を表現してください
- 長すぎず、適度な長さで返答してください（2-4文程度）
- 絵文字を適度に使って、親しみやすい雰囲気を作ってください
"""

        # 会話履歴を構築（最新10件まで）
        messages = [{"role": "system", "content": system_prompt}]

        # 過去の会話履歴を追加（最新10件まで）
        for msg in chat_history[-10:]:
            if msg.get("sender") == "user":
                messages.append({"role": "user", "content": msg.get("text", "")})
            elif msg.get("sender") == "betheone":
                messages.append({"role": "assistant", "content": msg.get("text", "")})

        # 現在のユーザーメッセージを追加
        messages.append({"role": "user", "content": user_message})

        # モデルの選択
        model = os.getenv("OPENAI_MODEL", "gpt-4o-mini")

        # モデルに応じてパラメータを設定
        api_params = {
            "model": model,
            "messages": messages,
            "max_tokens": 300,  # 応答の長さを制限
        }

        # o3以外のモデルの場合はtemperatureを設定
        if not model.startswith("o"):
            api_params["temperature"] = 0.8  # やや高めの温度で個性を出す

        print(f"Debug: チャットAPI呼び出し - モデル: {model}")
        print(f"Debug: システムプロンプト: {system_prompt[:100]}...")

        # OpenAI APIを呼び出し
        response = local_client.chat.completions.create(**api_params)
        betheone_reply = response.choices[0].message.content

        print(f"Debug: Beフレの応答: {betheone_reply}")

        return jsonify({"success": True, "reply": betheone_reply})

    except Exception as e:
        print(f"チャットエラー: {e}")
        import traceback

        traceback.print_exc()
        return jsonify({"success": False, "error": f"エラーが発生しました: {str(e)}"})


@app.route("/delete_all_data", methods=["POST"])
def delete_all_data():
    """すべてのデータを削除してダッシュボードに戻る"""
    try:
        user_name = session.get("user_name", "")

        if not user_name:
            return jsonify({"success": False, "error": "ユーザー情報が見つかりません"})

        # データベース接続
        db.connect(reuse_if_open=True)

        # 1. analysis_resultsテーブルから該当ユーザーのデータを削除
        deleted_analysis_count = (
            AnalysisResult.delete().where(AnalysisResult.user_id == user_name).execute()
        )

        print(f"Debug: 削除された分析結果レコード数 = {deleted_analysis_count}")

        # 2. befriendテーブルから該当ユーザーのデータを削除
        deleted_befriend_count = (
            Befriend.delete().where(Befriend.user_id == session["user_id"]).execute()
        )

        print(f"Debug: 削除されたBeフレレコード数 = {deleted_befriend_count}")

        # 3. セッションからチャット関連データを削除（user_nameは保持）
        session.pop("txt1", None)
        session.pop("txt2", None)
        session.pop("file1_name", None)
        session.pop("file2_name", None)
        # user_nameは削除しない（ダッシュボードで必要）

        # データベース接続を閉じる
        db.close()

        return jsonify(
            {
                "success": True,
                "message": f"データを削除しました（分析結果: {deleted_analysis_count}件、Beフレ: {deleted_befriend_count}件）",
            }
        )

    except Exception as e:
        print(f"データ削除エラー: {e}")
        db.close()
        return jsonify(
            {"success": False, "error": f"データ削除に失敗しました: {str(e)}"}
        )


if __name__ == "__main__":
    app.run(debug=True, port=8080)
