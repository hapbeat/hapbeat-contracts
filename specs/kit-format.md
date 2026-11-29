# Kit フォーマット仕様

## 用語注記

- 本文書で定義する触覚コンテンツの配布単位を **Kit** と呼称する
- 旧称 "Pack" は 2026-04-25 に **Kit** へ統一された。新規ドキュメント・実装は Kit のみ使用する（履歴は git log を参照）

## 1. 概要

Kit は Hapbeat デバイス向け触覚コンテンツの配布単位である。wav クリップファイル、manifest（メタデータおよび Event ID とクリップの対応表）、UI アセット等をひとつのディレクトリにまとめたローカル資産パッケージとして構成される。

Kit を差し替えるだけでデバイスの触覚体験を変更でき、ファームウェアの更新は不要である。

## 2. 設計原則

| 原則 | 説明 |
|------|------|
| ファームウェア更新不要 | コンテンツ変更は Kit の差し替えのみで完結する。ファームウェアの再ビルド・再書き込みは必要ない。 |
| オフライン動作 | Kit はすべてローカルに保持される。ネットワーク接続なしで動作する。 |
| プラットフォーム中立 | Kit のディレクトリ構造・manifest 形式は OS やツールチェーンに依存しない。 |
| バージョン管理可能 | Kit には semver バージョンが付与され、変更履歴を追跡できる。 |
| 顧客に開発環境を要求しない | VSCode や PlatformIO 等の開発環境を顧客がインストールする必要はない。 |

## 3. Kit ディレクトリ構造

```
<kit-id>/
  manifest.json       — Kit のメタデータと Event ID → clip 対応表
  install-clips/      — デバイスに焼き込む command-mode wav (必須)
    *.wav
  stream-clips/       — SDK がホストから UDP ストリーミングする wav (任意)
    *.wav
  assets/             — UI アセット等（オプション）
  README.md           — Kit の説明（オプション）
  CREDITS.md          — 音源の出典・ライセンス（オプション、ツールが生成）
```

### 各要素の説明

