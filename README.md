# TCP/UDP 1v1 슈팅 게임

Python 서버와 Pygame 클라이언트로 실행하는 탑다운 1대1 슈팅 게임입니다. 서버가 이동, 발사 간격, 총알 충돌, 피해량, 아이템 획득, 승패를 판정합니다. 캐릭터는 원형 도형으로 표시합니다.

컴퓨터 네트워크 과제로 TCP의 신뢰성 있는 이벤트 전달과 UDP의 주기적인 실시간 상태 전달을 구현했습니다. 화면에 두 프로토콜의 송수신 현황과 참가자의 승·무·패 전적을 표시합니다. 개발 과정에는 Codex를 활용한 구현, 테스트 실행, 실패 분석과 수정이 포함됩니다.

**게임 규칙**

- 두 참가자가 TCP로 입장하고 UDP 통신을 준비하면 경기가 시작됩니다.
- 각 캐릭터의 시작 체력은 100이고 기본 총알 피해량은 10입니다.
- 노란 아이템에 닿으면 8초 동안 발사하는 총알 피해량이 15로 증가합니다. 총알은 발사 시점의 피해량을 유지합니다.
- 아이템은 처음에 맵 중앙에 있으며, 획득된 뒤 10초 후 맵 안의 임의 위치에 다시 생성됩니다. 아이템 효과가 남아 있을 때 재획득하면 지속 시간이 8초로 갱신됩니다.
- 상대 체력을 0으로 만들면 한 경기에 승리합니다. 발사 간격은 0.25초입니다.
- 같은 서버 업데이트에서 두 캐릭터가 모두 사망하거나 120초가 지나면 무승부입니다. 시간 초과 시 남은 체력과 관계없이 무승부로 처리합니다.
- 경기 중 접속을 종료하거나 10초 동안 통신이 없으면 해당 참가자는 패배하고 상대방은 승리합니다. 경기 시작 전 이탈에는 승패를 기록하지 않습니다.
- 경기 종료 후 두 참가자가 모두 R 키를 누르면 체력과 아이템을 초기화하고 재경기합니다.

아이템 지속 시간, 재생성 시간, 제한 시간, 동시 사망과 접속 종료 규칙은 기본 구현에서 정한 값입니다. `shared/protocol.py`의 상수에서 게임 수치와 포트를 조정할 수 있습니다.

**실행 환경과 설치**

검증 환경은 Windows, Python 3.12.6, Pygame 2.6.1입니다. 클라이언트에는 게임 창을 표시할 수 있는 데스크톱 환경이 필요합니다. 아래 명령은 Windows 명령 프롬프트(CMD) 기준입니다.

실행할 각 PC에서 GitHub 저장소를 복제하거나 ZIP 파일을 내려받아 압축을 풉니다. `main.py`와 `requirements.txt`가 있는 프로젝트 루트에서 다음 명령을 실행합니다. 기존 `.venv`를 사용한다면 환경 생성 명령은 생략할 수 있습니다.

