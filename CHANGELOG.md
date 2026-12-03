# Changelog

本 repo の版は [specs/versioning.md](specs/versioning.md) §3.7 に従う。major は全製品の major、minor は追加だけの仕様変更、patch は文言の修正である。1.0.0 までは tag を打たず、変更を「Unreleased」に積む。各項目には `versioning.md` §6 の分類（追加・破壊・修正）を付ける。

## Unreleased

### 追加

- `scene-recording.md` §3.7 動画のプロジェクトで道具が書くもの: `kind` が `video` のプロジェクトでは、Studio などの道具が `viewer-data.json` の `events` を直接書き換えてよい（発生の追加・削除・付け替え。移動は今までどおり `viewer-edits.json` の `t`）。そのとき `viewer-edits.json` の上書きも同じ書き込みで直し、孤児を作らない。イベント（cue）の追加・改名・削除は cue 表と記録・`viewer-lib.json` を一緒に書く。JSON の書き方（2 スペース・末尾の改行・`events` は時刻順）と、動画から新規に作るときの最小の形（paths・`project_name`・Kit 名・fps・frames）。`cue-table.md` §4 に cue の表示名 `label`（任意、どの文字でもよい）。schema `cue-table` とテスト（DEC-119）。`kind` が `game` のプロジェクトの扱いは変えない。

- `scene-recording.md` §3.5 `viewer-edits.json`（schema `scene-viewer-edits.schema.json`）: 人が Studio の Scene で発生ひとつずつに付けた強さ（`gain`）と時刻（`t`）を、記録（`viewer-data.json`）とは別に持つ。発生は記録の `name`・`t`・`hand` で指し（半フレーム以内）、再生する側が記録に重ねる。撮り直しは記録だけを作り直すので、上書きは残る。Studio は記録を書き換えない。§3.6 に Studio の版の置き場 `versions/`（本仕様の対象外）。`kit-format.md`・`cue-table.md` §9 の `app_gain` の部品に、上書きした `gain` を書いた（DEC-112）。

- `scene-recording.md` §3.1 `viewer-lib.json` の `kind`（`game` が既定、`video`）: プロジェクトの種類。`viewer-edits.json`（§3.5）は `kind` が `video` のプロジェクト（映像に触覚を付ける）だけで使い、`game` のプロジェクトでは Studio は書かず、再生する側は重ねない。ゲームには記録の時刻が無いので、`game` のプロジェクトで Scene で直した強さは cue 表の倍率（route の `gain`・sfx の `volume`・variant の `hapticsGain`・`sfxVolume`）に入り、ゲームへ取り込まれる。ある発生だけを変えるときは別の variant にする。`session.json` の `lib` にも書ける。`cue-table.md` §9・`kit-format.md` の `app_gain` の部品の文も合わせた。schema `scene-viewer-lib` と fixture（DEC-114）。`viewer-edits.json` が未公開なので、追加として扱う。

- `cue-table.md`: 触覚の route に左右比 `pan`（−1..1、既定 0）と再生速度 `rate`（0.25..4、既定 1）、ループの cue の route に `panMap`・`rateMap`（`levelMap` と同じ形で、同じ入力から左右比・再生速度を決める）（§4.4・§5.4・§5.6・§6・§9）。効果音（sfx）には足さない。Event Map からの初版（§10）にも 4 つを足した（一覧の `events[]`、まとめる条件、route への写し、`panMap` / `rateMap` は強さと同じ入力の binding のときだけ）。schema `cue-table`・`cue-inventory` と fixture（DEC-113）。省略可能な項目の追加なので、1.0 の読み手（Studio 1.0・helper 1.0）は未知の項目として無視し（`versioning.md` §7.1）、左右比・再生速度を掛けずに鳴らす。Studio は未知の項目を保ったまま書き戻す（§2）。

### 修正

- `scene-recording.md` §3.4（Studio の動作、参考）: 場面の一覧は記録の発生を 1 つずつ載せ、タイムラインのバーと 1 対 1 にする。`moment_rules` は使わない（あっても無視する。schema は変えない）（DEC-112）。

## 1.0.0 — 2026-11-06

### 追加

