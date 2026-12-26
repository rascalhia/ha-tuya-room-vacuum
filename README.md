# Tuya Room Vacuum (local)

[![Validate](https://github.com/rascalhia/ha-tuya-room-vacuum/actions/workflows/validate.yml/badge.svg)](https://github.com/rascalhia/ha-tuya-room-vacuum/actions/workflows/validate.yml)
[![HACS Custom](https://img.shields.io/badge/HACS-Custom-41BDF5.svg)](https://hacs.xyz/docs/faq/custom_repositories/)

Local control of Tuya-based robot vacuums in Home Assistant, **including room (segment) cleaning** through the native `vacuum.clean_area` action.

Most Tuya integrations expose only start/stop/dock for these robots. Room cleaning travels through a JSON command channel (DP127) that this integration speaks directly over the LAN.

> 🇧🇷 Versão em português [mais abaixo](#português).

## Features

- Local push over the Tuya LAN protocol (via [tinytuya](https://github.com/jasonacox/tinytuya)); the cloud is optional and only used to download the map
- **Clean by area**: map robot rooms to Home Assistant areas and call `vacuum.clean_area`
- One **"Clean &lt;room&gt;" button** per room, handy for dashboards
- Detailed status: cleaning rooms, returning, emptying dustbin, charging, fully charged, error
- Battery, current task time/area, lifetime totals (area, time, count)
- Consumables (side brush, main brush, filter) in %, matching the vendor app
- **Map camera**: the vendor map (rooms coloured, names, dock, no-go zones) with the live path and position drawn from the local path DP; works with the [vacuum-card](https://github.com/denysdovhan/vacuum-card) `map` option
- Automatic map ID tracking; a repair issue is raised if the robot's rooms change and the map is downloaded again
- **Last cleaned** timestamp sensor per room, for automations such as "clean the rooms that waited longest"
- Diagnostics download (secrets and the map image removed) to report problems
- Extra commands for experimenting: `set_dp` and `clean_rooms`

## Screenshots

Screenshots from the Home Assistant mobile app (Portuguese UI). The map shown is a synthetic example rendered by the integration's own renderer ([scripts/make_example_map.py](scripts/make_example_map.py)), not a real home.

| vacuum-card with the map camera | Map segments to areas | Clean areas |
|---|---|---|
| <img src="docs/images/vacuum_card.png" width="260"> | <img src="docs/images/segment_mapping.png" width="260"> | <img src="docs/images/clean_area.png" width="260"> |

| Device page | Options (rooms and map) | Vacuum details |
|---|---|---|
| <img src="docs/images/device_page.png" width="200"> | <img src="docs/images/options.png" width="260"> | <img src="docs/images/more_info.png" width="260"> |

<details>
<summary>Example map rendered by the map camera</summary>

<img src="docs/images/example_map.png" width="400">

</details>

## Before and after

The same robot (KaBuM! Smart 900) and the same [vacuum-card](https://github.com/denysdovhan/vacuum-card), first with a Tuya **cloud** integration (Xtend Tuya), then with this integration. The map on the right is the synthetic example, not a real home.

| Before: Tuya cloud integration | After: Tuya Room Vacuum (local) |
|---|---|
| <img src="docs/images/before_cloud.png" width="320"> | <img src="docs/images/after_local.png" width="320"> |

| | Before (as configured above) | After |
|---|---|---|
| Connection | Tuya cloud | Local (LAN); cloud optional, only to download the map |
| Works with the robot blocked from the internet | ❌ | ✅ |
| Status | Generic (docked, cleaning…) | Detailed (cleaning rooms, returning, emptying dustbin, charging, fully charged, error) |
| Map | — | Rooms, names, dock, no-go zones, live path and position |
| Room cleaning | ❌ (vendor app only) | One shortcut per room + `vacuum.clean_area` with Home Assistant areas |
| Consumables | — | Filter, side brush, main brush (% like the app) |
| Cleaning stats | — | Current task area/time, lifetime totals, last cleaned per room |

"—" means not available in the "before" setup shown here; other cloud integrations may expose some of it.

<details>
<summary>Card configuration (before)</summary>

```yaml
type: custom:vacuum-card
entity: vacuum.robot_vacuum_cloud
show_toolbar: true
show_name: false
```

</details>

<details>
<summary>Card configuration (after)</summary>

Entity IDs depend on your vacuum's name and area; these use a vacuum named "Robot vacuum".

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

The vacuum-card also shows a **locate** button, which this integration does not support (no local DP found). Pressing it shows an error.

</details>

## Compatibility

| Device | Status |
|---|---|
| KaBuM! Smart 900 (Tuya product `7vx4ulan46paequq`) | ✅ Tested |
| Other Tuya vacuums whose DPs start at 101 and use the JSON command channel on DP127 | ⚠️ Likely, please report |

The robot must be reachable on your LAN and you need its **local key**. Home Assistant **2026.3** or newer is required.

### Scope and support

This integration is maintained in spare time and **only the KaBuM! Smart 900 is tested**. Other models are supported as far as users can test them and share data:

- If your vacuum is not listed, open a **New device** issue with the model, the Tuya product ID, the protocol version and the **diagnostics** file. A DP capture (see [docs/PROTOCOL.md](docs/PROTOCOL.md)) helps a lot.
- Bug reports need the diagnostics file (device page → ⋮ → **Download diagnostics**). Issues without it may be closed.
- Pull requests are welcome, especially support for other models.

## Installation

### HACS (custom repository)

1. HACS → ⋮ → **Custom repositories** → add `https://github.com/rascalhia/ha-tuya-room-vacuum` as **Integration**.
2. Install **Tuya Room Vacuum (local)** and restart Home Assistant.

### Manual

Copy `custom_components/tuya_room_vacuum` into your `/config/custom_components/` folder and restart.

## Getting the local key

Use the [tinytuya wizard](https://github.com/jasonacox/tinytuya#setup-wizard---getting-local-keys) with the credentials (Access ID / Secret) of a Tuya IoT Cloud project linked to your app account:

```bash
pip install tinytuya
python -m tinytuya wizard
```

`devices.json` will contain the device ID and local key. `python -m tinytuya scan` shows the IP and protocol version (e.g. 3.3).

## Configuration

**Settings → Devices & services → Add integration → Tuya Room Vacuum (local)**

| Field | Notes |
|---|---|
| IP address, Device ID, Local key, Protocol version | From the steps above |
| Map ID | Optional. Detected automatically the next time a room clean is started from the vendor app |
| Room names | One per line, `id=name` (e.g. `1=Bathroom`). Creates the room buttons |

If another integration keeps a local connection to the same robot, disable it there first.

### Map (optional)

The map is drawn by the robot and uploaded to the Tuya cloud. To show it, open the integration **options** and fill in the **Tuya cloud Access ID / Secret / region** (the same credentials used by the tinytuya wizard). The integration then:

- downloads the layout once, caches it on disk and only downloads it again when the robot reports a new map ID (or when you press **Refresh map**);
- creates `camera.<name>_map` with the rooms, names, dock and no-go zones;
- draws the live path and position from the **local** DP123, so the map stays live even with the robot blocked from the internet.

Example with the vacuum-card:

```yaml
type: custom:vacuum-card
entity: vacuum.robot_vacuum
map: camera.robot_vacuum_map
map_refresh: 3
```

Robots that upload the layout in the binary format are not supported yet (the options show an error); please open an issue with the file.

### Finding room IDs

Rooms are numbered `1..N` (N is reported by the robot). The quickest way to learn which is which: add names such as `1=Room 1`, press each button and watch where the robot goes. Then rename them in the integration options.

### Last cleaned sensors

Each room gets a `Last cleaned: <room>` timestamp sensor, stored across restarts. A room is updated only when a cleaning task **finishes normally** (the robot sends its "cleaning finished" event); tasks that are stopped, sent home or end in an error do not count.

- Room cleaning (buttons, `vacuum.clean_area`, `clean_rooms`, or rooms chosen in the vendor app): the rooms in the command.
- Whole-home cleaning: with the map configured, the rooms whose floor the path actually covered (driving through a room to reach another does not count). Without the map, whole-home cleaning does not update the sensors.

### Clean by area

Open the vacuum entity → ⚙️ → **Map vacuum segments to areas**, then:

```yaml
action: vacuum.clean_area
target:
  entity_id: vacuum.robot_vacuum
data:
  cleaning_area_id:
    - kitchen
    - living_room
```

### Extra commands

```yaml
# Clean robot rooms by ID, bypassing areas
action: vacuum.send_command
target:
  entity_id: vacuum.robot_vacuum
data:
  command: clean_rooms
  params:
    rooms: [2, 6]
```

```yaml
# Set any DP (for experimenting / reverse engineering)
action: vacuum.send_command
target:
  entity_id: vacuum.robot_vacuum
data:
  command: set_dp
  params:
    dp: 109
    value: max
```

## Protocol

The data points, the DP127 command format and the cloud map format are documented in [docs/PROTOCOL.md](docs/PROTOCOL.md).

## How this differs from other Tuya vacuum projects

| | Tuya Room Vacuum (this) | [Tuya Vacuum Maps](https://github.com/jaidenlabelle/tuya-vacuum-maps) | Official Tuya / LocalTuya |
|---|---|---|---|
| Control | Local (LAN) | None (map only) | Cloud / local |
| Room cleaning | ✅ `vacuum.clean_area`, buttons | ❌ | ❌ on the tested robot |
| Map | Cloud layout downloaded on demand + live position from the local path DP | Cloud, polled | ❌ |
| JSON map format (`lay.bin` starting with `{`) | ✅ | ❌ Binary layout versions only (fails with `Map layout version 123 is not supported`) | n/a |
| Works with the robot blocked from the internet | ✅ (map: last uploaded layout) | Map stops updating | Cloud: ❌ |

Tuya Vacuum Maps (through the `tuya-vacuum` library) decodes the **binary** layout format used by many Tuya robots. Some robots, like the KaBuM! Smart 900, upload the layout as **JSON** instead (`123` is the byte value of `{`), which that parser rejects. This integration reads the JSON layout, where every pixel already carries the room ID, so rooms can be coloured and matched to the same IDs used for room cleaning.

## Known limitations

- Locate is not supported (no local DP found).
- Suction and water level are read-only for now.
- Room names are not exposed locally nor in the map files; they are configured in the integration instead.
- The tested robot can stop reporting its status while blocked from the internet: it still accepts commands, but answers status queries with `data unvalid`. It worked blocked for days before this happened, and allowing internet access brought it back; what triggers it is not known yet. The integration raises a repair while this lasts.
- Re-mapping the home in the vendor app changes the map ID and room IDs; the integration raises a repair to remap areas.

## Disclaimer

Map labels use a subset of DejaVu Sans Bold (see `custom_components/tuya_room_vacuum/fonts/LICENSE-DejaVu.txt`).

This project is not affiliated with, endorsed by or connected to Tuya or KaBuM!. All product names and trademarks belong to their owners. Use at your own risk.

---

## Português

Controle local (sem nuvem) de robôs aspiradores Tuya no Home Assistant, **com limpeza por cômodo** pela ação nativa `vacuum.clean_area`.

**Instalação:** HACS → ⋮ → Repositórios personalizados → `https://github.com/rascalhia/ha-tuya-room-vacuum` (Integração). Ou copie `custom_components/tuya_room_vacuum` para `/config/custom_components/` e reinicie.

**Local key:** rode `python -m tinytuya wizard` com as credenciais (Access ID / Secret) de um projeto na Tuya IoT Cloud vinculado à sua conta do app. O `python -m tinytuya scan` mostra o IP e a versão do protocolo.

**Configuração:** Configurações → Dispositivos e serviços → Adicionar integração → Tuya Room Vacuum (local). Informe IP, Device ID, local key e versão do protocolo. O mapId é detectado sozinho na próxima limpeza por cômodo feita pelo app. Os nomes dos cômodos vão no formato `id=nome`, um por linha.

**Protocolo e formato do mapa:** veja [docs/PROTOCOL.md](docs/PROTOCOL.md). Diferente do Tuya Vacuum Maps, que só lê o mapa no formato binário e não controla o robô, esta integração controla o robô localmente, faz limpeza por cômodo e lê o mapa em JSON (o erro `Map layout version 123` daquela integração indica esse formato).

**Mapa (opcional):** nas opções da integração, preencha o Access ID, o Access Secret e a região da nuvem Tuya (as mesmas credenciais do wizard do tinytuya). O mapa é baixado uma vez e guardado; a posição e o trajeto ao vivo vêm do DP123 local, então funciona com o robô bloqueado na internet. A entidade `camera.<nome>_map` serve no `map:` do vacuum-card.

**Robô bloqueado na internet:** o robô testado funcionou bloqueado por dias, mas depois parou de informar o status (respondia `data unvalid`), embora ainda aceitasse comandos. Liberar a internet resolveu; o gatilho ainda não é conhecido. A integração mostra um aviso em Reparos enquanto isso durar.

**Antes e depois:** a seção [Before and after](#before-and-after) compara o mesmo robô e o mesmo vacuum-card com uma integração Tuya na nuvem (Xtend Tuya) e com esta integração, com a configuração dos dois cards.

**Prints:** veja a seção [Screenshots](#screenshots), feita no app em português. O mapa nos prints é um exemplo sintético, não uma casa real.

**Última limpeza:** cada cômodo ganha um sensor de data/hora da última limpeza, guardado entre reinícios. Só conta tarefa que termina normalmente; na limpeza da casa toda, com o mapa configurado, valem os cômodos que o trajeto realmente cobriu.

**Suporte:** só o KaBuM! Smart 900 é testado. Para outros modelos ou erros, abra uma issue com o arquivo de diagnóstico (página do dispositivo → ⋮ → Baixar diagnósticos).

**Limpeza por área:** na entidade do aspirador → ⚙️ → **Mapear segmentos do aspirador para áreas**, depois use `vacuum.clean_area` com as suas áreas.

Testado no **KaBuM! Smart 900**. Outros robôs Tuya com DPs a partir de 101 e canal de comandos JSON no DP127 provavelmente funcionam; abra uma issue contando o resultado.