```cmd
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

설치할 외부 라이브러리는 게임 화면과 입력을 처리하는 Pygame입니다. 서버 통신, JSON 처리, 게임 판정과 테스트에는 Python 기본 모듈을 사용합니다. 위 명령들은 가상환경의 Python을 직접 실행하므로 가상환경 활성화 없이 사용할 수 있습니다.

**같은 PC에서 실행**

프로젝트 루트에 CMD 창을 세 개 엽니다. 첫 번째 창에서 서버를 실행하고, 서버가 실행되는 동안 창을 열어둡니다.

```cmd
.\.venv\Scripts\python.exe main.py server
```

두 번째 창에서 Alice를 실행합니다.

```cmd
.\.venv\Scripts\python.exe main.py client --name Alice
```

세 번째 창에서 Bob을 실행합니다.

```cmd
.\.venv\Scripts\python.exe main.py client --name Bob
```

각 클라이언트는 별도의 게임 창을 엽니다. `--host`를 생략한 클라이언트는 같은 PC를 뜻하는 `127.0.0.1`에 접속합니다. 서버는 Ctrl+C로 종료합니다.

서버와 클라이언트는 각각 `python -m server.main`, `python -m client.main --name Alice`로도 실행할 수 있습니다. 이때도 Pygame을 설치한 가상환경의 Python을 사용하세요.

**서로 다른 PC에서 실행**

두 PC가 서로 통신할 수 있는 LAN에 연결되어 있어야 합니다. 같은 공유기에 연결되어 있다면 Wi-Fi와 유선 LAN을 함께 사용할 수 있습니다. 두 PC에서 각각 위의 설치 절차를 진행합니다.

1. 서버를 실행할 1번 PC에서 `ipconfig`를 실행합니다. Wi-Fi를 사용한다면 `무선 LAN 어댑터 Wi-Fi`, 유선을 사용한다면 `이더넷 어댑터`의 IPv4 주소를 확인합니다.
2. 1번 PC에서 서버를 실행하고, 다른 CMD 창에서 Alice를 실행합니다. 명령은 위의 같은 PC 실행 절차와 같습니다.
3. 2번 PC에서는 `--host`에 1번 PC의 IPv4 주소를 지정해 Bob을 실행합니다.

아래의 `192.168.0.10`은 서버 주소의 예시입니다. 실제 1번 PC의 IPv4 주소로 바꿔 입력하세요.

```cmd
.\.venv\Scripts\python.exe main.py client --host 192.168.0.10 --name Bob
```

서버는 기본적으로 `0.0.0.0`에 바인딩해 PC의 IPv4 인터페이스에서 접속을 받습니다. 클라이언트에는 서버 PC에서 확인한 IPv4 주소를 입력합니다. 서버 PC의 IP가 바뀌면 클라이언트 실행 명령의 `--host`도 갱신합니다.

**서버 PC의 Windows 방화벽 설정**

방화벽 규칙은 각 Windows PC에 저장됩니다. GitHub에서 프로젝트를 내려받으면 소스와 의존성 목록을 받을 수 있으며, 서버 PC의 방화벽 설정은 해당 PC에서 별도로 적용합니다.

서버 PC에서 TCP 5000과 UDP 5001 인바운드 통신을 허용합니다. 아래 예시는 접속 대상을 2번 PC의 IPv4 주소로 제한합니다. `192.168.0.20`을 실제 2번 PC의 Wi-Fi 또는 이더넷 IPv4 주소로 바꾸세요. 이 명령은 **1번 서버 PC의 관리자 권한 CMD**에서 실행합니다.

먼저 같은 이름의 규칙이 이미 있는지 확인합니다.

```cmd
netsh advfirewall firewall show rule name="CN Game TCP 5000" verbose
netsh advfirewall firewall show rule name="CN Game UDP 5001" verbose
```

규칙이 없으면 생성합니다. `add rule`은 활성화된 규칙을 생성합니다.

```cmd
netsh advfirewall firewall add rule name="CN Game TCP 5000" dir=in action=allow protocol=TCP localport=5000 remoteip=192.168.0.20 profile=any
netsh advfirewall firewall add rule name="CN Game UDP 5001" dir=in action=allow protocol=UDP localport=5001 remoteip=192.168.0.20 profile=any
```

규칙이 이미 있으면 아래 명령으로 허용할 PC의 주소를 갱신하고 활성화합니다. 동일한 `add rule` 명령을 반복하면 이름이 같은 규칙이 중복 생성될 수 있습니다.

```cmd
netsh advfirewall firewall set rule name="CN Game TCP 5000" new remoteip=192.168.0.20 enable=yes
netsh advfirewall firewall set rule name="CN Game UDP 5001" new remoteip=192.168.0.20 enable=yes
```

`profile=any`는 공용·개인·도메인 프로필에 적용됩니다. 접속할 PC의 IP 주소를 정확하게 지정하고, 테스트가 끝나면 서버를 종료한 뒤 위 두 규칙을 비활성화합니다. 이 예시에서 허용하는 IP는 서버에 들어오는 2번 PC의 주소이므로, 서버의 `--host` 주소와 구분해 입력하세요.

```cmd
netsh advfirewall firewall set rule name="CN Game TCP 5000" new enable=no
netsh advfirewall firewall set rule name="CN Game UDP 5001" new enable=no
```

현재 게임은 이름으로 참가자를 구분하며, 메시지와 세션 토큰을 JSON으로 전송합니다. 게임 통신에 암호화와 계정 인증이 필요하다면 추가 구현이 필요합니다. 시연에는 신뢰할 수 있는 공유기나 개인 핫스팟을 사용하세요.

**허용 규칙이 있어도 Python 차단 규칙이 있는 경우**

Windows에서는 명시적인 차단 규칙이 겹치는 허용 규칙보다 우선합니다. 실제 두 PC 연결 테스트에서도 공용 프로필의 `python.exe` TCP·UDP 전체 포트 차단 규칙과 게임 허용 규칙이 충돌해 연결 시간이 초과되었습니다. 서버 Python에 적용된 차단 규칙에서 게임 포트를 제외한 후 다른 PC의 접속을 확인했습니다. [Microsoft 방화벽 규칙 우선순위](https://learn.microsoft.com/en-us/windows/security/operating-system-security/network-security/windows-firewall/rules)

다른 PC에서 같은 증상이 발생하면 다음을 확인합니다.

1. 서버 PC의 CMD에서 `wf.msc`를 실행하고 `인바운드 규칙`을 엽니다. 규칙 수정에는 관리자 권한이 필요합니다.
2. 서버를 실행하는 Python 실행 파일의 경로와 일치하고, 현재 네트워크 프로필에서 활성화된 차단 규칙을 확인합니다. 규칙 이름은 `python.exe`일 수 있습니다. 가상환경으로 실행해도 실제 프로세스의 실행 파일이 기본 Python 설치 경로에 있을 수 있습니다.
3. 해당 규칙의 속성에서 `프로토콜 및 포트`를 확인합니다. 로컬 포트가 `모든 포트`인 TCP·UDP 차단 규칙이라면, 기본 게임 포트를 제외하는 아래 범위를 `특정 포트`에 지정할 수 있습니다.

| 해당 Python 차단 규칙 | 로컬 포트에 지정할 범위 | 차단 대상에서 제외되는 게임 포트 |
|---|---|---|
| TCP | `1-4999,5001-65535` | TCP 5000 |
| UDP | `1-5000,5002-65535` | UDP 5001 |

이 방법은 해당 Python 차단 규칙이 게임 포트에 적용되는 충돌을 해결합니다. 함께 설정한 게임 허용 규칙에서는 접속할 2번 PC의 IP 주소를 제한합니다. 규칙의 원래 로컬 포트 값이 `모든 포트`였다면, 이후 같은 값으로 되돌려 차단 범위를 복원할 수 있습니다.

**연결 문제 확인**

서버가 시작되면 CMD에 다음과 비슷한 로그가 표시됩니다.

```text
2026-11-28 20:00:00,000 TCP ('0.0.0.0', 5000), UDP ('0.0.0.0', 5001)
```

서버를 실행한 상태에서 1번 PC의 다른 CMD 창에 다음을 입력합니다.

```cmd
netstat -ano | findstr /C:":5000" /C:":5001"
```

정상적으로 포트를 열었다면 아래 형태의 출력이 표시됩니다. 마지막 프로세스 ID는 실행할 때마다 다를 수 있습니다.

```text
TCP    0.0.0.0:5000    0.0.0.0:0    LISTENING    12345
UDP    0.0.0.0:5001    *:*                       12345
```

2번 PC의 CMD에서 TCP 연결을 검사할 때는 다음처럼 PowerShell 명령을 호출합니다. 주소는 실제 서버 PC의 IPv4 주소로 바꾸세요.

```cmd
powershell -Command "Test-NetConnection 192.168.0.10 -Port 5000"
```

| 증상 | 확인할 항목 |
|---|---|
| `WinError 10061` | 서버 실행 여부, 서버 IPv4 주소, TCP 포트 일치 여부. 다른 PC에서 실행할 때 `--host`를 지정했는지 확인합니다. |
| `timed out` 또는 `TcpTestSucceeded : False` | 방화벽 허용·차단 규칙, 허용 대상 IP 주소, 공유기의 게스트 네트워크·단말 간 통신 제한, VPN·보안 정책을 확인합니다. |
| TCP 접속 후 `UDP 준비`가 완료되지 않거나 상태 수신이 지연됨 | UDP 5001 허용 여부와 Python의 UDP 차단 규칙을 확인합니다. |
| 이미 두 명이 접속했다는 오류 | 기존 게임 창의 참가 인원과 종료 여부를 확인합니다. |
| 이름 중복 오류 | 접속 중인 참가자와 다른 `--name`을 지정합니다. |

**포트 변경과 조작 방법**

사용 중인 포트와 충돌하면 아래처럼 변경합니다. UDP 포트는 TCP 입장 응답을 통해 클라이언트에 전달됩니다. 서버의 게임 허용 규칙과 충돌하는 차단 규칙의 포트 범위도 새 포트에 맞게 조정합니다.

```cmd
.\.venv\Scripts\python.exe main.py server --tcp-port 6000 --udp-port 6001
```

```cmd
.\.venv\Scripts\python.exe main.py client --host 192.168.0.10 --tcp-port 6000 --name Bob
```

| 조작 | 기능 |
|---|---|
| WASD 또는 방향키 | 이동 |
| 마우스 | 조준 |
| 마우스 왼쪽 버튼 누르기 | 연속 발사 |
| R | 경기 종료 후 재경기 동의 |
| 마우스 휠 | 전적 대시보드 스크롤 |
| ESC 또는 창 닫기 | 클라이언트 종료 |

같은 PC에서 두 창을 실행할 때는 입력할 창을 클릭해 활성화하세요. 활성화되지 않은 창은 이동·발사를 멈춥니다.

**프로토콜 동작**

제공된 TCP 예제의 `bind → listen → accept` 및 `connect → send/recv` 구조와 UDP 예제의 `sendto/recvfrom` 구조를 바탕으로 지속적인 게임 통신을 구성했습니다.

| 통신 | 데이터 | 동작 |
|---|---|---|
| TCP 5000 | 이름으로 입장, 참가 ID와 세션 토큰, 로비, 경기 시작·종료, 전적, 재경기 요청 | 연결을 유지하며 메시지를 주고받습니다. 4바이트 길이 헤더와 UTF-8 JSON을 사용합니다. 수신 버퍼에서 분할되거나 합쳐진 메시지를 복원하고 부분 전송을 처리합니다. |
| UDP 5001 | 이동 방향·조준 방향·발사 버튼 상태 | 클라이언트가 초당 30회 전송합니다. 참가 ID, 세션 토큰, 경기 ID, 순번을 포함합니다. |
| UDP 5001 | 위치·체력·총알·아이템·남은 시간 | 서버가 초당 20회 현재 상태를 전송합니다. 클라이언트는 오래된 순번을 무시합니다. |

서버의 상태 갱신 목표는 초당 60회이고, 입력 전송과 상태 전송 목표는 각각 초당 30회와 20회입니다. 실제 횟수는 실행 환경과 스케줄링에 따라 달라질 수 있습니다. 클라이언트는 원하는 이동과 발사 상태를 전송하고, 서버가 실제 위치와 피해량을 계산합니다. 서버는 0.4초 동안 새 입력이 없으면 해당 플레이어의 이동과 발사를 중단합니다. 다음 입력과 상태 업데이트가 이전 UDP 메시지를 대체합니다. 경기 결과와 전적은 TCP로도 전달됩니다.

화면 아래에 TCP 수신 메시지 수, UDP 송수신 수, 오래된 UDP를 무시한 횟수가 표시됩니다. 패킷 내용은 `shared/protocol.py`와 양쪽 `network.py`에서 확인할 수 있습니다.

**전적 저장**

캐릭터는 실행할 때 지정한 `--name`으로 구분합니다. 승·무·패는 서버의 메모리 딕셔너리에 저장하고 모든 참가자의 대시보드에 표시합니다. 같은 서버가 실행 중이면 클라이언트를 종료하고 같은 이름으로 다시 접속해도 전적을 이어갑니다. 동시에 접속한 참가자는 서로 다른 이름을 사용해야 합니다.

서버를 종료하면 전체 전적이 사라집니다. 현재 요구사항에는 데이터베이스 연결이나 파일 저장이 필요하지 않습니다. 향후 서버 재시작 후에도 전적을 보관하려면 JSON 파일 또는 Python 기본 모듈인 `sqlite3`로 저장할 수 있습니다. SQLite를 사용하면 별도 데이터베이스 서버 없이 파일 하나로 보관할 수 있습니다.

**파일 역할**

```text
main.py                 서버/클라이언트 실행 선택
server/main.py          서버 게임 루프와 통신 이벤트 연결
server/network.py       TCP 접속, 수신 버퍼, UDP 세션과 순번 처리
server/game.py          체력, 이동, 발사, 충돌, 아이템, 판정, 메모리 전적
client/main.py          Pygame 입력, 게임 화면, 전적 대시보드
client/network.py       TCP 입장·이벤트, UDP 입력 전송·상태 수신
shared/protocol.py      공통 상수, JSON과 TCP 길이 헤더
requirements.txt        클라이언트 의존성
tests/test_game.py      피해량·아이템·무승부·재경기·전적 검증
tests/test_network.py   실제 로컬 TCP/UDP 통신과 메시지 복원 검증
```

**개발 검증과 Agentic AI 활용**

Codex를 사용해 제공된 네 가지 소켓 예제를 읽고, 통신과 게임 판정의 역할을 나눠 구현하고, 테스트를 실행하며 실패 원인을 수정했습니다. 테스트는 기본 모듈 `unittest`로 실행합니다.

```cmd
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

