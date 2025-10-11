#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
ユーザーテーブル作成とサンプルデータ挿入スクリプト
"""

import os
from peewee import *

# データベースファイルのパス
db_path = os.path.join(os.path.dirname(__file__), "peewee_db.sqlite")
db = SqliteDatabase(db_path)


class User(Model):
    """ユーザーテーブルのモデル"""

    id = AutoField(primary_key=True)
    username = CharField(max_length=50, unique=True, verbose_name="ユーザーネーム")
    password = CharField(max_length=100, verbose_name="パスワード")
    created_at = DateTimeField(verbose_name="作成日時")

    class Meta:
        database = db
        table_name = "users"


class AnalysisResult(Model):
    """分析結果テーブルのモデル"""

    id = AutoField(primary_key=True)
    user_id = CharField(max_length=50, verbose_name="ユーザーネーム")
    speaker_name = CharField(max_length=100, verbose_name="話者名")
    character = CharField(max_length=1000, verbose_name="性格分析")
    tone = CharField(max_length=1000, verbose_name="口調分析")
    mannerism = CharField(max_length=1000, verbose_name="口癖分析")
    relation = CharField(max_length=1000, verbose_name="関係性分析")
    summary = CharField(max_length=1000, verbose_name="会話要約")
    error_message = CharField(
        max_length=500, null=True, verbose_name="エラーメッセージ"
    )
    created_at = DateTimeField(verbose_name="作成日時")

    class Meta:
        database = db
        table_name = "analysis_results"


def create_tables():
    """テーブルを作成"""
    try:
        db.connect()
        db.create_tables([User, AnalysisResult], safe=True)
        print("✅ ユーザーテーブルと分析結果テーブルが正常に作成されました")
    except Exception as e:
        print(f"❌ テーブル作成エラー: {e}")
    finally:
        db.close()


def insert_sample_data():
    """サンプルデータを挿入"""
    from datetime import datetime

    sample_users = [
        {"username": "admin", "password": "admin123", "created_at": datetime.now()},
        {"username": "user1", "password": "password1", "created_at": datetime.now()},
        {"username": "user2", "password": "password2", "created_at": datetime.now()},
        {"username": "test_user", "password": "test123", "created_at": datetime.now()},
        {"username": "demo", "password": "demo456", "created_at": datetime.now()},
        {"username": "guest", "password": "guest789", "created_at": datetime.now()},
        {"username": "sample1", "password": "sample123", "created_at": datetime.now()},
        {"username": "sample2", "password": "sample456", "created_at": datetime.now()},
        {"username": "sample3", "password": "sample789", "created_at": datetime.now()},
        {"username": "sample4", "password": "sample000", "created_at": datetime.now()},
    ]

    try:
        db.connect()

        # 既存のデータをクリア
        User.delete().execute()
        print("🗑️  既存のデータをクリアしました")

        # サンプルデータを挿入
        for user_data in sample_users:
            User.create(**user_data)

        print(f"✅ {len(sample_users)}件のサンプルデータを挿入しました")

        # 挿入されたデータを確認
        count = User.select().count()
        print(f"📊 現在のテーブル内のレコード数: {count}件")

    except Exception as e:
        print(f"❌ データ挿入エラー: {e}")
    finally:
        db.close()


def show_users():
    """ユーザーデータを表示"""
    try:
        db.connect()
        users = User.select()

        print("\n📋 ユーザーデータ一覧:")
        print("-" * 60)
        print(f"{'ID':<3} | {'ユーザーネーム':<12} | {'パスワード':<12} | {'作成日時'}")
        print("-" * 60)

        for user in users:
            print(
                f"{user.id:<3} | {user.username:<12} | {user.password:<12} | {user.created_at}"
            )

        print("-" * 60)

    except Exception as e:
        print(f"❌ データ表示エラー: {e}")
    finally:
        db.close()


if __name__ == "__main__":
    print("🚀 ユーザーテーブル作成とサンプルデータ挿入を開始します...")

    # テーブル作成
    create_tables()

    # サンプルデータ挿入
    insert_sample_data()

    # データ表示
    show_users()

    print("\n✨ 処理が完了しました！")
