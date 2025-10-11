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


def create_betheone_character(analyze1, analyze2, user_name):
    """2人の分析結果からBeフレキャラクターを生成"""
    try:
        # 性格の組み合わせ（中間を取る）
        char1 = analyze1.get("character", "")
        char2 = analyze2.get("character", "")
        combined_character = f"{char1}と{char2}の性格を組み合わせた、バランスの取れた個性豊かなキャラクター"

        # 口調は両方を保持
        tone1 = analyze1.get("tone", "")
        tone2 = analyze2.get("tone", "")
        combined_tone = f"{tone1}と{tone2}の口調を併せ持つ、多様な表現力のある話し方"

        # 口癖も両方を保持
        mannerism1 = analyze1.get("mannerism", "")
        mannerism2 = analyze2.get("mannerism", "")
        combined_mannerism = (
            f"{mannerism1}と{mannerism2}の口癖を織り交ぜた、個性的な話し方"
        )

        # 関係性の間を取る
        relation1 = analyze1.get("relation", "")
        relation2 = analyze2.get("relation", "")
        combined_relation = f"{relation1}と{relation2}の関係性を理解し、{user_name}さんとの適切な距離感を保てる存在"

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
            txt1 = file1.read().decode(errors="ignore")
            txt2 = file2.read().decode(errors="ignore")
            session["txt1"] = txt1
            session["txt2"] = txt2
            session["file1_name"] = file1.filename
            session["file2_name"] = file2.filename
            return redirect(url_for("analyze"))
        else:
            flash("両方のファイルを.txtで指定してください")
    return render_template("dashboard/chat_upload.html")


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

【出力形式】
以下のJSON形式で出力してください：
{{"character": "性格の分析結果", "tone": "口調の特徴", "mannerism": "口癖やよく使う表現", "relation": "関係性の分析", "summary": "会話内容の要約"}}

【注意】
- 分析は会話データに基づいて客観的に行ってください
- 推測ではなく、実際の発言内容から読み取れる情報のみを記載してください
- 日本語で自然な文章で表現してください
"""
        res = local_client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[{"role": "user", "content": prompt}],
            temperature=0.6,
        )
        import json

        fin = res.choices[0].message.content
        out = None
        try:
            if "{" in fin and "}" in fin:
                fin = fin[fin.find("{") : fin.rfind("}") + 1]
                out = json.loads(fin)
        except Exception as je:
            out = None
        if not out:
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
            base = base.replace(" ", "").replace("　", "")
            return base.strip()

        a_name = guess_name_from_filename(file1_filename)
        b_name = guess_name_from_filename(file2_filename)

        re_name = re.compile(r"\t?([\wぁ-んァ-ヶ一-龠A-Za-z0-9]+)\t")
        names1 = re_name.findall("\n".join(txt1.splitlines()[:50]))
        names2 = re_name.findall("\n".join(txt2.splitlines()[:50]))

        set1 = set(names1)
        set2 = set(names2)
        user_candidates = [
            u
            for u in list(set1 & set2)
            if not u.isdigit() and not (len(u) > 1 and u.isnumeric())
        ]
        user_name = user_candidates[0] if user_candidates else ""
        if a_name == user_name:
            a_name = (
                (set(names1) - set([user_name])).pop()
                if (set(names1) - set([user_name]))
                else a_name
            )
        if b_name == user_name:
            b_name = (
                (set(names2) - set([user_name])).pop()
                if (set(names2) - set([user_name]))
                else b_name
            )

        def speaker_msgs(txt, speaker):
            msgs = []
            if not speaker:
                return msgs
            lines = txt.splitlines()
            for line in lines[::-1]:
                if "\t" not in line:
                    continue
                name, msg = line.split("\t", 1)
                # ここをトリム後の一致に変更
                if name.strip() == speaker.strip() and not any(
                    x in line
                    for x in ["☎", "[スタンプ]", "[写真]", "[ファイル]", "[動画]"]
                ):
                    msgs.append(msg)
                if len(msgs) >= 10:
                    break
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

        if user_name:
            print("Debug: 分析結果をデータベースに保存中...")
            save_analysis_result(user_name, a_name or "一人目", analyze1)
            save_analysis_result(user_name, b_name or "二人目", analyze2)
            print("Debug: 分析結果の保存完了")
        else:
            print("Debug: user_nameが空のため保存をスキップ")
    else:
        user_candidates = []
        analyze1 = analyze2 = dict(
            character="", tone="", mannerism="", relation="", summary=""
        )

    # 2人め発話主の自動再推定（直近10発話が空なら多頻度話者でリトライ）
    from collections import Counter

    if b_name and not latest_msgs_b:
        # 一度も抽出できなかった場合のみ再推定
        re_name = re.compile(r"\t?([\wぁ-んァ-ヶ一-龠A-Za-z0-9]+)\t")
        candidates = re_name.findall("\n".join(txt2.splitlines()[:150]))
        # ユーザーネーム（共通名）は除外
        filtered = [
            n
            for n in candidates
            if n != user_name and not n.isdigit() and not (len(n) > 1 and n.isnumeric())
        ]
        most = Counter(filtered).most_common(1)
        if most:
            b_name = most[0][0]
            latest_msgs_b = speaker_msgs(txt2, b_name)

    def extract_speaker_candidates(txt):
        import re
        from collections import Counter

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


@app.route("/betheone_character")
def betheone_character():
    """Beフレキャラクター生成画面"""
    # セッションから分析結果を取得
    user_name = session.get("user_name", "ユーザー")
    print(f"Debug: user_name = {user_name}")

    # 最新の分析結果をデータベースから取得
    try:
        # デバッグ: データベース内の全レコードを確認
        all_records = AnalysisResult.select().where(AnalysisResult.user_id == user_name)
        print(f"Debug: データベース内のレコード数 = {all_records.count()}")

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

        print(f"Debug: latest_analysis1 = {latest_analysis1}")
        print(f"Debug: latest_analysis2 = {latest_analysis2}")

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
    user_name = session.get("user_name", "ユーザー")

    # 最新のBeフレキャラクター情報を取得
    try:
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

        # 2. セッションからチャット関連データを削除（user_nameは保持）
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
                "message": f"データを削除しました（分析結果: {deleted_analysis_count}件）",
            }
        )

    except Exception as e:
        print(f"データ削除エラー: {e}")
        db.close()
        return jsonify(
            {"success": False, "error": f"データ削除に失敗しました: {str(e)}"}
        )


if __name__ == "__main__":
    app.run(debug=True)