검증에는 일반 총알 10회 명중 후 승패 확정, 강화 피해량 15와 효과 만료, 아이템 재생성, 동시 사망과 시간 초과 무승부, 중복 재경기 요청, 이탈 패배와 이름 재접속, TCP 메시지 분할·결합, 실제 두 클라이언트의 TCP/UDP 경기, 잘못된 UDP 토큰과 오래된 순번 거부가 포함됩니다.

자동 테스트에서는 TCP 메시지가 나뉘어 도착하는 경우와 잘못된 UDP 토큰·순번을 검사하고, 실제 로컬 소켓으로 경기를 진행합니다. Agentic AI를 사용해 계획한 검증을 실행하고, 실패 원인을 찾아 수정한 후 재검증했습니다. 테스트 과정에서 통신 테스트의 실행 시간이 UDP 상태 전송 주기보다 짧아 수신을 확인하지 못한 사례를 찾아 테스트 대기 시간을 조정했습니다.

Pygame 화면 검증은 헤드리스 환경에서 대기·경기·종료 상태를 렌더링하고 입력·종료 루프를 점검하는 방식으로 진행했습니다. 사용자 테스트에서는 서버 PC의 Wi-Fi 연결과 다른 PC의 유선 LAN 연결을 이용한 실제 접속을 확인했습니다. 이 과정에서 발견한 Windows 방화벽 충돌과 해결 방법을 위 실행 절차에 기록했습니다.

**GitHub 제출에 포함할 파일**

게임 소스, `README.md`, `requirements.txt`, `tests/`를 저장소에 포함합니다. `.venv/`, `__pycache__/`, `*.pyc`는 로컬 실행 과정에서 생성되므로 `.gitignore`로 제외할 수 있습니다. 각 PC의 방화벽 규칙과 서버 메모리에 있는 전적은 해당 실행 환경에서 관리합니다.

**참고 자료**

- 소켓 생성과 TCP 메시지 경계 처리. [Python Socket Programming HOWTO](https://docs.python.org/3/howto/sockets.html)
- Pygame 창의 매 프레임 입력 처리. [Pygame 이벤트 문서](https://www.pygame.org/docs/ref/event.html)
- 방화벽 규칙의 생성·수정·비활성화. [Microsoft netsh advfirewall 문서](https://learn.microsoft.com/en-us/windows-server/administration/windows-commands/netsh-advfirewall)
