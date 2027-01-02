# Tuya Room Vacuum (local)

[![Validate](https://github.com/rascalhia/ha-tuya-room-vacuum/actions/workflows/validate.yml/badge.svg)](https://github.com/rascalhia/ha-tuya-room-vacuum/actions/workflows/validate.yml)
[![Release](https://img.shields.io/github/v/release/rascalhia/ha-tuya-room-vacuum)](https://github.com/rascalhia/ha-tuya-room-vacuum/releases)
[![HACS Custom](https://img.shields.io/badge/HACS-Custom-41BDF5.svg)](https://hacs.xyz/docs/faq/custom_repositories/)
[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)

🇧🇷 [Leia em português](README.pt-BR.md)

Clean **room by room** with your Tuya-based robot vacuum from Home Assistant, over your local network.

Most Tuya integrations only offer start, stop and dock for these robots, and choosing rooms means opening the vendor app. This integration sends the room command straight to the robot, and works with Home Assistant areas through `vacuum.clean_area`.

<p>
<img src="docs/images/after_local.png" width="260" alt="Vacuum card with map, consumables and room shortcuts">
<img src="docs/images/clean_area.png" width="240" alt="Choosing the areas to clean in Home Assistant">
</p>

<sub>Screenshots use the Portuguese interface and a drawn example map, with straight walls and full rooms. Your robot's map will have uneven outlines and gaps where furniture stands: [see why](#reading-the-map).</sub>

**Contents:** [Features](#features) · [Compatibility](#compatibility) · [Installation](#installation) · [Setup](#setup) · [Usage](#usage) · [Entities](#entities) · [Blocking the internet](#blocking-the-robots-internet-access) · [Troubleshooting](#troubleshooting) · [Known limitations](#known-limitations) · [Comparison](#comparison) · [Contributing](#contributing)

## Features

- **Room cleaning** by Home Assistant area, or with one button per room
- **Live map** (optional) with coloured rooms, no-go zones, dock, path and robot position
- **Last cleaned** date per room, for automations
- **Suction, water level and mop-only** control
- **Detailed status**: cleaning rooms, returning, emptying dustbin, charging, error…
- Battery, current task and lifetime totals, and remaining life of brushes and filter
- **Local control**: the Tuya cloud is optional and only used to download the map

## Compatibility

| Device | Status |
|---|---|
| KaBuM! Smart 900 (Tuya product `7vx4ulan46paequq`) | ✅ Tested |
| Other Tuya vacuums with data points starting at 101 and JSON commands on DP127 | ⚠️ May work, please report |

You need:

- Home Assistant **2026.3** or newer
- the robot on the same network as Home Assistant, preferably with a fixed IP address
- the robot's **device ID** and **local key** ([how to get them](#1-get-the-local-key))

Not sure about your model? See [Contributing](#contributing).

## Installation

**Home Assistant 2026.11 or newer: Marketplace (recommended)**

1. Go to **Settings → Marketplace** and select **Add from link**.
2. Enter `https://github.com/rascalhia/ha-tuya-room-vacuum` and select **Add**. If asked for the type, choose **Integration**. Home Assistant may ask you to connect a GitHub account.
3. Open **Tuya Room Vacuum (local)** and select **Install**.

If you installed it with HACS before, it moved to the Marketplace by itself.

**Home Assistant 2026.3 to 2026.10: HACS**

[![Open this repository in HACS](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=rascalhia&repository=ha-tuya-room-vacuum&category=integration)

1. Use the button above, or in HACS open ⋮ → **Custom repositories** and add `https://github.com/rascalhia/ha-tuya-room-vacuum` as **Integration**.
2. Download **Tuya Room Vacuum (local)** and restart Home Assistant.

**Manual:** copy `custom_components/tuya_room_vacuum` into `/config/custom_components/` and restart.

## Setup

### 1. Get the local key

The local key is the password for talking to the robot on your network. You need a free project on the [Tuya IoT Platform](https://iot.tuya.com/), linked to the app account where the robot is registered; the [tinytuya guide](https://github.com/jasonacox/tinytuya#setup-wizard---getting-local-keys) shows how to create it. Then, on any computer in the same network:

```bash
pip install tinytuya
python -m tinytuya wizard   # asks for the project's Access ID and Secret
python -m tinytuya scan     # shows each device's IP and protocol version
```

The device ID and local key are saved in `devices.json`. Treat that file as a password.

### 2. Add the integration

[![Add the integration](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start/?domain=tuya_room_vacuum)

Or go to **Settings → Devices & services → Add integration → Tuya Room Vacuum (local)**. If another integration connects to this robot locally, disable it there first.

| Field | What to enter |
|---|---|
| IP address, Device ID, Local key, Protocol version | From step 1 |
| Map ID | Leave empty; step 3 or 4 fills it in |
| Model | Optional, shown on the device page |
| Room names | Can wait until step 5 |

At this point start, pause, stop and return to dock already work.

### 3. Detect the map ID

Room cleaning needs the ID of the robot's map. With the integration running and the robot online, **start a room clean from the vendor app once**. The integration sees the command and stores the ID.

If you are going to turn on the map in step 4, you can skip this one: the ID comes with the map (version 0.6.3 or newer).

Without the ID, the room buttons fail with "Unknown mapId".

### 4. Turn on the map (optional)

This step shows the map in Home Assistant and fills in the map ID if it is empty. Without it, the **Map** camera stays unavailable. The robot stores its map in the Tuya cloud, and the integration downloads it from there with the same project as step 1.

1. In the vendor app, check that the map of your home is complete and divided into rooms.
2. On the [Tuya IoT Platform](https://iot.tuya.com/), open your project and copy the **Access ID** and **Access Secret**. Also check the project's **data center** and that the **IoT Core** service is active.
3. In Home Assistant, go to **Settings → Devices & services → Tuya Room Vacuum (local)** and open the **options** (⚙️).
4. Fill in the **Access ID**, the **Access Secret** and the **region**, which is the project's data center:

   | Region | Data center |
   |---|---|
   | `us` | Western America |
   | `us-e` | Eastern America |
   | `eu` | Central Europe |
   | `eu-w` | Western Europe |
   | `in` | India |
   | `sg` | Singapore |
   | `cn` | China |

5. Press **Submit**. The integration tests the download right away: if something is wrong, the form shows the error and does not save.
6. Open the **Map** camera on the device page. The rooms should appear in colour, with a name or number.
7. To see the map on a dashboard, use the camera in the `map` field of the [card](#dashboard-card).

The map is kept in Home Assistant. It is downloaded again only when the robot reports a new map or when you press **Refresh map**. The path and position are read locally from the robot.

#### Reading the map

The map is not a floor plan: it is what the robot managed to record of the floor. The integration shows that data as it comes, without straightening walls or filling gaps. It is normal for it to look like this:

<img src="docs/images/realistic_map.png" width="300" alt="Example map with uneven outlines and gaps where furniture stands">

<sub>Example generated for this documentation (labels in Portuguese), not a real home.</sub>

| On the map | What it is |
|---|---|
| Coloured areas | Recorded floor, one colour per room |
| Empty (shows the card background: white in the light theme) | Places the robot did not record, such as under low furniture or outside the home |
| Dark grey | Wall or obstacle, such as chair legs |
| Light grey | Floor that does not belong to any room |
| Red outline | No-go zone created in the app |
| White line | Cleaning path |
| Green / blue circle | Dock / robot |

Gaps do not affect room cleaning, which uses the room number and not the drawing.

#### Improving the map

1. **Clear the floor.** Open the doors, move chairs and loose objects away and run a whole-home cleaning. Places the robot cannot reach, such as under a low sofa, stay empty.
2. **Adjust the rooms in the vendor app**, if it lets you merge, split or add no-go zones. The integration does not edit the map.
3. **Press Refresh map** in Home Assistant, with the robot online. Changes that keep the same map ID are not downloaded automatically.

Mapping the home from scratch is the last resort: it changes the map ID and the room numbers. If you do it, repeat [step 3](#3-detect-the-map-id) and review steps 5 and 6.

### 5. Name the rooms

The robot identifies rooms by number and does not share the names you gave them in the app. In the integration's **options**, enter one room per line:

```text
1=Bathroom
2=Living room
3=Kitchen
```

To find out which number is which:

- **With the map:** open the map camera. Rooms without a name appear as "Room 1", "Room 2"…
- **Without the map:** enter temporary names (`1=Room 1`), press each button and see where the robot goes.

### 6. Link rooms to areas

To clean by Home Assistant area, open the vacuum entity → ⚙️ → **Map vacuum segments to areas** and choose the area of each room.

<details>
<summary>Screenshots of the setup</summary>

| Options | Rooms to areas | Device page |
|---|---|---|
| <img src="docs/images/options.png" width="240" alt="Integration options"> | <img src="docs/images/segment_mapping.png" width="240" alt="Mapping rooms to areas"> | <img src="docs/images/device_page.png" width="170" alt="Device page"> |

</details>

## Usage

The examples use a vacuum named "Robot vacuum". Your entity IDs depend on its name, area and language.

### Clean areas

```yaml
action: vacuum.clean_area
target:
  entity_id: vacuum.robot_vacuum
data:
  cleaning_area_id:
    - kitchen
    - living_room
```

### Automation examples

<details>
<summary>Clean the kitchen when everyone leaves, if it was not cleaned in the last 2 days</summary>

```yaml
alias: Clean the kitchen when everyone leaves
triggers:
  - trigger: state
    entity_id: zone.home
    to: "0"
conditions:
  - condition: state
    entity_id: vacuum.robot_vacuum
    state: docked
  - condition: template
    value_template: >
      {{ states('sensor.robot_vacuum_last_cleaned_kitchen') | as_timestamp(0)
         < (now() - timedelta(days=2)) | as_timestamp }}
actions:
  - action: vacuum.clean_area
    target:
      entity_id: vacuum.robot_vacuum
    data:
      cleaning_area_id:
        - kitchen
mode: single
```

A room that was never cleaned also counts as due.

</details>

<details>
<summary>Notify when the robot stops with an error</summary>

```yaml
alias: Robot vacuum error
triggers:
  - trigger: state
    entity_id: vacuum.robot_vacuum
    to: error
actions:
  - action: persistent_notification.create
    data:
      title: Robot vacuum
      message: The robot stopped with an error and needs help.
mode: single
```

</details>

### Dashboard card

The integration works with the [vacuum-card](https://github.com/denysdovhan/vacuum-card), including the live map and the charging and room cleaning status.

<details>
<summary>Full card configuration</summary>

```yaml
type: custom:vacuum-card
entity: vacuum.robot_vacuum
battery_entity: sensor.robot_vacuum_battery
map: camera.robot_vacuum_map
map_refresh: 5
show_toolbar: true
show_name: false
compact_view: false
stats:
  default:
    - entity_id: sensor.robot_vacuum_filter
      unit: "%"
      subtitle: Filter
    - entity_id: sensor.robot_vacuum_side_brush
      unit: "%"
      subtitle: Side brush
    - entity_id: sensor.robot_vacuum_main_brush
      unit: "%"
      subtitle: Main brush
  cleaning:
    - entity_id: sensor.robot_vacuum_cleaned_area
      unit: m²
      subtitle: Area
    - entity_id: sensor.robot_vacuum_cleaning_time
      unit: min
      subtitle: Time
shortcuts:
  - name: Living room
    service: button.press
    target:
      entity_id: button.robot_vacuum_clean_living_room
    icon: mdi:sofa
  - name: Kitchen
    service: button.press
    target:
      entity_id: button.robot_vacuum_clean_kitchen
    icon: mdi:silverware-fork-knife
  - name: Office
    service: button.press
    target:
      entity_id: button.robot_vacuum_clean_office
    icon: mdi:desk
  - name: Bedroom
    service: button.press
    target:
      entity_id: button.robot_vacuum_clean_bedroom
    icon: mdi:bed-king-outline
  - name: Bathroom
    service: button.press
    target:
      entity_id: button.robot_vacuum_clean_bathroom
    icon: mdi:shower
```

</details>

### Extra commands

<details>
<summary>Clean by room number, or write a data point directly</summary>

`clean_rooms` cleans rooms by the robot's number, without areas:

```yaml
action: vacuum.send_command
target:
  entity_id: vacuum.robot_vacuum
data:
  command: clean_rooms
  params:
    rooms: [2, 6]
```

`set_dp` writes any data point. It is meant for experiments: there is no validation, so only use values you know.

```yaml
action: vacuum.send_command
target:
  entity_id: vacuum.robot_vacuum
data:
  command: set_dp
  params:
    dp: 109
    value: max
```

</details>

## Entities

| Entity | What it shows or does |
|---|---|
| Vacuum | Start, pause, stop, return to dock, locate, suction and clean by area |
| Clean *room* (button) | Cleans only that room |
| Refresh map (button) | Downloads the map again; needs the cloud credentials |
| Map (camera) | Rooms, no-go zones, dock, path and position; needs the downloaded map |
| Status, Battery | Detailed state and charge |
| Cleaned area, Cleaning time | Current task; both restart at zero on every task |
| Total cleaned area, Total cleaning time, Total cleanings | Lifetime totals |
| Last cleaned: *room* | When the room was last cleaned |
| Side brush, Main brush, Filter | Remaining life in %, based on 200, 300 and 150 hours |
| Suction, Water level (selects) | Change the suction (Quiet, Standard, Power, Max) and the water level (Low, Medium, High). Sensors with the same names show the raw value |
| Only mop (switch) | Mops without vacuuming, in whole-home and room cleaning; available only with the mop attached |
| Mop attached | Whether the mop is on the robot |
| Error code, Last event | Raw codes from the robot, for diagnostics |

### How "Last cleaned" is updated

Only a cleaning that **finishes normally** counts. If it is stopped, sent back to the dock or ends in an error, nothing changes.

- **Room cleaning**, from Home Assistant or the vendor app: updates the rooms that were requested.
- **Whole-home cleaning:** updates the rooms the robot covered by at least half, so just passing through does not count. This needs the map; without it, whole-home cleaning does not update these sensors.

## Blocking the robot's internet access

The integration talks to the robot only on your network, but **the tested robot needs to reach the Tuya cloud from time to time to keep its status up to date**. Blocked for a long time, it still accepts commands, but reports its status in one of two wrong ways:

- **Frozen:** it keeps answering with old values, such as "docked" while it is cleaning. The integration cannot detect this yet.
- **Refused:** it answers `data unvalid` and the entities become unknown. The integration raises a repair in Home Assistant.

It worked fully blocked for 10 days before the first failure, and the second one was noticed about 14 hours after blocking it again. Both times, allowing internet access brought the status back; restarting the robot, tried once while it was blocked, did not.

**What to allow:** with only these two open and everything else blocked, the tested robot has kept its status up to date for 5 days so far:

| From the robot to | Why |
|---|---|
| Your router: ping (ICMP) | Without it, the robot did not even try to reach the cloud |
| Any address: TCP port **8883** | Connection to the Tuya cloud; the address changes, so allow the port |

This keeps the status working, but it **does not isolate the robot from the cloud**: through port 8883 the robot reports its data, including the cleaning path, and the vendor app can still control it.

Finish the [setup](#setup) before blocking the robot, because detecting the map ID may need the vendor app.

## Troubleshooting

| Problem | What to do |
|---|---|
| "Could not connect to the vacuum" | Check the IP address and that no firewall rule separates Home Assistant from the robot. Try the protocol version shown by `python -m tinytuya scan`. |
| "Wrong local key or protocol version" | Run the wizard again: pairing the robot again in the app changes the local key. |
| "Unknown mapId" when cleaning a room | Do [step 3](#3-detect-the-map-id) or [step 4](#4-turn-on-the-map-optional). |
| The **Map** camera is unavailable, or there is no **Refresh map** button | Do [step 4](#4-turn-on-the-map-optional). |
| Could not download the map | Check the region, the credentials and that the **IoT Core** service of your Tuya project is active, as it can expire. |
| The robot accepts commands, but the status is unknown or does not change | See [Blocking the robot's internet access](#blocking-the-robots-internet-access). |
| The map has gaps or uneven outlines | This is normal: see [Reading the map](#reading-the-map) and [Improving the map](#improving-the-map). |
| The map does not show a change made in the app | Press **Refresh map**, with the robot online. |
| The vacuum-card shows the wrong variant of your language, such as European Portuguese | In your Home Assistant user profile, choose the language again and reload the page. If no language was ever chosen, the card guesses it from the browser. |
| A repair asks to map the areas again | The rooms changed in the app. Review the [names](#5-name-the-rooms) and the [areas](#6-link-rooms-to-areas). |

Still stuck? [Open an issue](https://github.com/rascalhia/ha-tuya-room-vacuum/issues/new/choose) with the diagnostics file: device page → ⋮ → **Download diagnostics**. The local key, cloud credentials, IP address, device ID, map image and ID, room names and possible serial numbers are removed from it. If you made the file with version 0.6.1 or older, update and download it again before sharing.

## Known limitations

- **Vacuuming without mopping** needs the mop removed: the robot has no option to turn the water off.
- Maps in Tuya's **binary** format are not supported, only JSON.
- The robot can **freeze or stop reporting its status** while blocked from the internet ([details](#blocking-the-robots-internet-access)).
- **Mapping the home again** in the app changes the room numbers, so names and areas must be reviewed.

## Comparison

### Before and after

The same robot and the same card, with a Tuya cloud integration (Xtend Tuya) and with this one.

| Before: Tuya cloud integration | After: Tuya Room Vacuum (local) |
|---|---|
| <img src="docs/images/before_cloud.png" width="320" alt="Card with the cloud integration"> | <img src="docs/images/after_local.png" width="320" alt="Card with this integration"> |

| | Before (as configured above) | After |
|---|---|---|
| Connection | Tuya cloud | Local; cloud only to download the map |
| Room cleaning | ❌ Vendor app only | ✅ By area or with one button per room |
| Status | Generic (docked, cleaning…) | Detailed (returning, emptying dustbin, charging…) |
| Map | — | Rooms, dock, no-go zones, live path and position |
| Consumables | — | Filter, side brush and main brush |
| Cleaning stats | — | Current task, lifetime totals, last cleaned per room |

"—" means not available in the "before" setup shown here; other cloud integrations may offer some of it.

<details>
<summary>Card configuration used in "before"</summary>

```yaml
type: custom:vacuum-card
entity: vacuum.robot_vacuum_cloud
show_toolbar: true
show_name: false
```

</details>

### Other Tuya projects

| | This integration | [Tuya Vacuum Maps](https://github.com/jaidenlabelle/tuya-vacuum-maps) | Official Tuya / LocalTuya |
|---|---|---|---|
| Control | Local | None (map only) | Cloud / local |
| Room cleaning | ✅ | ❌ | ❌ on the tested robot |
| Map | Downloaded once, live position read locally | Read from the cloud | ❌ |
| Map format | JSON | Binary | n/a |

If Tuya Vacuum Maps fails with `Map layout version 123 is not supported`, your robot uses the JSON format, which this integration reads. The details are in the [protocol notes](docs/PROTOCOL.md).

## Contributing

This project is maintained in spare time, and **only the KaBuM! Smart 900 is tested**. Support for other models depends on people who own them:

- **Another model:** open a [New device](https://github.com/rascalhia/ha-tuya-room-vacuum/issues/new/choose) issue with the model, Tuya product ID, protocol version and diagnostics file. Reports that it works are welcome too.
- **Bugs:** include the diagnostics file. Issues without it may be closed.
- **Code:** pull requests are welcome. The data points, the room command and the map format are documented in [docs/PROTOCOL.md](docs/PROTOCOL.md).

## License and credits

Released under the [MIT license](LICENSE). Local communication uses [tinytuya](https://github.com/jasonacox/tinytuya). Map labels use a subset of DejaVu Sans Bold ([font license](custom_components/tuya_room_vacuum/fonts/LICENSE-DejaVu.txt)).

This project is not affiliated with, endorsed by or connected to Tuya or KaBuM!. All product names and trademarks belong to their owners. Use at your own risk.