- `versioning.md` を全面改訂（DEC-096）: 全製品の major を揃える規則、「SDK・helper の major ≥ ファームの major なら動く」、同じ major の中は追加だけ、製品単独で major を上げない、方式の世代（Stream Gen 1 / Gen 2）の呼び方、変更の分類表、無視する規則と拒否する規則、凍結している形式、永続データの版、0.x → 1.x の移行表、1.0 の条件。
- `message-format.md`: §4.0 拡張の規則と command_type の割当、0x12 CAPS_REQ / 0x13 CAPS（能力申告）、0xFF ERROR のコード表と返す規則、`protocol_version` の意味、STOP_ALL が stream session を終えること、PING・PONG の凍結。
- `serial-config.md`: `get_info` の `caps`・`stream_protocol`・`storage_incompatible`、§4.23 `reset_storage`。
- `stream-session.md`: 1.x の要件（拡張 PING は unicast で TTL/3 以下、lease slot は 32 以上、再発行の規則と tail の flag bit 2 `lease_reissued`、stream を受けないノードの tail、受信側の判定順と ERROR、送信側の要件、診断の項目）と、1.x の SDK の PONG の分類規則（32 byte 以上の tail を読み、予約と未知の flag を無視する）。superseded の保留を解くのは `lease_reissued` の応答だけ。
- `sdk-multi-stream.md`: `deferredReason` の値の追加、BEGIN の再送、live source の無入力時の無音、STOP_ALL で止まった endpoint の扱い（§6.13）。
- `helper-streaming.md`: 既存の `stream_ack`・`stream_displaced` の定義、`stream_lost` と `stream_begin.takeover`（1.x）。
- `helper-ws.md`（新規）: `helper_hello` の `generation`・`types`・`features` と、Studio・ブラウザの client が能力で機能を判定する規則。
- `sdk-multi-stream.md` §6.14 差し替え（re-splice、Unity SDK の実装を契約にした）と §6.15 モーター 1 個の endpoint では pan を適用しない混合。`message-format.md`: モーター 1 個の受信機は stereo の stream を (L+R)/2 で鳴らす、`haptic_channels` はモーターの数、BEGIN の flush の閾値 32 ms を契約として扱う。
- `kit-format.md`: `caps.kit_schema` と `caps.kit_clip_formats` による照合。
- fixture `stream-session-cases.json`（PONG の分類と受信側の判定）、`wire-extension-cases.json`（CAPS・ERROR・PLAY の末尾・PING の長さ）と、その参照テスト `tests/test_wire_compat.py`。
- `display-layout.md`「UI 設定のボタンと画面の向き」（DEC-098）: UI 設定（ui-config）の `display.orientation` と `display.button_actions`。ボタンの ID は画面の文字が読める向きで見た位置（Band は左・中央・右、Duo は 3 個の列の上・中・下と 2 個の列の上・下）で、機器が向きに応じて物理スイッチへ割り当てる。Wi-Fi 選択画面の操作も位置で固定する。
- `scene-recording.md` §2 の `takes`、§5 記録のログ（JSON Lines の `start` / `take` / `take_end` / `cue` / `level` / `fail` / `end`、印 `HAPBEAT_SCENE `）、§6 プロジェクトの設定 `hapbeat-scene.json`、§7 記録と cue 表の突き合わせ。`cue-table.md` §10 イベントの一覧（`inventory.json`）と Event Map から cue 表の初版を作る規則（DEC-101）。schema `scene-log-record`・`scene-project`・`cue-inventory` と `scene-session` の `takes`、fixture `sample-scene-log.jsonl`・`sample-scene-project.json`・`sample-cue-inventory.json`。
- `scene-recording.md`: 動画のプロジェクト（ゲームの記録を使わず、映像に触覚を付ける。`viewer-data.json` が原本）、§3.2.1 `viewer-data.json` の任意の `chapters`（映像の区切り。選んで再生・範囲で繰り返す目印）、§3.3 映像の音声トラックは任意で、動画のプロジェクトでは再生する側が番組の音として流してよい。schema `scene-viewer-data` の `chapters`。
- `demo-session.md`「デモごとの設定」と descriptor の option の `scope`（`session` / `device`）、`demo-switch-control.md`「Demo settings」の `DEMO_SETTINGS_GET` / `DEMO_SETTINGS` / `DEMO_SETTINGS_SET`（DEC-099）。`DEMO_SETTINGS` の `hub_id`。schema と fixture（`descriptor_boxing`、`unsigned_demo_settings_*`）。
- `display-layout.md`「装着位置の切り替え」（DEC-100）: UI 設定の `ui.position_cycle`（装着位置の並び）とボタンの動作 `position_cycle`（押すたびに並びの次の位置へ）。`device-addressing.md` §7 の存在しない `position_inc/dec` を `position_cycle` に改めた。
- `pwm-experiment.md`: 対象のファームに `band_v3_pwm`（BandWL v3 で band_v4_pwm と同じ MCU-PWM の改造をした基板）を加えた。board は `band_wl_v3` のまま、`get_info` の `haptic_pwm` で見分ける。

