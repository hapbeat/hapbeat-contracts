# Demo Switch control protocol

複数の独立 demo runtime を、同一 LAN 上の controller から logical demo ID で切り替えるための制御プロトコル。触覚 command plane（UDP 7700）とは独立した control plane であり、触覚・音声 payload を運ばない。

## Transport and lifecycle

- UDP 7710。payload は UTF-8 JSON object 1 個、最大 **1024 bytes**。断片化、連結、末尾の非 JSON byte は禁止。
- controller は切替先 IPv4 が未設定のとき、`DISCOVER` だけを LAN broadcast で 7710 へ送ってよい。前面 runtime は送信元 endpoint へ `HERE` を unicast で返す。controller は同じ nonce に対する有効な応答元が 1 IPv4 だけの場合に限り、その address を最大 30 秒 cache して以後の `SWITCH` を unicast する。0 台または複数台なら `SWITCH` を送ってはならない。
- demo runtime は process が生きている間 7710 を bind する（境界設定・システムメニュー・OS の一時停止で前面でなくなっても受信を続ける）。前面でない間も `DISCOVER` に `HERE`、`QUERY` に `STATE`（`foreground: false`）を返すが、`SWITCH` と `CONTROL` は実行せず `FAILED` / `not_allowed`（message は `not in foreground`）を返す。bind に失敗したとき（直前のアプリや裏に残ったアプリのソケットが残っている等）は、前面にいる間は bind できるまで約 1 秒間隔で再試行し続ける（数秒で諦めない。裏のアプリが終われば受信を始められるように）。前面でない間は再試行を止め、前面に戻ったら再開する。bind できないまま 5 秒たったら、警告ログ `DEMO_SWITCH_BIND_WAITING`（Unity は `[Demo Switch] Waiting for UDP 7710`）を出す。controller は adb で端末を調べられる場合、このログと裏で動いている demo のプロセスを手がかりに、原因（ほかの demo がポートを使っている）を利用者に示してよい。Android では受信中 `WifiManager.MulticastLock` を保持してよい（broadcast の `DISCOVER` を落とさないため）。切替順序は `ACK` 送信、listener 停止、切替前通知、local allowlist に解決した runtime 起動の順。
- 次 runtime は controller endpoint と sequence を platform-specific launch context で引き継ぎ、初期化後にその endpoint へ `READY` を返す。起動できなければ現在 runtime が `FAILED` を返す。
- launch context の搬送方法、process/application 起動 API は platform adapter の責務であり、この規範プロトコルには含めない。

## Identifiers and sequence

`controller_id` と `demo_id` は ASCII の `[a-z0-9][a-z0-9._-]{0,63}`。network command は `demo_id` だけを指定し、package name、activity、executable、URI、arbitrary arguments を含めてはならない。receiver は local settings の allowlist で `demo_id` を launch target に解決する。

`seq` は controller ごとに単調増加する JSON integer（1..9007199254740991）。receiver は受理済み最大値を再起動後も永続化する。`seq` が保存値以下なら起動せず、同じ `controller_id` / `seq` / `demo_id` の再送には以前と同じ terminal result を返してよい。それ以外は `FAILED` / `replay` とする。

## Command

```json
{"version":1,"type":"SWITCH","controller_id":"m5-main","seq":42,"demo_id":"gloveball","auth":"0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef"}
```

必須 field は `version`, `type`, `controller_id`, `seq`, `demo_id`。`version` は `1`、`type` は `SWITCH` 固定。`auth` は HMAC authentication 使用時に必須で、小文字 hex 64 文字。未知 field は version 1 では拒否する。

## Status

### In-application CONTROL

