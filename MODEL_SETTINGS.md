# OpenAI モデル設定ガイド

## モデルの選択

このアプリケーションは、環境変数 `OPENAI_MODEL` でOpenAIのモデルを指定できます。

### デフォルトモデル
- **gpt-4o-mini** (デフォルト)

### 利用可能なモデル

#### 推奨モデル（temperatureサポート）
- `gpt-4o` - 最新のGPT-4 Optimizedモデル
- `gpt-4o-mini` - コスト効率の良いGPT-4 Optimizedモデル（推奨）
- `gpt-4-turbo` - GPT-4 Turboモデル
- `gpt-3.5-turbo` - 高速で低コストなモデル

#### oシリーズモデル（temperatureサポートなし）
- `o1` - 推論特化モデル
- `o1-mini` - 推論特化の軽量モデル
- `o3-mini` - 最新の推論特化モデル

**注意**: oシリーズモデル（o1, o1-mini, o3-miniなど）は`temperature`パラメータをサポートしていません。これらのモデルを使用する場合、temperatureは自動的に除外されます。

## 環境変数の設定

### .envファイルの作成

プロジェクトルートに`.env`ファイルを作成し、以下の内容を記述してください：

```env
# 必須: OpenAI APIキー
OPENAI_API_KEY=your_api_key_here

# オプション: 使用するモデル（デフォルト: gpt-4o-mini）
OPENAI_MODEL=gpt-4o-mini

# オプション: カスタムベースURL
# OPENAI_BASE_URL=https://your-custom-endpoint.com/v1
```

### モデルの変更方法

1. `.env`ファイルを編集
2. `OPENAI_MODEL`の値を変更
3. アプリケーションを再起動

例：
```env
# GPT-4 Optimizedを使用する場合
OPENAI_MODEL=gpt-4o

# o3-miniを使用する場合（temperatureなし）
OPENAI_MODEL=o3-mini
```

## トラブルシューティング

### エラー: "Unsupported value: 'temperature' does not support..."

このエラーは、oシリーズモデル（o1, o1-mini, o3-miniなど）を使用している場合に発生します。

**解決方法**:
1. 最新のコードを使用していることを確認（自動的にtemperatureを除外します）
2. または、temperatureをサポートするモデル（gpt-4o-mini, gpt-4o等）に変更

### エラー: "APIキーが未設定です"

`.env`ファイルに`OPENAI_API_KEY`が設定されていることを確認してください。

## コスト最適化

### 推奨設定
- **開発・テスト**: `gpt-4o-mini` または `gpt-3.5-turbo`
- **本番環境**: `gpt-4o-mini`（品質とコストのバランスが良い）
- **高品質が必要**: `gpt-4o`

### 料金の目安（2024年時点）
- gpt-4o-mini: 最もコスト効率が良い
- gpt-4o: 高品質だがコストは高め
- o3-mini: 推論タスクに特化、コスト効率が良い

詳細な料金は[OpenAI Pricing](https://openai.com/pricing)を参照してください。

