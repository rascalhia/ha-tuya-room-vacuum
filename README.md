# Tuya Room Vacuum (local)

[![Validate](https://github.com/rascalhia/ha-tuya-room-vacuum/actions/workflows/validate.yml/badge.svg)](https://github.com/rascalhia/ha-tuya-room-vacuum/actions/workflows/validate.yml)
[![HACS Custom](https://img.shields.io/badge/HACS-Custom-41BDF5.svg)](https://hacs.xyz/docs/faq/custom_repositories/)

Local, cloud-free control of Tuya-based robot vacuums in Home Assistant, **including room (segment) cleaning** through the native `vacuum.clean_area` action.

Most Tuya integrations expose only start/stop/dock for these robots. Room cleaning travels through a JSON command channel (DP127) that this integration speaks directly over the LAN.

> 🇧🇷 Versão em português [mais abaixo](#português).

## Features

- Local push over the Tuya LAN protocol (via [tinytuya](https://github.com/jasonacox/tinytuya)), no cloud needed after setup
- **Clean by area**: map robot rooms to Home Assistant areas and call `vacuum.clean_area`
- One **"Clean &lt;room&gt;" button** per room, handy for dashboards
- Detailed status: cleaning rooms, returning, emptying dustbin, charging, fully charged, error
- Battery, current task time/area, lifetime totals (area, time, count)
- Consumables (side brush, main brush, filter) in %, matching the vendor app
- Automatic map ID tracking; a repair issue is raised if the robot's rooms change
- Extra commands for experimenting: `set_dp` and `clean_rooms`

## Compatibility

| Device | Status |
|---|---|
| KaBuM! Smart 900 (Tuya product `7vx4ulan46paequq`) | ✅ Tested |
| Other Tuya vacuums whose DPs start at 101 and use the JSON command channel on DP127 | ⚠️ Likely, please report |

The robot must be reachable on your LAN and you need its **local key**. Home Assistant **2026.3** or newer is required.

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

### Finding room IDs

Rooms are numbered `1..N` (N is reported by the robot). The quickest way to learn which is which: add names such as `1=Room 1`, press each button and watch where the robot goes. Then rename them in the integration options.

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
| Map | Planned for v0.5.0: cloud layout downloaded on demand, live position drawn from the local path DP | Cloud, polled | ❌ |
| JSON map format (`lay.bin` starting with `{`) | ✅ Decoding documented, rendering in v0.5.0 | ❌ Binary layout versions only (fails with `Map layout version 123 is not supported`) | n/a |
| Works with the robot blocked from the internet | ✅ (map: last uploaded layout) | Map stops updating | Cloud: ❌ |

Tuya Vacuum Maps (through the `tuya-vacuum` library) decodes the **binary** layout format used by many Tuya robots. Some robots, like the KaBuM! Smart 900, upload the layout as **JSON** instead (`123` is the byte value of `{`), which that parser rejects. This integration reads the JSON layout, where every pixel already carries the room ID, so rooms can be coloured and matched to the same IDs used for room cleaning.

## Known limitations

- Locate is not supported (no local DP found).
- Suction and water level are read-only for now.
- Room names are not exposed locally nor in the map files; they are configured in the integration instead.
- Re-mapping the home in the vendor app changes the map ID and room IDs; the integration raises a repair to remap areas.

## Disclaimer

This project is not affiliated with, endorsed by or connected to Tuya or KaBuM!. All product names and trademarks belong to their owners. Use at your own risk.

---

## Português

Controle local (sem nuvem) de robôs aspiradores Tuya no Home Assistant, **com limpeza por cômodo** pela ação nativa `vacuum.clean_area`.

**Instalação:** HACS → ⋮ → Repositórios personalizados → `https://github.com/rascalhia/ha-tuya-room-vacuum` (Integração). Ou copie `custom_components/tuya_room_vacuum` para `/config/custom_components/` e reinicie.

**Local key:** rode `python -m tinytuya wizard` com as credenciais (Access ID / Secret) de um projeto na Tuya IoT Cloud vinculado à sua conta do app. O `python -m tinytuya scan` mostra o IP e a versão do protocolo.

**Configuração:** Configurações → Dispositivos e serviços → Adicionar integração → Tuya Room Vacuum (local). Informe IP, Device ID, local key e versão do protocolo. O mapId é detectado sozinho na próxima limpeza por cômodo feita pelo app. Os nomes dos cômodos vão no formato `id=nome`, um por linha.

**Protocolo e formato do mapa:** veja [docs/PROTOCOL.md](docs/PROTOCOL.md). Diferente do Tuya Vacuum Maps, que só lê o mapa no formato binário e não controla o robô, esta integração controla o robô localmente, faz limpeza por cômodo e lê o mapa em JSON (o erro `Map layout version 123` daquela integração indica esse formato).

**Limpeza por área:** na entidade do aspirador → ⚙️ → **Mapear segmentos do aspirador para áreas**, depois use `vacuum.clean_area` com as suas áreas.

Testado no **KaBuM! Smart 900**. Outros robôs Tuya com DPs a partir de 101 e canal de comandos JSON no DP127 provavelmente funcionam; abra uma issue contando o resultado.
