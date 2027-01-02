# Tuya Room Vacuum (local)

[![Validate](https://github.com/rascalhia/ha-tuya-room-vacuum/actions/workflows/validate.yml/badge.svg)](https://github.com/rascalhia/ha-tuya-room-vacuum/actions/workflows/validate.yml)
[![Release](https://img.shields.io/github/v/release/rascalhia/ha-tuya-room-vacuum)](https://github.com/rascalhia/ha-tuya-room-vacuum/releases)
[![HACS Custom](https://img.shields.io/badge/HACS-Custom-41BDF5.svg)](https://hacs.xyz/docs/faq/custom_repositories/)
[![Licença: MIT](https://img.shields.io/badge/Licen%C3%A7a-MIT-green.svg)](LICENSE)

🇺🇸 [Read in English](README.md)

Limpe **cômodo por cômodo** com o seu robô aspirador Tuya pelo Home Assistant, direto na rede local.

A maioria das integrações Tuya só oferece iniciar, parar e voltar à base nesses robôs, e para escolher cômodos é preciso abrir o app do fabricante. Esta integração envia o comando de cômodo direto para o robô e funciona com as áreas do Home Assistant pela ação `vacuum.clean_area`.

<p>
<img src="docs/images/after_local.png" width="260" alt="Card do aspirador com mapa, consumíveis e atalhos por cômodo">
<img src="docs/images/clean_area.png" width="240" alt="Escolha das áreas para limpar no Home Assistant">
</p>

<sub>O mapa dos prints é um desenho de exemplo, com paredes retas e cômodos inteiros. O do seu robô terá contornos irregulares e vazios no lugar dos móveis: [veja por quê](#como-ler-o-mapa).</sub>

**Conteúdo:** [Recursos](#recursos) · [Compatibilidade](#compatibilidade) · [Instalação](#instalação) · [Configuração](#configuração) · [Uso](#uso) · [Entidades](#entidades) · [Bloqueio da internet](#bloqueio-da-internet-do-robô) · [Solução de problemas](#solução-de-problemas) · [Limitações](#limitações-conhecidas) · [Comparação](#comparação) · [Como contribuir](#como-contribuir)

## Recursos

- **Limpeza por cômodo** pelas áreas do Home Assistant ou com um botão por cômodo
- **Mapa ao vivo** (opcional) com cômodos coloridos, zonas proibidas, base, trajeto e posição do robô
- Data da **última limpeza** de cada cômodo, para usar em automações
- Controle de **sucção, nível de água e só passar pano**
- **Status detalhado**: limpando cômodo, voltando à base, esvaziando reservatório, carregando, erro…
- Bateria, tarefa atual, totais acumulados e vida útil restante das escovas e do filtro
- **Controle local**: a nuvem da Tuya é opcional e só serve para baixar o mapa

## Compatibilidade

| Dispositivo | Situação |
|---|---|
| KaBuM! Smart 900 (produto Tuya `7vx4ulan46paequq`) | ✅ Testado |
| Outros robôs Tuya com data points a partir de 101 e comandos JSON no DP127 | ⚠️ Pode funcionar, conte o resultado |

Você precisa de:

- Home Assistant **2026.3** ou mais novo
- robô na mesma rede do Home Assistant, de preferência com IP fixo
- **device ID** e **local key** do robô ([como obter](#1-obter-a-local-key))

Tem outro modelo? Veja [Como contribuir](#como-contribuir).

## Instalação

**Home Assistant 2026.11 ou mais novo: Marketplace (recomendado)**

1. Vá em **Configurações → Marketplace** e escolha a opção de adicionar por link (**Add from link**).
2. Informe `https://github.com/rascalhia/ha-tuya-room-vacuum` e adicione. Se ele pedir o tipo, escolha **Integração**. O Home Assistant pode pedir para conectar uma conta do GitHub.
3. Abra **Tuya Room Vacuum (local)** e instale.

Se você já tinha instalado pelo HACS, a integração passou para o Marketplace sozinha.

**Home Assistant 2026.3 a 2026.10: HACS**

[![Abrir este repositório no HACS](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=rascalhia&repository=ha-tuya-room-vacuum&category=integration)

1. Use o botão acima ou, no HACS, abra ⋮ → **Repositórios personalizados** e adicione `https://github.com/rascalhia/ha-tuya-room-vacuum` como **Integração**.
2. Baixe **Tuya Room Vacuum (local)** e reinicie o Home Assistant.

**Manual:** copie `custom_components/tuya_room_vacuum` para `/config/custom_components/` e reinicie.

## Configuração

### 1. Obter a local key

A local key é a senha para conversar com o robô na sua rede. Você precisa de um projeto gratuito na [Tuya IoT Platform](https://iot.tuya.com/), vinculado à conta do app em que o robô está cadastrado; o [guia do tinytuya](https://github.com/jasonacox/tinytuya#setup-wizard---getting-local-keys) (em inglês) mostra como criar. Depois, em qualquer computador da mesma rede:

```bash
pip install tinytuya
python -m tinytuya wizard   # pede o Access ID e o Secret do projeto
python -m tinytuya scan     # mostra o IP e a versão do protocolo de cada dispositivo
```

O device ID e a local key ficam no arquivo `devices.json`. Trate esse arquivo como uma senha.

### 2. Adicionar a integração

[![Adicionar a integração](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start/?domain=tuya_room_vacuum)

Ou vá em **Configurações → Dispositivos e serviços → Adicionar integração → Tuya Room Vacuum (local)**. Se outra integração se conecta a este robô pela rede local, desative o robô nela antes.

| Campo | O que preencher |
|---|---|
| Endereço IP, Device ID, Local key, Versão do protocolo | Dados do passo 1 |
| ID do mapa | Deixe vazio; o passo 3 ou o 4 preenche |
| Modelo | Opcional, aparece na página do dispositivo |
| Nomes dos cômodos | Pode ficar para o passo 5 |

A partir daqui, iniciar, pausar, parar e voltar à base já funcionam.

### 3. Detectar o ID do mapa

A limpeza por cômodo precisa do ID do mapa do robô. Com a integração rodando e o robô conectado à internet, **inicie uma limpeza por cômodo pelo app do fabricante, uma única vez**. A integração vê o comando e guarda o ID.

Se você vai ativar o mapa no passo 4, pode pular este: o ID vem junto com o mapa (a partir da versão 0.6.3).

Sem o ID, os botões de cômodo dão o erro "Unknown mapId".

### 4. Ativar o mapa (opcional)

Este passo mostra o mapa no Home Assistant e preenche o ID do mapa, se ele estiver vazio. Sem ele, a câmera **Mapa** fica indisponível. O robô guarda o mapa na nuvem da Tuya, e a integração baixa de lá com o mesmo projeto do passo 1.

1. No app do fabricante, confira se o mapa da casa está pronto e dividido em cômodos.
2. Na [Tuya IoT Platform](https://iot.tuya.com/), abra o seu projeto e copie o **Access ID** e o **Access Secret**. Veja também o **data center** do projeto e se o serviço **IoT Core** está ativo.
3. No Home Assistant, vá em **Configurações → Dispositivos e serviços → Tuya Room Vacuum (local)** e abra as **opções** (⚙️).
4. Preencha o **Access ID**, o **Access Secret** e a **região**, que é o data center do projeto:

   | Região | Data center |
   |---|---|
   | `us` | Western America |
   | `us-e` | Eastern America |
   | `eu` | Central Europe |
   | `eu-w` | Western Europe |
   | `in` | India |
   | `sg` | Singapore |
   | `cn` | China |

5. Aperte **Enviar**. A integração testa o download na hora: se algo estiver errado, a tela mostra o erro e não salva.
6. Abra a câmera **Mapa** na página do dispositivo. Os cômodos devem aparecer coloridos, com nome ou número.
7. Para ver o mapa no dashboard, use a câmera no campo `map` do [card](#card-no-dashboard).

O mapa fica guardado no Home Assistant. Ele só é baixado de novo quando o robô informa um mapa novo ou quando você aperta **Atualizar mapa**. O trajeto e a posição são lidos do robô pela rede local.

#### Como ler o mapa

O mapa não é a planta da casa: é o que o robô conseguiu registrar do chão. A integração mostra esses dados como vêm, sem endireitar paredes nem preencher vazios. É normal ele ficar assim:

<img src="docs/images/realistic_map.png" width="300" alt="Exemplo de mapa com contornos irregulares e vazios no lugar dos móveis">

<sub>Exemplo gerado para esta documentação, não é de uma casa real.</sub>

| No mapa | O que é |
|---|---|
| Áreas coloridas | Chão registrado, uma cor por cômodo |
| Vazio (aparece a cor de fundo do card: branco no tema claro) | Lugar que o robô não registrou, como embaixo de móveis baixos ou o lado de fora |
| Cinza-escuro | Parede ou obstáculo, como pés de cadeira |
| Cinza-claro | Chão que não pertence a nenhum cômodo |
| Contorno vermelho | Zona proibida criada no app |
| Linha branca | Trajeto da limpeza |
| Círculo verde / azul | Base / robô |

Os vazios não atrapalham a limpeza por cômodo, que usa o número do cômodo e não o desenho.

#### Como melhorar o mapa

1. **Libere o chão.** Abra as portas, tire cadeiras e objetos soltos e faça uma limpeza da casa toda. O que o robô não alcança, como embaixo de um sofá baixo, continua vazio.
2. **Ajuste os cômodos no app do fabricante**, se ele permitir juntar, dividir ou criar zonas proibidas. A integração não edita o mapa.
3. **Aperte Atualizar mapa** no Home Assistant, com o robô conectado à internet. As mudanças que mantêm o mesmo ID do mapa não são baixadas sozinhas.

Mapear a casa do zero é o último recurso: muda o ID do mapa e os números dos cômodos. Se fizer isso, repita o [passo 3](#3-detectar-o-id-do-mapa) e revise os passos 5 e 6.

### 5. Dar nome aos cômodos

O robô identifica os cômodos por número e não informa os nomes que você deu no app. Nas **opções** da integração, escreva um cômodo por linha:

```text
1=Banheiro
2=Sala
3=Cozinha
```

Para descobrir o número de cada um:

- **Com o mapa:** abra a câmera do mapa. Os cômodos sem nome aparecem como "Room 1", "Room 2"…
- **Sem o mapa:** use nomes provisórios (`1=Cômodo 1`), aperte cada botão e veja para onde o robô vai.

### 6. Ligar os cômodos às áreas

Para limpar pelas áreas do Home Assistant, abra a entidade do aspirador → ⚙️ → **Mapear segmentos do aspirador para áreas** e escolha a área de cada cômodo.

<details>
<summary>Prints da configuração</summary>

| Opções | Cômodos e áreas | Página do dispositivo |
|---|---|---|
| <img src="docs/images/options.png" width="240" alt="Opções da integração"> | <img src="docs/images/segment_mapping.png" width="240" alt="Ligação entre cômodos e áreas"> | <img src="docs/images/device_page.png" width="170" alt="Página do dispositivo"> |

</details>

## Uso

Os exemplos usam um aspirador chamado "Robô aspirador". Os IDs das suas entidades dependem do nome, da área e do idioma.

### Limpar áreas

```yaml
action: vacuum.clean_area
target:
  entity_id: vacuum.robo_aspirador
data:
  cleaning_area_id:
    - cozinha
    - sala
```

### Exemplos de automação

<details>
<summary>Limpar a cozinha quando todos saírem, se ela não foi limpa nos últimos 2 dias</summary>

```yaml
alias: Limpar a cozinha quando todos saírem
triggers:
  - trigger: state
    entity_id: zone.home
    to: "0"
conditions:
  - condition: state
    entity_id: vacuum.robo_aspirador
    state: docked
  - condition: template
    value_template: >
      {{ states('sensor.robo_aspirador_ultima_limpeza_cozinha') | as_timestamp(0)
         < (now() - timedelta(days=2)) | as_timestamp }}
actions:
  - action: vacuum.clean_area
    target:
      entity_id: vacuum.robo_aspirador
    data:
      cleaning_area_id:
        - cozinha
mode: single
```

Um cômodo que nunca foi limpo também entra na regra.

</details>

<details>
<summary>Avisar quando o robô parar com erro</summary>

```yaml
alias: Erro no robô aspirador
triggers:
  - trigger: state
    entity_id: vacuum.robo_aspirador
    to: error
actions:
  - action: persistent_notification.create
    data:
      title: Robô aspirador
      message: O robô parou com erro e precisa de ajuda.
mode: single
```

</details>

### Card no dashboard

A integração funciona com o [vacuum-card](https://github.com/denysdovhan/vacuum-card), inclusive com o mapa ao vivo e o status de carregando e de limpeza por cômodo.

<details>
<summary>Configuração completa do card</summary>

```yaml
type: custom:vacuum-card
entity: vacuum.robo_aspirador
battery_entity: sensor.robo_aspirador_bateria
map: camera.robo_aspirador_mapa
map_refresh: 5
show_toolbar: true
show_name: false
compact_view: false
stats:
  default:
    - entity_id: sensor.robo_aspirador_filtro
      unit: "%"
      subtitle: Filtro
    - entity_id: sensor.robo_aspirador_escova_lateral
      unit: "%"
      subtitle: Escova lateral
    - entity_id: sensor.robo_aspirador_escova_principal
      unit: "%"
      subtitle: Escova principal
  cleaning:
    - entity_id: sensor.robo_aspirador_area_limpa
      unit: m²
      subtitle: Área
    - entity_id: sensor.robo_aspirador_tempo_de_limpeza
      unit: min
      subtitle: Tempo
shortcuts:
  - name: Sala
    service: button.press
    target:
      entity_id: button.robo_aspirador_limpar_sala
    icon: mdi:sofa
  - name: Cozinha
    service: button.press
    target:
      entity_id: button.robo_aspirador_limpar_cozinha
    icon: mdi:silverware-fork-knife
  - name: Escritório
    service: button.press
    target:
      entity_id: button.robo_aspirador_limpar_escritorio
    icon: mdi:desk
  - name: Quarto
    service: button.press
    target:
      entity_id: button.robo_aspirador_limpar_quarto
    icon: mdi:bed-king-outline
  - name: Banheiro
    service: button.press
    target:
      entity_id: button.robo_aspirador_limpar_banheiro
    icon: mdi:shower
```

</details>

### Comandos extras

<details>
<summary>Limpar pelo número do cômodo ou escrever direto em um data point</summary>

`clean_rooms` limpa pelo número do cômodo no robô, sem usar áreas:

```yaml
action: vacuum.send_command
target:
  entity_id: vacuum.robo_aspirador
data:
  command: clean_rooms
  params:
    rooms: [2, 6]
```

`set_dp` escreve em qualquer data point. Serve para experimentos: não há validação, então use só valores que você conhece.

```yaml
action: vacuum.send_command
target:
  entity_id: vacuum.robo_aspirador
data:
  command: set_dp
  params:
    dp: 109
    value: max
```

</details>

## Entidades

| Entidade | O que mostra ou faz |
|---|---|
| Aspirador | Iniciar, pausar, parar, voltar à base, localizar, sucção e limpar por área |
| Limpar *cômodo* (botão) | Limpa só aquele cômodo |
| Atualizar mapa (botão) | Baixa o mapa de novo; precisa das credenciais da nuvem |
| Mapa (câmera) | Cômodos, zonas proibidas, base, trajeto e posição; precisa do mapa baixado |
| Status, Bateria | Estado detalhado e carga |
| Área limpa, Tempo de limpeza | Tarefa atual; os dois voltam a zero a cada tarefa |
| Área total, Tempo total, Total de limpezas | Totais acumulados |
| Última limpeza: *cômodo* | Quando o cômodo foi limpo pela última vez |
| Escova lateral, Escova principal, Filtro | Vida útil restante em %, com base em 200, 300 e 150 horas |
| Sucção, Nível de água (seletores) | Mudam a sucção (Silenciosa, Padrão, Forte, Máxima) e o nível de água (Baixo, Médio, Alto). Os sensores com os mesmos nomes mostram o valor bruto |
| Só passar pano (interruptor) | Passa pano sem aspirar, na casa toda ou por cômodo; só fica disponível com o pano instalado |
| Pano instalado | Se o pano está no robô |
| Código de erro, Último evento | Códigos brutos do robô, para diagnóstico |

### Como a "Última limpeza" é atualizada

Só conta a limpeza que **termina normalmente**. Se ela for interrompida, mandada de volta à base ou acabar em erro, nada muda.

- **Limpeza por cômodo**, pelo Home Assistant ou pelo app: atualiza os cômodos pedidos.
- **Limpeza da casa toda:** atualiza os cômodos em que o robô cobriu pelo menos metade, então só passar pelo cômodo não conta. Isso precisa do mapa; sem ele, a limpeza da casa toda não atualiza esses sensores.

## Bloqueio da internet do robô

A integração conversa com o robô só pela sua rede, mas **o robô testado precisa alcançar a nuvem da Tuya de tempos em tempos para manter o status em dia**. Bloqueado por muito tempo, ele ainda aceita comandos, mas passa a informar o status errado de um destes jeitos:

- **Congelado:** continua respondendo com valores velhos, como "na base" enquanto está limpando. A integração ainda não consegue detectar esse caso.
- **Recusado:** responde `data unvalid` e as entidades ficam desconhecidas. A integração mostra um aviso em Reparos.

Ele funcionou totalmente bloqueado por 10 dias até a primeira falha, e a segunda foi notada cerca de 14 horas depois de bloquear de novo. Nas duas vezes, liberar a internet trouxe o status de volta; reiniciar o robô, testado uma vez com ele bloqueado, não resolveu.

**O que liberar:** só com estes dois acessos abertos e todo o resto bloqueado, o robô testado mantém o status em dia há 5 dias até agora:

| Do robô para | Por quê |
|---|---|
| O seu roteador: ping (ICMP) | Sem ele, o robô nem tentava chegar à nuvem |
| Qualquer endereço: porta TCP **8883** | Conexão com a nuvem da Tuya; o endereço muda, então libere a porta |

Isso mantém o status funcionando, mas **não isola o robô da nuvem**: pela porta 8883 ele envia os dados, inclusive o trajeto da limpeza, e o app do fabricante continua controlando o robô.

Termine a [configuração](#configuração) antes de bloquear o robô, porque a detecção do ID do mapa pode precisar do app do fabricante.

## Solução de problemas

| Problema | O que fazer |
|---|---|
| "Não foi possível conectar ao robô" | Confira o IP e se nenhuma regra de firewall separa o Home Assistant do robô. Teste a versão do protocolo mostrada por `python -m tinytuya scan`. |
| "Local key ou versão do protocolo incorreta" | Rode o wizard de novo: parear o robô outra vez no app muda a local key. |
| "Unknown mapId" ao limpar um cômodo | Faça o [passo 3](#3-detectar-o-id-do-mapa) ou o [passo 4](#4-ativar-o-mapa-opcional). |
| A câmera **Mapa** está indisponível, ou não existe o botão **Atualizar mapa** | Faça o [passo 4](#4-ativar-o-mapa-opcional). |
| Não foi possível baixar o mapa | Confira a região, as credenciais e se o serviço **IoT Core** do projeto na Tuya está ativo, porque ele pode expirar. |
| O robô aceita comandos, mas o status fica desconhecido ou não muda | Veja [Bloqueio da internet do robô](#bloqueio-da-internet-do-robô). |
| O mapa tem vazios ou contornos tortos | É normal: veja [Como ler o mapa](#como-ler-o-mapa) e [Como melhorar o mapa](#como-melhorar-o-mapa). |
| O mapa não mostra uma mudança feita no app | Aperte **Atualizar mapa**, com o robô conectado à internet. |
| O vacuum-card mostra "A limpar", em português de Portugal | No seu perfil de usuário do Home Assistant, escolha o idioma **Português (Brasil)** de novo e recarregue a página. Se nenhum idioma foi escolhido, o card deduz pelo navegador. |
| Um reparo pede para mapear as áreas de novo | Os cômodos mudaram no app. Revise os [nomes](#5-dar-nome-aos-cômodos) e as [áreas](#6-ligar-os-cômodos-às-áreas). |

Não resolveu? [Abra uma issue](https://github.com/rascalhia/ha-tuya-room-vacuum/issues/new/choose), em português ou inglês, com o arquivo de diagnóstico: página do dispositivo → ⋮ → **Baixar diagnósticos**. A local key, as credenciais da nuvem, o IP, o device ID, a imagem e o ID do mapa, os nomes dos cômodos e possíveis números de série são retirados dele. Se o arquivo foi gerado na versão 0.6.1 ou anterior, atualize e baixe de novo antes de compartilhar.

## Limitações conhecidas

- **Só aspirar** exige retirar o pano: o robô não tem opção para desligar a água.
- Mapas no formato **binário** da Tuya não são aceitos, só JSON.
- O robô pode **congelar ou parar de informar o status** com a internet bloqueada ([detalhes](#bloqueio-da-internet-do-robô)).
- **Remapear a casa** no app muda os números dos cômodos, então é preciso revisar os nomes e as áreas.

## Comparação

### Antes e depois

O mesmo robô e o mesmo card, com uma integração Tuya pela nuvem (Xtend Tuya) e com esta.

| Antes: integração pela nuvem | Depois: Tuya Room Vacuum (local) |
|---|---|
| <img src="docs/images/before_cloud.png" width="320" alt="Card com a integração pela nuvem"> | <img src="docs/images/after_local.png" width="320" alt="Card com esta integração"> |

| | Antes (como configurado acima) | Depois |
|---|---|---|
| Conexão | Nuvem da Tuya | Local; nuvem só para baixar o mapa |
| Limpeza por cômodo | ❌ Só pelo app | ✅ Por área ou com um botão por cômodo |
| Status | Genérico (na base, limpando…) | Detalhado (voltando à base, esvaziando reservatório, carregando…) |
| Mapa | — | Cômodos, base, zonas proibidas, trajeto e posição ao vivo |
| Consumíveis | — | Filtro, escova lateral e escova principal |
| Dados de limpeza | — | Tarefa atual, totais e última limpeza por cômodo |

"—" quer dizer que não havia na configuração "antes" mostrada aqui; outras integrações pela nuvem podem oferecer parte disso.

<details>
<summary>Configuração do card usada no "antes"</summary>

```yaml
type: custom:vacuum-card
entity: vacuum.robo_aspirador_nuvem
show_toolbar: true
show_name: false
```

</details>

### Outros projetos para Tuya

| | Esta integração | [Tuya Vacuum Maps](https://github.com/jaidenlabelle/tuya-vacuum-maps) | Tuya oficial / LocalTuya |
|---|---|---|---|
| Controle | Local | Nenhum (só o mapa) | Nuvem / local |
| Limpeza por cômodo | ✅ | ❌ | ❌ no robô testado |
| Mapa | Baixado uma vez, posição ao vivo pela rede local | Lido da nuvem | ❌ |
| Formato do mapa | JSON | Binário | não se aplica |

Se o Tuya Vacuum Maps falha com `Map layout version 123 is not supported`, o seu robô usa o formato JSON, que esta integração lê. Os detalhes estão nas [notas do protocolo](docs/PROTOCOL.md) (em inglês).

## Como contribuir

O projeto é mantido no tempo livre e **só o KaBuM! Smart 900 é testado**. O suporte a outros modelos depende de quem tem o robô:

- **Outro modelo:** abra uma issue do tipo [New device](https://github.com/rascalhia/ha-tuya-room-vacuum/issues/new/choose) com o modelo, o product ID da Tuya, a versão do protocolo e o arquivo de diagnóstico. Contar que funcionou também ajuda.
- **Erros:** inclua o arquivo de diagnóstico. Issues sem ele podem ser fechadas.
- **Código:** pull requests são bem-vindos. Os data points, o comando de cômodo e o formato do mapa estão em [docs/PROTOCOL.md](docs/PROTOCOL.md) (em inglês).

## Licença e créditos

Distribuído sob a [licença MIT](LICENSE). A comunicação local usa o [tinytuya](https://github.com/jasonacox/tinytuya). Os rótulos do mapa usam parte da fonte DejaVu Sans Bold ([licença da fonte](custom_components/tuya_room_vacuum/fonts/LICENSE-DejaVu.txt)).

Este projeto não é afiliado, endossado nem ligado à Tuya ou à KaBuM!. Nomes de produtos e marcas pertencem aos seus donos. Use por sua conta e risco.