- **manifest.json**（必須）: Kit の識別情報、バージョン、Event ID からクリップファイルへのマッピング等を記述する JSON ファイル。
- **install-clips/**（`events` (command) がある場合は必須）: デバイスに **焼き込む** wav の格納先。Kit インストール時にデバイス側ストレージに転送され、command 再生時にデバイスがオンボードでデコード・再生する。サブディレクトリ配下に置くことも許容する。
- **stream-clips/**（`stream_events` がある場合は必須）: SDK 側 (Unity 等) が **ホストから UDP でストリーム送信** する wav の格納先。デバイス側には焼き込まれない。
- **assets/**（オプション）: アイコン画像やプレビュー用サムネイル等の UI アセットを格納するディレクトリ。
- **README.md**（オプション）: Kit の概要・使用方法・ライセンス情報等を記述するドキュメント。
- **CREDITS.md**（オプション）: Kit に含まれる音源の出典（配布サイト・元素材 URL）・ライセンス・クレジット表記を列挙する。Studio 等のツールが素材台帳から生成し、Kit 保存のたびに上書きする（手書きの説明は README.md に書く）。デバイスには転送しない。manifest からは参照しない。

> **過去の名称**: `install-clips/` は `clips/` という名前だった。「デバイスに保存する」という意図が伝わりにくかったため 2026-04-26 に rename した（DEC-027）。`stream-clips/` と動詞対比 (install / stream) で揃えている。

### 3.1 運用上の推奨

各 SDK は Kit を ホストプロジェクトの asset 配下 に配置することを推奨する。例:

- Unity: `Assets/HapbeatKits/<kit-id>/`
- Unreal: `Content/HapbeatKits/<kit-id>/`

これにより Studio の working directory と SDK の asset 読み込みパスが一致し、二重管理が発生しない。詳細は decision-log DEC-024 参照。

## 4. Kit name (= Kit ID)

Kit の `name` は Kit を一意に識別する文字列であり、以下すべてに **同じ値** が用いられる:

- on-disk のディレクトリ名（OS Explorer で見える）
- `manifest.json` の `name` フィールド
- wire-protocol（kit-install-protocol 等）の `kit_id` payload field

旧仕様では `manifest.kit_id` と `manifest.name` の 2 フィールドに分かれていたが、両者が常に同じ値を持っており冗長だったため `name` 1 つに統合した（2026-04-28）。kit_id は wire-protocol の field 名としては引き続き使用される — manifest 内に重複して書かないだけ。

### 命名規則

- 使用可能文字: 英小文字（a-z）、数字（0-9）、ハイフン（-）
- 先頭文字: 英小文字のみ
- 正規表現: `^[a-z][a-z0-9-]*$`

### 例

- `basic-impacts`
- `vr-environment-v2`
- `sports-feedback`
- `music-haptics`

## 5. manifest.json の構造

manifest.json は Kit のメタデータと Event ID からクリップファイルへの対応表を定義する JSON ファイルである。

### フィールド定義

| フィールド | 型 | 必須 | 説明 |
|-----------|-----|------|------|
| `schema_version` | string | はい | manifest スキーマのバージョン（例: `"2.0.0"`） |
| `version` | string | はい | Kit 自体のバージョン（semver 形式、例: `"1.2.0"`） |
| `name` | string | はい | Kit name (= ID = ディレクトリ名)。`^[a-z][a-z0-9-]*$` |
| `description` | string | いいえ | Kit の説明文 |
| `author` | string | いいえ | Kit の作者名 |
| `created_at` | string | いいえ | Kit の作成日時（ISO 8601 形式、例: `"2025-01-15T10:30:00Z"`） |
| `target_device` | object | いいえ | 対象デバイス情報 |
| `events` | object | はい | デバイスが flash 焼き込み clip を再生する event の辞書 (= 旧 schema 1.x の `events` を command-mode 専用に narrow 化したもの)。device kit_loader はこれを読み取る |
| `stream_events` | object | いいえ | SDK が UDP audio stream で送信する event の辞書（device は eventId を認識しない） |
| `install_clips` | object | いいえ | `install-clips/` 配下の WAV メタデータ辞書（`events` の参照ファイル） |

### target_device オブジェクト

| フィールド | 型 | 必須 | 説明 |
|-----------|-----|------|------|
| `firmware_version_min` | string | はい | 対応するファームの major の下限。書き手はその Kit が必要とする最も低い major を書き（現行の形式だけの Kit は `0.1.0`、1.x の機能を使う Kit は `1.0.0`）、1.x の読み手は major だけを比べる（`versioning.md` §11） |
| `firmware_version_max` | string | いいえ | 照合しない（読み手は無視し、1.x の書き手は書かない。`versioning.md` §11） |
| `board` | string | いいえ | 想定基板識別子（例: `duo_wl_v3`、`neck_wl_v2`）。Kit 作者が「この基板で調整した」というコンテキストを保存するためのもの。ファームウェア側のメタ情報と一致しない場合の警告判定に利用してよい |
| `volume_level` | integer | いいえ | Kit 作者がチューニング時に使ったデバイス音量レベル（例: 0–N）。再現性のためのコンテキスト情報 |
| `volume_wiper` | integer | いいえ | デバイスの MCP4018 wiper 値（0–127）。`volume_level` より低レベルの値で、wiper 直接指定が必要な再現に使う |
| `volume_steps` | integer | いいえ | デバイスがレポートする音量ステップ数。Kit 作者環境を記録するためのコンテキスト |

### events オブジェクト (command mode)

`events` は Event ID 文字列をキー、clip 定義オブジェクトを値とする辞書である。
**device は manifest 読み込み時にこのキー (eventId) をハッシュ化して event table を構築し、
SDK が送信する PLAY/STOP packet の `event_id` フィールドにこれらのキーが乗ってくる。**
すなわち `events` のキーは wire 上の eventId と一致する。

> **命名注**: schema 1.x まで `events` は command / stream_clip 等を混在させた単一辞書だったが、
> schema 2.0.0 (DEC-031) で `stream_events` を別 bucket に分離したため、`events` は実質
> command-mode 専用となった。`command_events` という symmetric な名前ではなく従来の `events`
> を維持しているのは、device firmware の kit_loader が既に `doc["events"]` を参照しており、
> 名前を保つことで firmware に変更を要しないため (将来別件で firmware を更新する機会に
> rename を検討)。

**キー**: Event ID 文字列（Event ID 仕様に準拠）

Event ID の形式（正準仕様は `specs/event-id.md`。以下は要約）:
- 正準形式: `<kit-name>.<file-name>`（例: `sample-kit.sine_100hz`）
- `<kit-name>` = この Kit の `name`（§4。`^[a-z][a-z0-9-]*$`）、`<file-name>` = clip ファイル名から `.wav` を除いた basename（`^[a-z][a-z0-9_-]*$`、英字始まり）
- 区切りは `.`（ドット）1 個。正規表現: `^[a-z][a-z0-9-]*\.[a-z][a-z0-9_-]*$`
- Studio が clip から自動合成する（`<kit-name>` が名前空間を兼ねるため Kit 間で ID が衝突しない）

**値（clip 定義オブジェクト）**:

| フィールド | 型 | 必須 | 説明 |
|-----------|-----|------|------|
| `clip` | string | はい | `install-clips/` 配下の相対ファイル名（例: `"hit_medium.wav"`、サブディレクトリ可）。bare filename は `install-clips/<clip>` として解決される |
| `description` | string | いいえ | このイベントの説明 |
| `tags` | string[] | いいえ | 分類用タグの配列 |
| `parameters` | object | いいえ | 再生パラメータ |

**parameters オブジェクト**:

| フィールド | 型 | 必須 | 説明 |
|-----------|-----|------|------|
| `clip_gain` | number | いいえ | 素材の強さの補正（クリップゲイン）。0.0〜1.0（デフォルト: 1.0）。下の「clip_gain」と「強さの式」 |
| `device_wiper` | integer | いいえ | イベント調整時の MCP4018 ワイパー値（0–127）。再現性のための参照情報 |
| `loop` | boolean | いいえ | ループ再生の有無。デフォルトは `false` |

### stream_events オブジェクト

`stream_events` は SDK がホストから UDP audio stream で送信する event の辞書である。
**device はこのキーを認識しない。** STREAM_BEGIN/DATA/END packet には eventId フィールドが
含まれず、これらのキーは SDK 内部で AudioClip / binding と紐付けるラベルとして使われる。

**キー**: Event ID 文字列（`events` と同じ形式）。同一の Event ID が `events`
と `stream_events` 双方に存在することは **valid** であり、authored event を「FIRE と CLIP の両方で再生可能」
として表現する用途で使われる。

**値**:

| フィールド | 型 | 必須 | 説明 |
|-----------|-----|------|------|
| `clip` | string | はい | `stream-clips/` 配下の相対ファイル名（例: `"rain_loop.wav"`、サブディレクトリ可）。bare filename は `stream-clips/<clip>` として解決される |
| `description` | string | いいえ | このイベントの説明 |
| `tags` | string[] | いいえ | 分類用タグの配列 |
| `parameters` | object | いいえ | 再生パラメータ |

**parameters オブジェクト**:

| フィールド | 型 | 必須 | 説明 |
|-----------|-----|------|------|
| `clip_gain` | number | いいえ | 素材の強さの補正（クリップゲイン）。0.0〜1.0（デフォルト: 1.0）。下の「clip_gain」と「強さの式」 |
| `loop` | boolean | いいえ | ループ再生の有無。デフォルトは `false` |

`stream_events.parameters` には `device_wiper` を含めない（SDK 送信側パラメータには関係しないため）。

### 同一 Event ID が両 bucket に存在する場合

`events.<id>` と `stream_events.<id>` が同じキーを持つ場合、両者の `parameters` は
**独立に読まれる**。読む側はその時点で使う bucket の値のみを参照する。Studio の「BOTH モード」
で authored された event はこのパターンで manifest に出力される。`clip_gain` も独立に読むが、1 つのイベントの素材なので
両方に同じ値を書くのが普通（Studio のエディタはイベントごとに 1 つの値を持ち、両方に書く）。

### clip_gain (number, 0.0–1.0, default: 1.0)

素材の強さの補正（クリップゲイン。音声の編集ソフトで、素材そのものに掛ける補正を指す語）。その WAV を何倍したものを、このイベントの素材とするか。**WAV と `clip_gain` は 2 つで 1 組**で、アプリの倍率（`app_gain`）が 1 の時にこのイベントが鳴らす強さを決める。WAV はフルスケールで書き（小さく作って上げると粗くなるため）、強さはここで持つ。

- `1.0`: WAV をそのまま再生（デフォルト）
- `0.7`: WAV の 70% の強さ（作る人が「これが中」と決めた値）
- 決める人: 素材を作る人が、Hapbeat を着けて、記録した本体の音量（`target_device.volume_*`・`parameters.device_wiper`）で決める。Studio のエディタのイベントごとの強さ。
- Kit を持つプロジェクトでは、この値が素材の強さの元になる。cue 表の `clip_gain` はその写し（[`cue-table.md`](cue-table.md) §9.1）。

### 強さの式（正本）

```text
output = clip × app_gain × device_volume
clip   = WAV × clip_gain
```

| 項 | 意味 | 決める人・置き場所 | 範囲 |
|---|---|---|---|
| WAV | 波形の形。フルスケールで書く | 素材を作る人 | −1〜1 |
| `clip_gain` | 素材の強さの補正。WAV と 1 組で「クリップ（素材）」 | 素材を作る人。Kit の manifest の `parameters.clip_gain`（Kit の無いプロジェクトは cue 表の `clip_gain`。[`cue-table.md`](cue-table.md) §9.1） | 0〜1 |
| `app_gain` | 再生するアプリが、呼ぶたびに掛ける倍率の積。1 = 素材どおり | アプリを作る人（UI なら一定、衝突なら速さに応じて、など） | 0 以上（上限なし） |
| device volume | Hapbeat 本体の音量 | 着ける人。アプリは知らない | 本体の段階 |

- **`app_gain` の部品**: 次の倍率はどれも名前を変えず（`gain` など）、契約では「これらの積が `app_gain`」として扱う。SDK の API の `gain` 引数、Event Map の項目の倍率と binding の出力、cue 表の route の `gain`・sfx の `volume`・variant の倍率（`hapticsGain`・`sfxVolume`・ramp）・`distanceFalloff`・`levelMap`・`gainJitterDb`（[`cue-table.md`](cue-table.md) §9）、Scene の記録の発生ごとの `events[].gain`（[`scene-recording.md`](scene-recording.md)）。
- **送る値**（PLAY の `gain`、stream では source の PCM に掛ける倍率）は `clip_gain × app_gain`。0 以上の有限の値で、**1 で頭打ちにしない**（DEC-116）。`app_gain` = 1 が素材どおり（Studio で決めた大きさ）で、1 を超えるとそれより大きく鳴る。送る側は `app_gain` やその部品を 0〜1 に制限しない。積が数でない（NaN）・無限・負のときは 0 を送る。本体は受けた `gain` を clamp せず、PCM16 の範囲を超えた分は出力段で飽和する（stream は SDK の PCM16 への変換で飽和する）。PLAY（本体に保存したクリップ）でも stream でも、同じ式・同じ値で同じ大きさになる（[`message-format.md`](message-format.md) PLAY「gain の範囲」）。
- **掛けるのは送る側（SDK・Studio）だけ**。本体は manifest の `clip_gain` を読まず（あっても無視する）、受け取った `gain` だけで鳴らす。
- 送る側は、呼ぶ時の `gain` で `clip_gain` を置き換えない（掛ける）。Event Map などへの取り込みで `clip_gain` を項目の倍率に焼き込んだり、項目の倍率で `clip_gain` を上書きしたりしない（2 つの値として持ち、送る時に掛ける）。
- 素材の `clip_gain` が分からないとき（Kit の無い StreamClip、manifest に無いイベント）は 1 として扱う。Kit を参照する項目で見つからないときは、送る側が警告を出してよい。
- stream（`stream_events`、stream_source）でも同じ。本体が stored clip に掛けるのではなく、SDK が source の PCM に `clip_gain × app_gain` を掛けてから混ぜ、STREAM_BEGIN の `gain` は 1.0 を送る（[`sdk-multi-stream.md`](sdk-multi-stream.md) §5.5、[`message-format.md`](message-format.md) STREAM_BEGIN）。

**device volume**: アプリ（SDK）は知らない。Studio は Kit を作った時の本体の音量を `target_device.volume_*` と `parameters.device_wiper` に記録しており、同じ音量に合わせれば作った人の意図した強さになる。

### device_wiper (integer, 0–127, optional)

イベント調整時の Hapbeat デバイスの MCP4018 ワイパー値。
再現性のための参照情報。デバイスが異なるモデルの場合は無視される。

### install_clips オブジェクト（オプション）

`install_clips` は **install-clips/ 配下の WAV ファイル** のメタデータ辞書。キーは `events.<id>.clip` と同じ表記（bare filename、サブディレクトリを含む場合はそのまま）。値はメタデータオブジェクト。`stream-clips/` 配下のファイルはここには含めない。バリデーションや表示用途に使用する。

| フィールド | 型 | 必須 | 説明 |
|-----------|-----|------|------|
| `duration_ms` | number | いいえ | クリップの再生時間（ミリ秒） |
| `sample_rate` | number | いいえ | サンプルレート（Hz） |
| `channels` | number | いいえ | チャンネル数 |
| `format` | string | いいえ | フォーマット識別子（例: `"pcm_s16le"`） |

### manifest.json の例

```json
{
  "schema_version": "2.0.0",
  "version": "1.0.0",
  "name": "basic-impacts",
  "description": "衝撃・打撃系の基本的な触覚フィードバック",
  "author": "Hapbeat",
  "created_at": "2025-01-15T10:30:00Z",
  "target_device": {
    "firmware_version_min": "0.1.0"
  },
  "events": {
    "basic-impacts.hit_medium": {
      "clip": "hit_medium.wav",
      "description": "中程度の打撃 (device baked)",
      "tags": ["impact", "basic"],
      "parameters": {
        "clip_gain": 0.8,
        "device_wiper": 64,
        "loop": false
      }
    },
    "basic-impacts.hit_soft": {
      "clip": "hit_soft.wav",
      "description": "軽い打撃"
    },
    "basic-impacts.hit_hard": {
      "clip": "hit_hard.wav",
      "description": "強い打撃 (FIRE と CLIP 双方を持つ BOTH 例)",
      "parameters": {
        "clip_gain": 1.0,
        "device_wiper": 64
      }
    }
  },
  "stream_events": {
    "basic-impacts.hit_hard": {
      "clip": "hit_hard.wav",
      "description": "強い打撃 (SDK streaming variant — events と同 ID で BOTH 表現)",
      "parameters": {
        "clip_gain": 1.0
      }
    },
    "basic-impacts.rain_loop": {
      "clip": "rain_loop.wav",
      "description": "雨の環境音触覚 (host streaming)",
      "parameters": {
        "clip_gain": 0.3,
        "loop": true
      }
    }
  },
  "install_clips": {
    "hit_medium.wav": {
      "duration_ms": 150,
      "sample_rate": 16000,
      "channels": 1,
      "format": "pcm_s16le"
    },
    "hit_soft.wav": {
      "duration_ms": 100,
      "sample_rate": 16000,
      "channels": 1,
      "format": "pcm_s16le"
    },
    "hit_hard.wav": {
      "duration_ms": 200,
      "sample_rate": 16000,
      "channels": 1,
      "format": "pcm_s16le"
    }
  }
}
```

## 6. wav ファイル要件

### フォーマット

| 項目 | 推奨値 | 許容範囲 |
|------|--------|----------|
| フォーマット | PCM WAV（リニア PCM） | PCM WAV のみ（圧縮フォーマットは不可） |
| サンプルレート | 16000 / 24000 / 44100 Hz | 8000 Hz 〜 48000 Hz |
| ビット深度 | 16bit | 8bit または 16bit |
| チャンネル | モノラル（1ch） | モノラル推奨（デバイスがモノラル出力のため。ステレオファイルは左チャンネルのみ使用される可能性がある） |
| ファイルサイズ | — | 1 ファイルあたり最大 1MB を推奨 |

### 注意事項

- 圧縮形式（MP3、AAC、OGG 等）は対応しない。必ず PCM WAV を使用すること。
- デバイスはモノラル出力のため、ステレオファイルを使用してもステレオ効果は得られない。ファイルサイズ削減のためモノラルを推奨する。
- ESP32-S3 のメモリ制約上、極端に長い wav ファイルはストリーミング再生が必要になる場合がある。短いクリップ（数百ミリ秒〜数秒）を推奨する。

## 7. Kit のライフサイクル

Kit は以下のライフサイクルで管理される。

```
build → validate → install → activate → 差し替え / 削除
```

### 各フェーズの説明

1. **build（ビルド）**: wav ファイルと manifest.json を作成し、Kit ディレクトリを構成する。SDK ツールにより自動生成することもできる。
2. **validate（検証）**: manifest.json のスキーマ検証、Event ID 形式の検証、参照される wav ファイルの存在確認、wav フォーマットの検証を行う。
3. **install（インストール）**: Kit ディレクトリをデバイスのファイルシステムに転送する。
4. **activate（有効化）**: デバイスが Kit を読み込み、Event ID とクリップの対応表をメモリに展開する。デバイスは起動時にインストール済み Kit を自動的に有効化する。
5. **差し替え / 削除**: 既存の Kit を新しいバージョンに差し替える、または不要になった Kit を削除する。

## 8. インストール方式

### 初期（v1）

- **USB / シリアル経由**: 開発用 PC からシリアル接続経由で Kit ディレクトリをデバイスに転送する。
- **ファイルシステム**: デバイスの SPIFFS または LittleFS 上に Kit ディレクトリを配置する。
- **ツール**: SDK 提供の CLI ツールまたはスクリプトによりインストールを自動化する。

### 将来の拡張

- **Wi-Fi 経由**: デバイスが Wi-Fi に接続された状態で、Web UI またはアプリケーションから Kit をアップロードする。
- **BLE 経由**: Bluetooth Low Energy を利用した Kit 転送（ファイルサイズの制約あり）。
- **SD カード**: SD カードに Kit を配置し、デバイスに挿入することでインストールする。

### デバイス上のディレクトリ配置

```
/kits/
  <kit-id>/
    manifest.json
    install-clips/      ← デバイスにインストールされる command-mode wav
      *.wav
    assets/
```

デバイスは `/kits/` ディレクトリ配下の各サブディレクトリを Kit として認識する。`stream-clips/` 配下のファイルは SDK 専用なのでデバイスには転送されない。

## 9. バージョニング

### Kit バージョン

- Kit のバージョンは [Semantic Versioning（semver）](https://semver.org/) に準拠する。
- 形式: `MAJOR.MINOR.PATCH`（例: `1.2.0`）
- バージョン変更の指針:
  - **MAJOR**: 後方互換性のない変更（Event ID の削除・名前変更等）
  - **MINOR**: 後方互換性のある機能追加（新規 Event ID の追加等）
  - **PATCH**: バグ修正・微調整（wav ファイルの音質改善等）

### スキーマバージョン（schema_version）

- manifest.json 自体のスキーマバージョンを示す。
- スキーマに互換性のない変更が加えられた場合、メジャーバージョンが上がる。
- デバイスファームウェアは対応する schema_version の範囲を持ち、非対応バージョンの Kit はロードを拒否する。範囲は 1.x のファームが `get_info` の `caps.kit_schema`（major の min / max）で申告する（`serial-config.md` §4.1）。Kit を書き込むツール（Studio・helper）も書込みの前に照合する（`versioning.md` §11）。0.x のファームは schema_version を照合していない。
- 機体が受け付ける `install-clips/` の音声の形式は `caps.kit_clip_formats` で申告する。現行の形式は WAV（PCM16）だけである。

## 10. 制約事項

### Kit 全体サイズ

- デバイスのフラッシュ容量に依存する。初期は **4MB** を想定する。
- デバイスに焼き込まれるのは `install-clips/` 配下と manifest.json のみ。`stream-clips/` 配下と assets/ は転送対象外。
- Kit 全体（manifest.json + install-clips/）のサイズが、この容量の範囲内に収まる必要がある。
- 複数の Kit を同時にインストールする場合は、合計サイズが容量を超えないよう管理する。

### Event ID の重複禁止

- 1つの Kit 内で同一の Event ID を複数回定義することはできない（JSON オブジェクトのキーとして自然に一意となる）。
- 複数の Kit がデバイスにインストールされている場合、Event ID が重複した場合の動作は未定義とする（将来の仕様で優先順位ルールを定める可能性がある）。

### clip ファイルの配置

- `events.<id>.clip` で指定する WAV は `install-clips/` 配下、`stream_events.<id>.clip` で指定する WAV は `stream-clips/` 配下に配置しなければならない。
- これら 2 つのディレクトリの外部にあるファイルを `clip` フィールドで参照することはできない。
- 相対パスで `../` を使用してディレクトリ外を参照することは禁止する。
- `clip` フィールドの値は bare filename（例: `"hit.wav"`）またはサブディレクトリ付き相対パス（例: `"impacts/hit.wav"`）。bucket に応じた subdir prefix (`install-clips/` / `stream-clips/`) を JSON 上に書く必要はなく、読む側が bucket から自動解決する。

### ファイル名の制約

- ファイル名には英小文字、数字、ハイフン、アンダースコア、ドット（拡張子用）のみを使用することを推奨する。
- スペースや日本語文字をファイル名に含めることは非推奨とする（ファイルシステムの互換性のため）。

### その他

- manifest.json のエンコーディングは UTF-8 とする。
- wav ファイルの拡張子は `.wav` でなければならない（大文字小文字は区別しない）。
