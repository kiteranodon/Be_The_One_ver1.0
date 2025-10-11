from flask import Flask, redirect, url_for, render_template, request, flash, session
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
次の会話主「{speaker}」の直近10発言です。
---
{chr(10).join(msglist)}
---
この「{speaker}」の
1. 性格
2. 口調
3. よく使う口癖（あれば）
4. 相手「{other}」との関係性
5. 最近の会話内容の要約（2〜3文）
を日本語でわかりやすくまとめて。JSON形式で：
{{"character": ..., "tone":..., "mannerism":..., "relation":..., "summary":...}}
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
                "character": "AI応答失敗",
                "tone": "",
                "mannerism": "",
                "relation": "",
                "summary": fin,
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
        user_candidates = list(set1 & set2)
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
                if speaker in line and not any(
                    x in line
                    for x in ["☎", "[スタンプ]", "[写真]", "[ファイル]", "[動画]"]
                ):
                    m = re.search(r"\t" + re.escape(speaker) + r"\t(.+)", line)
                    if m:
                        msgs.append(m.group(1))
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
    else:
        user_candidates = []
        analyze1 = analyze2 = dict(
            character="", tone="", mannerism="", relation="", summary=""
        )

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
    )


if __name__ == "__main__":
    app.run(debug=True)
