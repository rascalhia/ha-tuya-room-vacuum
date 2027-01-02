# Protocol notes

Everything here was reverse-engineered on a **KaBuM! Smart 900** (Tuya product `7vx4ulan46paequq`, local protocol 3.3) by watching the robot with [tinytuya](https://github.com/jasonacox/tinytuya) while using the vendor app. Names and accepted values come from the device model in the Tuya cloud (`GET /v2.0/cloud/thing/{device_id}/model`). Other Tuya vacuums that report DPs from 101 upwards and use JSON on DP123/DP127 probably behave the same way. Reports are welcome.

## Local data points

| DP | Type | Meaning | Values seen |
|---|---|---|---|
| 101 | bool | Start (`true`) / stop (`false`) | |
| 102 | bool | Pause | |
| 103 | bool | Return to dock | |
| 104 | string | Mode | `selectroom`, `smart` (whole home), `zone`, `pose`, `curpointing`, `backcharge` |
| 105 | string | Status | `selectroom`, `totaling` (whole home), `tocharge`, `dustcenterworking`, `chargring` (sic), `fullcharge`, `fault`. Also accepted, not seen: `idle`, `pointing`, `areaing`, `sweep`, `mop`, `pause`, `remotectl`, `dormant`, `curpointing` |
| 106 | int | Battery % | |
| 107 | int | Current task time, seconds (resets every task) | |
| 108 | int | Current task area, m² (resets every task) | |
| 109 | string | Suction | `quiet`, `auto` (Standard), `strong` (Power), `max`; also accepts `mop` |
| 110 | string | Water level | `low`, `mid`, `high` (no "off") |
| 112 | bool | Locate: write `true` and the robot speaks | |
| 113 | bool | Do not disturb | |
| 114 | int | Voice volume | 0–10 |
| 115 | string | Reset consumables (not tested) | `resetsidebrush`, `resetmainbrush`, `resetfilter` |
| 116 | int | Total cleaning time, seconds | |
| 117 | int | Total cleaned area, m² | |
| 118 | int | Total number of cleanings | |
| 119 | int | Side brush usage, seconds (lifetime 200 h) | |
| 120 | int | Main brush usage, seconds (lifetime 300 h) | |
| 121 | int | Filter usage, seconds (lifetime 150 h) | |
| 122 | int | Faults, one bit each | `0` |
| 123 | raw | Live cleaning path (base64 JSON, see below) | |
| 127 | raw | Command channel (base64 JSON, see below) | |
| 128 | string | Event / voice prompt code (pulses `0` then the code) | `6` end of cleaning, `20` after emptying |
| 129 | bool | Reset map: **erases the map, do not write it** | |
| 130, 131 | string | Serial number and UUID: do not publish them | |
| 135 | bool | Empty the dustbin (not tested) | |
| 136 | string | Empty the dustbin every N cleanings | `0`–`3` |
| 137 | bool | Suction boost | |
| 138 | bool | Mop attached | |
| 139 | bool | Y-shaped mopping | |
| 141 | bool | Only mop; the app offers it only with the mop attached | |
| 144 | bool | Suction and water level per room | |
| 151 | bool | Resume after recharging (by its name, `break_clean`) | |

A typical room-clean cycle on DP105: `selectroom` → `tocharge` → `dustcenterworking` (dock empties the dustbin) → `chargring` → `fullcharge`.

Notes:

- tinytuya reports an `Unexpected Payload from Device` (error 904) roughly every 30 s. It is harmless and ignored.
- The robot accepts more than one local connection at a time.

## Room cleaning (DP127)

Commands are JSON, base64-encoded, written to DP127. The robot echoes them back on the same DP.

```json
{"dInfo":{"ts":"<epoch ms>","userId":"0"},
 "data":{"cmds":[
   {"data":{"cleanId":[-3],"extraAreas":[],"mapId":<mapId>,"segmentId":[2,6]},"infoType":21023},
   {"data":{"mode":"reAppointClean"},"infoType":21005}],
  "mainCmds":[21005]},
 "infoType":30000,"message":"ok"}
```

- `segmentId` is a list of room IDs (1..N). The robot picks the order.
- `mapId` identifies the saved map. It changes when the home is re-mapped in the app.
- Room names never travel over the LAN (renaming a room in the app produces no local DP).

## Live path (DP123)

```json
{"data":{"pathID":1700000100,"pointCounts":9,"posArray":[[1520,-2410],[1488,-2390]],
 "startPos":1,"totalPoints":10},"infoType":21011,"message":"ok","ts":1700000106}
```

- Coordinates are millimetres in the map frame.
- The path is sent in chunks: `startPos` is the index of the first point of `posArray`; a new `pathID` starts a new path.

## Cloud map files

The robot uploads its map to the Tuya cloud. With the credentials of a Tuya IoT Cloud project, the latest files can be listed with:

```
GET /v1.0/users/sweepers/file/{device_id}/realtime-map
```

The response holds temporary download URLs: `map_type` 0 is the layout (`lay.bin`), `map_type` 1 is the path (`rou.bin`). The cloud keeps serving the last upload even if the robot is offline or blocked from the internet.

### Layout format

Despite the `.bin` name, on this robot the files are **JSON**:

```json
{"data":{
  "width":160, "height":200, "resolution":0.05,
  "x_min":-2.00, "y_min":-6.00,
  "mapId":1234567890,
  "chargeHandlePos":[1500,-2000], "chargeHandlePhi":900,
  "area":[{"active":"forbid","forbidType":"all","vertexs":[[2000,-1500],[3000,-1500],[3000,-2500],[2000,-2500]], "...":"..."}],
  "lz4_len":5120, "base64_len":6828,
  "map":"<base64>"
 },"infoType":20002}
```

- `map` is base64 of an **LZ4 block** of `lz4_len` bytes that decompresses to `width × height` bytes, one per pixel, row by row.
- Pixel values: `1..N` = room ID (the same IDs used in `segmentId`), `0` = wall/obstacle, `127` = unknown/outside, `255` = floor not assigned to a room.
- `resolution` is metres per pixel; `x_min`/`y_min` are the map origin in metres.
- Millimetre coordinates (dock, zones, DP123 path) convert to pixels with:

  ```
  px = (x_mm / 1000 - x_min) / resolution
  py = (y_mm / 1000 - y_min) / resolution
  ```

  and the image must be flipped vertically to match the app.
- `area` holds no-go zones and virtual walls drawn in the app (vertices in millimetres).
- Room names are not in the layout.

The path file (`rou.bin`) uses the same JSON as DP123.