`CONTROL` operates only on the foreground runtime whose `current_demo_id` equals
`demo_id`; it never launches another application. Required fields are `version`,
`type`, `controller_id`, `seq`, `demo_id`, `action`, `scene_id`; optional `auth`.
The same identifier, payload, authentication and persistent sequence rules apply.
Unknown fields are rejected. Actions are `menu_open`, `menu_close`, `recenter`,
`restart`, `scene`, `haptics_on`, `haptics_off`, `haptics_ui_show`, `haptics_ui_hide`,
`recenter_ui_show`, `recenter_ui_hide`, `tutorial_start`, `hand_style_ghost`, `hand_style_skin`,
`session_next`, `session_retry`, `hub_top`, `hub_replay`, `haptics_test`.
`scene_id` is a logical identifier for `scene`, one of the positions below (or empty) for
`haptics_test`, and MUST be the empty string for every other action. The four `haptics_*` actions set Hapbeat
output and the visibility of the in-view haptics button as defined in
[Demo Session](demo-session.md#触覚-onoff); a runtime that does not declare
`supports.haptics_toggle` rejects them with `FAILED/not_allowed`. Like menus they are
explicit set operations, never toggles. `recenter_ui_show` / `recenter_ui_hide` set the visibility of
the in-view 視線をリセット button ([Demo Session](demo-session.md#視線をリセット)); `recenter` performs the same
reset as that button. `tutorial_start` starts the runtime's tutorial from its beginning (runtimes without a
tutorial reject it with `FAILED/not_allowed`).

`hand_style_ghost` / `hand_style_skin` set the look of the shared hands ([Demo Session](demo-session.md) `hand_style`),
explicitly like `haptics_*`. A runtime that does not draw the shared hands rejects both with `FAILED/not_allowed`, and so
does one whose shared hands have only the ghost look (no hand mesh available) for `hand_style_skin`. Within a Demo
Session the new look carries over to the following steps (the next ticket's `hand_style`), like `haptics_ui`. On the
Hub they change the Hub-wide setting, the same as its manage screen ([Hub settings](#hub-settings)).

`session_next` does what the pause panel's 次へ and the completion panel's 次へ / デモを終了 do: it launches the next step,
or the finish runtime (the Hub) after the last one. Only a runtime in a Demo Session (`step_index` ≥ 0) accepts it. It
ends like `PRESET_START`: `ACK`, then `READY` with `current_demo_id` set to the launched demo once this runtime has left the
foreground, or `FAILED/launch_failed`. `session_retry` is the completion panel's もう一度, accepted only while that panel
shows もう一度 (the step's `retry`); `READY` follows once the step has restarted.

`hub_top` and `hub_replay` are handled only by the Hub; other runtimes reject them with `FAILED/not_allowed`.
`hub_top` shows the Hub's top screen, as 完了 (manage screen) and トップへ (finish screen) do, and is accepted on the top
screen too (nothing changes). Unlike the Hub's preset and settings commands it is accepted while the manage screen
is open, and closes it (what the manage screen has saved stays). `hub_replay` is the
finish screen's 最初から（同じプラン）: the finished plan starts again from its first step with the Hub-wide launch
settings, accepted only on the finish screen, and ends like `session_next`.

`haptics_test` is the Hub's haptics check, the same as the 触覚テスト button of its manage screen: the Hub plays a 100 Hz
sine for 1 s at a fixed moderate level to this headset's Hapbeat address (the [device address](demo-session.md#端末ごとの-hapbeat-宛先device-address-file),
the address every demo on this headset uses). Staff use it when setting up a headset to confirm that its Hapbeat devices are
reached and that their group matches the headset. Only the Hub handles it (other runtimes reject it with
`FAILED/not_allowed`); it is accepted on every Hub screen, the manage screen included, and `READY` follows once the
tone has been handed to the Hapbeat SDK (not when it ends). A Hub built without the Hapbeat SDK rejects it.

`haptics_test` may name one position in `scene_id`, so that staff can tell whether the devices are worn on the right
places (left and right swapped, say): `neck`, `right_wrist` or `left_wrist`, for the
[device-addressing](device-addressing.md) positions `pos_neck`, `pos_r_wrist` and `pos_l_wrist` of this headset's address.
With a position the Hub plays the same 100 Hz tone for 0.6 s to that position only; with an empty `scene_id`, 1 s to the
whole address as above. Any other value makes the CONTROL invalid, dropped without a reply like any invalid payload (so
does a Hub from before positions, for any position): a remote that gets no reply says that the Hub may be too old. A remote that checks all three sends them one
at a time, neck, right wrist, left wrist, each after the previous tone has ended, and shows which one is playing.

Runtimes that host the shared pause panel handle `menu_open` / `menu_close` with it when the scene has no
app-specific menu adapter, and `restart` with the shared restart (the same as the panel's 最初からやり直す) when
the app registers none. A runtime rejects an action only when neither an adapter nor a shared handler exists. Scene IDs resolve through an application
allowlist, never to supplied paths or executable names. `restart` reloads the
current experience, not the OS process. `recenter` uses the application's authored
start/reposition policy, not a privileged OS recenter command.

```json
{"version":1,"type":"CONTROL","controller_id":"m5-main","seq":43,"demo_id":"volley","action":"scene","scene_id":"block"}
```

CONTROL uses the COMMAND HMAC header and fields in this order: `version`, `type`,
`controller_id`, `seq`, `demo_id`, `action`, `scene_id`. Both added fields are signed,
including an empty `scene_id`. SWITCH's fields and canonical bytes are unchanged.
An unsupported action/scene, mismatched current demo, or busy receiver returns
`FAILED/not_allowed` without executing. On acceptance send ACK, retain the
listener, perform the operation on the application thread, then send READY only
after completion (for scenes, after the new scene initializes). Execution failure
returns `FAILED/launch_failed`. Status uses the existing schema and is correlated
by controller ID, sequence and demo ID. A receiver accepts at most one operation
at a time; duplicate sequences never execute twice. Menus use explicit open/close,
not toggle, so repeated user actions do not invert state accidentally. Pending
operations are not replayed when an application regains foreground.

Controllers discover the foreground demo before CONTROL, including when an HMD
address is manually configured (unicast DISCOVER/HERE is permitted there).
Do not replay queued controls on a different demo after a transition. An operator
must request the action again after a mismatch or failure.

```json
{"version":1,"type":"READY","controller_id":"m5-main","seq":42,"demo_id":"gloveball","current_demo_id":"gloveball","code":"ok","message":"","auth":"..."}
```

`type` は次のいずれか。

- `ACK`: command の認証、allowlist、sequence 検査が完了し、切替を開始する。起動成功を意味しない。
- `READY`: 切替先 runtime が前面初期化を完了し、7710 を bind した。
- `FAILED`: command を実行しない、または切替先の起動に失敗した。`code` は `invalid_payload`, `unsupported_version`, `invalid_auth`, `unsigned_disabled`, `not_allowed`, `replay`, `launch_failed`, `listener_failed` のいずれか。

全 status の必須 field は `version`, `type`, `controller_id`, `seq`, `demo_id`, `current_demo_id`, `code`, `message`。`message` は診断用で 256 UTF-8 bytes 以下。shared secret 設定時は status にも `auth` が必須。

## HMAC-SHA256 authentication

shared secret が設定されている receiver は有効な `auth` のない command を拒否する。secret が空の場合、receiver は設定により (A) isolated demo LAN 用 unsigned mode を警告付きで許可、または (B) receiver を無効化する。secret を source、fixture、serialized distributable asset に格納してはならない。

HMAC input は次の canonical bytes とする。

1. 各値を JSON decode 後の値として扱う。integer は leading zero のない base-10 ASCII にする。
2. 各 field を `name=<N>:<value>\n` とする。`N` は `<value>` の UTF-8 byte 数を base-10 ASCII で表す。改行は LF (`0x0A`)。`name`, `=`, `:`, `N` は ASCII。
3. command は header `HAPBEAT-DEMO-SWITCH/1\nCOMMAND\n` に `version`, `type`, `controller_id`, `seq`, `demo_id` の順で field を連結する。
4. status は header `HAPBEAT-DEMO-SWITCH/1\nSTATUS\n` に `version`, `type`, `controller_id`, `seq`, `demo_id`, `current_demo_id`, `code`, `message` の順で field を連結する。
5. HMAC-SHA256 key は shared secret の UTF-8 bytes。`auth` は digest の小文字 hex。比較は timing-safe に行う。

上記 command 例で `auth` を除く canonical string は次の通り（末尾にも LF がある）。

```text
HAPBEAT-DEMO-SWITCH/1
COMMAND
version=1:1
type=6:SWITCH
controller_id=7:m5-main
seq=2:42
demo_id=9:gloveball
```

JSON Schema は [`demo-switch-message.schema.json`](../schemas/demo-switch-message.schema.json)、例は [`sample-demo-switch-messages.json`](../fixtures/sample-demo-switch-messages.json) を正とする。

## Discovery

Quest の IPv4 手入力は必須ではない。controller は切替先が明示設定されていない場合、次の request を LAN broadcast で UDP 7710 へ送る。`nonce` は discovery round ごとに新しく生成する 16 文字の lowercase hex とし、再利用しない。

```json
{"version":1,"type":"DISCOVER","controller_id":"m5-main","nonce":"0123456789abcdef","auth":"..."}
```

前面 runtime は authentication と設定を検証した後、受信元 endpoint へ次を unicast する。

```json
{"version":1,"type":"HERE","controller_id":"m5-main","nonce":"0123456789abcdef","current_demo_id":"gloveball","auth":"..."}
```

`DISCOVER` の必須 field は `version`, `type`, `controller_id`, `nonce`、`HERE` はそれらに `current_demo_id` を加える。未知 field は拒否する。shared secret 設定時は `auth` が必須で、未設定時は receiver と controller の双方が isolated-LAN unsigned mode を明示している場合だけ受理する。

HMAC canonical bytes は command/status と同じ field encoding を使う。request は header `HAPBEAT-DEMO-SWITCH/1\nDISCOVER\n` に `version`, `type`, `controller_id`, `nonce`、response は header `HAPBEAT-DEMO-SWITCH/1\nHERE\n` に `version`, `type`, `controller_id`, `nonce`, `current_demo_id` の順で連結する。controller は nonce、controller ID、HMAC、送信元 IPv4 を検証し、600 ms 以上の収集 window 内で応答元が 1 IPv4 の場合だけ採用する。複数の Quest が応答した場合、最初の応答を勝手に選んではならない。

## State query

A controller may ask the foreground runtime for its current state. The request is sent like `DISCOVER`
(unicast to a known HMD, or broadcast), and the runtime answers by unicast to the source endpoint. Neither
message changes state, so no sequence number is used; a fresh 16-hex `nonce` per request correlates the reply.

```json
{"version":1,"type":"QUERY","controller_id":"remote-pixel","nonce":"0123456789abcdef"}
```

```json
{"version":1,"type":"STATE","controller_id":"remote-pixel","nonce":"0123456789abcdef","current_demo_id":"handdemo","foreground":true,"haptics_on":true,"haptics_ui":false,"recenter_ui":false,"paused":false,"step_index":1,"step_count":3,"device_model":"Oculus Quest 3","editor":false,"screen":"main","hand_style":"ghost"}
```

`foreground` is false while the runtime is not the focused foreground app (boundary setup, system menu, OS pause), when
it accepts no SWITCH / CONTROL; `haptics_on` is the current Hapbeat output state, `haptics_ui` / `recenter_ui` the
visibility of the in-view buttons, `paused` whether the shared pause (or the app's own menu pause) is active, and
`step_index` / `step_count` the Demo Session position (-1 / 0 outside a session).

`STATE` may also carry the following fields, in this order. Demo apps are rebuilt with a new package version one at a time, so
a controller treats a missing field as unknown, never as an error:

- `device_model`: the device model as the OS reports it (Unity `SystemInfo.deviceModel`, e.g. `Oculus Quest 3`), 1–64
  code points without control characters (U+0000–U+001F, U+007F–U+009F). It tells a headset from a PC on the LAN.
- `editor`: true when the runtime runs inside a development editor (Unity Editor, Unreal Play In Editor) rather than as an
  installed app. Controllers do not list such responders as headsets unless the operator asks for them.
- `screen`: `main`, `completion` (the completion panel, or the Hub's finish screen) or `manage` (the Hub's manage screen).
- `hand_style`: `ghost` or `skin`, the current look of the shared hands; absent when the runtime does not draw them.

Unknown fields are rejected. With a shared secret both messages carry `auth`: HMAC canonical bytes use the header
`HAPBEAT-DEMO-SWITCH/1\nQUERY\n` with `version`, `type`, `controller_id`, `nonce`, and `HAPBEAT-DEMO-SWITCH/1\nSTATE\n` with
`version`, `type`, `controller_id`, `nonce`, `current_demo_id`, `foreground`, `haptics_on`, `haptics_ui`, `recenter_ui`,
`paused`, `step_index`, `step_count`, then each of `device_model`, `editor`, `screen`, `hand_style` that is present
(booleans as `true` / `false`). Existing controllers that do not send `QUERY` are unaffected; `HERE` is unchanged.

## Hub presets

A controller may read, overwrite and start the Hub's presets 1–3 ([Demo Session](demo-session.md#hub)) without adb, so
that staff can prepare the Hub before an exhibition and visitors only press a preset on the Hub. Only the Hub
(`current_demo_id` `demo_hub`) handles these messages and those of [Hub settings](#hub-settings) and
[Hub start](#hub-start); other runtimes drop them without a reply. Controllers send
them unicast to an HMD whose `STATE` reports `demo_hub`, and treat no reply as "the Hub is not running".
Every message is a single datagram within the 1024-byte limit.

A preset carries `name`, `visible` and `steps`:

- `name`: the empty string (no name) or 1–40 code points with the rules of the
  [remote preset transfer](demo-session.md#リモコンへのプリセット受け渡しqr--リンク) `name`. Shown on the Hub's preset button.
- `visible`: whether the Hub's top screen offers the preset (the Hub still hides one without installed steps).
- `steps`: 0–32 steps with the rules of the Hub start extra `steps` (`demo_id`, optional `options`, optional `retry`,
  default false). An empty list clears the preset.

The Hub-wide launch settings (`haptics_ui`, `recenter_ui`, `hand_style`, `narration_volume`, `haptics_delivery`, staff waiting mode, the demo tiles shown) are
not part of a preset; they are read and changed with [Hub settings](#hub-settings), and in-run state with `CONTROL`.

### Read

`PRESET_GET` is answered like `QUERY` (no sequence; a fresh `nonce` per request; answered while not foreground too):

```json
{"version":1,"type":"PRESET_GET","controller_id":"remote-pixel","nonce":"0123456789abcdef","preset":1,"from":0}
```

```json
{"version":1,"type":"PRESET","controller_id":"remote-pixel","nonce":"0123456789abcdef","preset":1,"revision":7,"name":"XR Kaigi A","visible":true,"step_count":2,"from":0,"steps":[{"demo_id":"energy-duel","options":{"tutorial":"on"},"retry":true},{"demo_id":"volley","options":{"scene":"match"}}]}
```

- `preset` is 1–3 and `from` the first step wanted (0–31). `PRESET` returns as many steps from `from` as fit in 1024
  bytes. When `from + steps.length < step_count` the controller asks again with the next `from`.
- `revision` is a non-negative integer that the Hub increases whenever the preset is saved (by its own editor or by
  `PRESET_SET`). If it differs between the pages, the controller starts reading again from 0.
- When `from >= step_count`, `steps` is empty. When the step at `from` alone does not fit, `steps` is empty although
  `from < step_count`; the controller reports that the preset cannot be shown and can only be edited on the Hub.
- The Hub answers the stored data, including steps whose demo is not installed.

### Write and start

`PRESET_SET` overwrites one preset; `PRESET_START` starts a session from it, like the start extra `{"preset":n}`
(the Hub-wide launch settings apply).

```json
{"version":1,"type":"PRESET_SET","controller_id":"remote-pixel","seq":44,"demo_id":"demo_hub","preset":1,"name":"XR Kaigi A","visible":true,"steps":[{"demo_id":"energy-duel","options":{"tutorial":"on"},"retry":true},{"demo_id":"volley","options":{"scene":"match"}}]}
```

```json
{"version":1,"type":"PRESET_START","controller_id":"remote-pixel","seq":45,"demo_id":"demo_hub","preset":1}
```

- Both follow the `CONTROL` rules: `demo_id` must equal `demo_hub` (the current demo), persistent sequence, the same
  status messages and codes, one operation at a time, nothing executes while not foreground. The Hub also refuses them
  with `FAILED/not_allowed` while its manage screen is open (staff are editing) or a launch is in progress.
- `PRESET_SET` is validated as a whole before anything is stored: every `demo_id` must be installed (a Hub catalog
  entry) and every option key and value must exist in that demo's descriptor. A violation stores nothing and returns
  `FAILED/invalid_payload` (unknown option) or `FAILED/not_allowed` (demo not installed) with the first offending
  `demo_id` in `message`. On success the Hub sends `ACK`, stores the preset (increasing `revision`), refreshes its
  screens and sends `READY`; a storage failure returns `FAILED/launch_failed`.
- A plan whose `PRESET_SET` would exceed 1024 bytes cannot be written by a controller; controllers show the remaining
  bytes while editing. The Hub's own editor still allows up to 32 steps.
- `PRESET_START` fails with `FAILED/not_allowed` when the preset has no installed step. Otherwise the Hub sends `ACK`,
  launches the first demo and sends `READY` (`current_demo_id` = that demo) once it has taken the foreground, or
  `FAILED/launch_failed`. Nothing is carried to the launched demo; the controller follows with `QUERY`.

### Authentication

With a shared secret all four carry `auth`. Canonical bytes use the field encoding above:

- `PRESET_GET`: header `HAPBEAT-DEMO-SWITCH/1\nPRESET_GET\n`, fields `version`, `type`, `controller_id`, `nonce`,
  `preset`, `from`.
- `PRESET`: header `HAPBEAT-DEMO-SWITCH/1\nPRESET\n`, fields `version`, `type`, `controller_id`, `nonce`, `preset`,
  `revision`, `name`, `visible`, `step_count`, `from`, `steps`.
- `PRESET_SET`: header `HAPBEAT-DEMO-SWITCH/1\nCOMMAND\n`, fields `version`, `type`, `controller_id`, `seq`, `demo_id`,
  `preset`, `name`, `visible`, `steps`.
- `PRESET_START`: header `HAPBEAT-DEMO-SWITCH/1\nCOMMAND\n`, fields `version`, `type`, `controller_id`, `seq`,
  `demo_id`, `preset`.

Booleans are `true` / `false`. The `steps` value is its steps joined with `|`; each step is
`<demo_id>;<options>;<retry>` where `<options>` is `key=value` pairs sorted by key (ordinal) and joined with `,`
(empty when there are none), and `<retry>` is `1` or `0` (`0` when omitted). Identifiers and option values cannot
contain `|`, `;`, `,` or `=`, so this is unambiguous. The example `PRESET_SET` above signs
`steps=46:energy-duel;tutorial=on;1|volley;scene=match;0`.

## Hub settings

A controller may read and change the Hub-wide settings of the manage screen without adb, so that everything the Hub's
manage screen offers can be done from the controller. Like the Hub presets, only the Hub handles these messages.

```json
{"version":1,"type":"HUB_SETTINGS_GET","controller_id":"remote-pixel","nonce":"0123456789abcdef","from":0}
```

```json
{"version":1,"type":"HUB_SETTINGS","controller_id":"remote-pixel","nonce":"0123456789abcdef","revision":3,"haptics_ui":false,"recenter_ui":true,"hand_style":"ghost","narration_volume":50,"staff_waiting":false,"player":1,"group":-1,"demo_count":2,"from":0,"demos":[{"demo_id":"volley","title":"Volley","visible":true},{"demo_id":"fps","title":"FPS","visible":false}],"haptics_delivery":"stream"}
```

- `HUB_SETTINGS_GET` is answered like `PRESET_GET` (no sequence, a fresh `nonce`, answered while not foreground too).
- `haptics_ui` / `recenter_ui`: the initial visibility of the in-view buttons for every launch (`recenter_ui` also for the
  Hub's own 視線をリセット button). `hand_style`: `ghost` or `skin`, for the Hub's own hands and every launch.
  `narration_volume`: 0–100 in steps of 10, the narration volume of every launch ([Demo Session](demo-session.md#ナレーションの音量)).
  `staff_waiting`: the staff waiting mode (the top screen waits for staff instead of offering presets and tiles).
  `haptics_delivery`: `stream` or `fire`, how every launch sends its haptics ([Demo Session](demo-session.md#触覚の送り方)).
  A Hub that has the setting always sends it; a Hub built before it omits the field, and a controller then neither shows
  nor sends the setting.
- `player` / `group`: this headset's [device address](demo-session.md#端末ごとの-hapbeat-宛先device-address-file) as the Hub read it at its
  start (1–99, or -1 when the axis is not specified or the file is missing or invalid). Read only.
- `demos`: the installed demos (Hub catalog entries) in catalog order, each with `demo_id`, `title` (the Hub's display
  name, 1–40 code points with the rules of a preset `name`) and `visible` (shown as a tile on the top screen). `demo_count`
  (0–64) is their number. Paging works like `PRESET`: `from` (0–63) is the first demo wanted, the reply carries as many as
  fit in 1024 bytes, and the controller asks again from `from + demos.length` while that is below `demo_count`.
- `revision` increases whenever the Hub saves its settings (its manage screen or `HUB_SETTINGS_SET`, including a preset's
  `visible`) or its [per-demo settings](#demo-settings). If it differs between the pages, the controller starts reading again
  from 0.

```json
{"version":1,"type":"HUB_SETTINGS_SET","controller_id":"remote-pixel","seq":46,"demo_id":"demo_hub","haptics_ui":false,"recenter_ui":true,"hand_style":"skin","narration_volume":60,"staff_waiting":false,"visible_demos":["volley"],"haptics_delivery":"fire"}
```

- `HUB_SETTINGS_SET` follows the `PRESET_SET` rules (CONTROL rules, refused with `FAILED/not_allowed` while the manage
  screen is open or a launch is in progress). It sets all five values and the tiles: `visible_demos` (0–64 distinct demo
  IDs) lists the installed demos shown as tiles, and every other installed demo is hidden. An ID that is not installed
  returns `FAILED/not_allowed` with that ID in `message` and stores nothing. The tile choice of demos that are not installed
  is kept as it is. `haptics_delivery` is optional: a controller sends it only when the Hub's `HUB_SETTINGS` carried it
  (a Hub built before it rejects the unknown field), and without it the Hub keeps its current value.
- On success the Hub sends `ACK`, stores the settings (increasing `revision`), applies them at once (its own hands and
  視線をリセット button, the top or staff waiting screen) and sends `READY`; a storage failure returns `FAILED/launch_failed`.
- The device address is not written here (it is pushed with adb, see Demo Session).

## Demo settings

A controller may read and change the Hub's [per-demo settings](demo-session.md#デモごとの設定) (the value of every
descriptor option of one installed demo, used for every launch of that demo from this Hub). Like the Hub settings, only
the Hub handles these messages.

```json
{"version":1,"type":"DEMO_SETTINGS_GET","controller_id":"remote-pixel","nonce":"0123456789abcdef","target":"boxing"}
```

```json
{"version":1,"type":"DEMO_SETTINGS","controller_id":"remote-pixel","nonce":"0123456789abcdef","hub_id":"5c1e0a9b7d3f2468","revision":4,"target":"boxing","installed":true,"settings":{"haptics_db":"2","round":"55"}}
```

- `DEMO_SETTINGS_GET` is answered like `HUB_SETTINGS_GET` (no sequence, a fresh `nonce`, answered while not foreground
  too). `target` is the demo's `demo_id`.
- `settings`: every option of the target's descriptor (both scopes, also those inactive by `when`) with the stored value.
  The reply must fit in 1024 bytes: when the Hub loads a descriptor whose `DEMO_SETTINGS` could exceed it (long option IDs
  or values), it logs a warning and keeps that demo out of the per-demo settings (its launches use the descriptor
  defaults as before; its `DEMO_SETTINGS` has `installed` true and empty `settings`, and `DEMO_SETTINGS_SET` for it returns
  `FAILED/not_allowed`). Descriptor authors keep option IDs and values short. For a demo that is not installed,
  `installed` is false and `settings` is empty.
- `hub_id`: 16 lowercase hex the Hub generates once (at its first start, from a secure random source) and stores with
  its settings. It identifies this Hub (headset) to a controller that keeps local copies of its per-demo settings, so the
  copies follow the headset and not its IP address or adb serial. It changes only when the Hub's data is cleared.
- `revision` is the same counter as in `HUB_SETTINGS` (it increases with every save of the Hub's settings, including a
  preset's `visible`, and of the per-demo settings; saving a preset's name or steps does not change it).

```json
{"version":1,"type":"DEMO_SETTINGS_SET","controller_id":"remote-pixel","seq":48,"demo_id":"demo_hub","target":"boxing","settings":{"haptics_db":"4"}}
```

- `DEMO_SETTINGS_SET` follows the `HUB_SETTINGS_SET` rules (CONTROL rules, refused with `FAILED/not_allowed` while the
  manage screen is open or a launch is in progress). `settings` holds 1–8 option IDs of the target's descriptor, each with
  one of its `values[].value`; only these options change. A target that is not installed returns `FAILED/not_allowed`, an
  unknown option or value `FAILED/invalid_payload`, with the offending ID in `message`, and nothing is stored.
- On success the Hub sends `ACK`, stores the settings (increasing `revision`) and sends `READY`; a storage failure returns
  `FAILED/launch_failed`. The next launch of that demo uses them.

## Hub start

`HUB_START` starts a Demo Session from steps sent by the controller, like the Hub start extra `steps`
([Demo Session](demo-session.md#hub-を外部から起動してセッションを始める)) but without adb. One demo is a single step.

```json
{"version":1,"type":"HUB_START","controller_id":"remote-pixel","seq":47,"demo_id":"demo_hub","steps":[{"demo_id":"volley","options":{"scene":"match"}}]}
```

- `steps`: 1–32 steps with the `PRESET_SET` rules, validated the same way (`FAILED/not_allowed` for a demo that is not
  installed, `FAILED/invalid_payload` for an unknown option, with the first offending `demo_id` in `message`). The steps
  are not stored; the Hub-wide launch settings apply, and the session finishes on the Hub.
- Otherwise it follows `PRESET_START`: the CONTROL rules, then `ACK`, and `READY` with `current_demo_id` set to the first
  demo once it has taken the foreground, or `FAILED/launch_failed`.

## Authentication of the Hub settings and Hub start

With a shared secret all of them carry `auth`, with the field encoding above:

- `HUB_SETTINGS_GET`: header `HAPBEAT-DEMO-SWITCH/1\nHUB_SETTINGS_GET\n`, fields `version`, `type`, `controller_id`,
  `nonce`, `from`.
- `HUB_SETTINGS`: header `HAPBEAT-DEMO-SWITCH/1\nHUB_SETTINGS\n`, fields `version`, `type`, `controller_id`, `nonce`,
  `revision`, `haptics_ui`, `recenter_ui`, `hand_style`, `narration_volume`, `staff_waiting`, `player`, `group`, `demo_count`, `from`,
  `demos`, then `haptics_delivery` when present.
  The `demos` value is its demos joined with `|`, each `<demo_id>;<visible>;<N>:<title>` where `<visible>` is `1` or `0`
  and `<N>` is the title's UTF-8 byte count (the title may contain any character, so it is length-prefixed). The example
  above signs `demos=29:volley;1;6:Volley|fps;0;3:FPS`.
- `HUB_SETTINGS_SET`: header `HAPBEAT-DEMO-SWITCH/1\nCOMMAND\n`, fields `version`, `type`, `controller_id`, `seq`,
  `demo_id`, `haptics_ui`, `recenter_ui`, `hand_style`, `narration_volume`, `staff_waiting`, `visible_demos`, then
  `haptics_delivery` when present. The `visible_demos` value is the IDs joined with `|` in the order sent (empty for none).
- `HUB_START`: header `HAPBEAT-DEMO-SWITCH/1\nCOMMAND\n`, fields `version`, `type`, `controller_id`, `seq`, `demo_id`,
  `steps` (encoded like `PRESET_SET`).
- `DEMO_SETTINGS_GET`: header `HAPBEAT-DEMO-SWITCH/1\nDEMO_SETTINGS_GET\n`, fields `version`, `type`, `controller_id`,
  `nonce`, `target`.
- `DEMO_SETTINGS`: header `HAPBEAT-DEMO-SWITCH/1\nDEMO_SETTINGS\n`, fields `version`, `type`, `controller_id`, `nonce`,
  `hub_id`, `revision`, `target`, `installed`, `settings`. The `settings` value is its entries sorted by option ID (ordinal) and
  joined with `|`, each `<id>=<value>` (both match the identifier / value patterns, so they contain neither `|` nor `=`);
  the example above signs `settings=21:haptics_db=2|round=55`.
- `DEMO_SETTINGS_SET`: header `HAPBEAT-DEMO-SWITCH/1\nCOMMAND\n`, fields `version`, `type`, `controller_id`, `seq`,
  `demo_id`, `target`, `settings` (encoded like `DEMO_SETTINGS`).