### 破壊

- 強さの名前を付け直す（DEC-103）: Kit の manifest の `parameters.intensity` → `parameters.clip_gain`、cue 表の `clips.<clip>.intensity`・`sounds.<Sound>.intensity` → `clip_gain`（cue 表でもこの欄だけ snake_case）、イベントの一覧の `events[].intensity` → `clip_gain`、`SDK_gain` → `app_gain`。式の正本は `kit-format.md`「強さの式（正本）」: `output = clip × app_gain × device_volume`、`clip = WAV × clip_gain`、送る値は `clamp(clip_gain × app_gain, 0, 1)`。API の `gain` 引数・Event Map の項目・route・variant・距離・Scene の発生の `gain` は名前を変えず `app_gain` の部品とする。STREAM_BEGIN の `gain` は 1.0 を送り、強さは source の PCM に掛ける（`message-format.md` と `sdk-multi-stream.md` §5.5 の食い違いを解消）。`cue-table.md` §9.1 素材の強さの元（Kit を持つプロジェクトは Kit の manifest、cue 表は写し。Kit の無いプロジェクトは cue 表）。古い名前は読まない（Kit の manifest・cue 表の clips と sounds・イベントの一覧の schema も、古い名前を拒否する）。`helper-streaming.md` に「Stream gain」を足す: `stream_begin` の `gain` は省くか 1.0 を送り、強さは PCM に掛ける。Helper は 0〜1 の外の `gain` を `stream_ack` の `error` で拒む。
- なし。0.x のうち Stream Gen 2 に対応した SDK（`versioning.md` §9）は、1.x のファームとつながる（PING・PONG と Stream Gen 2 のパケットの形は変えていない）。0.x の SDK は、1.x のファームが送る ERROR を無視するかログに出すだけで、`lease_reissued` の付いた応答は不正な tail として無視する（0.5.0 と同じく保留のまま）。実機で確認する。
- Kit の `firmware_version_min` は major だけを比べ、`firmware_version_max` は照合しない（`versioning.md` §11）。0.x のファームは semver 全体で比べるため、1.x の書き手が `1.0.0` と書いた Kit を 0.x の機体は拒否する（意図どおり）。
- UI 設定のボタンの ID の意味（DEC-098）: これまで機器は ID を回転させない向きの物理位置として割り当てていた。`orientation: "flipped"` の UI 設定では、左右（Duo は列の上下と左右）の働きが入れ替わる。Studio の表示も見た目の位置に揃える。

### 修正

- `stream-session-v2.md` を `stream-session.md` に改名し、「v1 / v2」を Stream Gen 1（セッションなし方式）/ Stream Gen 2（セッション方式）に改めた。fixture `stream-session-v2.json` は各 SDK のテストが参照しているため名前を変えていない。
- `message-format.md`: パケットの上限（送信側 1472 bytes 以下、受信側 1500 bytes まで）、BEGIN は 28 bytes 以上で target は NUL を含め 64 bytes 以内、STREAM 系の seq の扱い。
- `stream-session.md`: lease の追い出しは最後の PING が最も古いもの、greater END の意図、DATA は 1 byte 以上の音声を持つ、前提（同時に 1 session、PING と stream は同じ socket）。
