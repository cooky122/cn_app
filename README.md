# TCP/UDP 1vs1 Shooting Game

A top-down, one-on-one shooting game with a Python server and Pygame clients. The server determines movement, firing intervals, bullet collisions, damage, item pickups, and match results. Players are displayed as circles.

This computer networking project combines reliable event delivery over TCP with periodic real-time state updates over UDP. The interface displays communication counters for both protocols and each player's win/draw/loss record. Development included implementation, test execution, failure analysis, and fixes with Codex.

**Game Rules**

- A match starts when two players have joined over TCP and established UDP communication.
- Each player starts with 100 health. Normal bullets deal 10 damage.
- One item spawns at the start of each match, followed by one every 10 seconds in a random free location across the map, regardless of whether earlier items have been collected. Item types are also random. Uncollected items disappear after 30 seconds. The interface shows the time until the next spawn.
- The yellow item increases damage by 50% (10 to 15). The green item increases the firing rate by 50% (4 to 6 volleys per second, reducing the interval from 0.25 to approximately 0.167 seconds). The purple item fires three bullets: one in the aiming direction and two at 45 degrees to either side. Each bullet collides with cover independently and retains the damage it had when fired.
- Each effect lasts 8 seconds. Different effects can be active together. Collecting the same type again refreshes that effect to 8 seconds without increasing its strength. All effects reset when a rematch starts.
- Reducing the opponent's health to 0 wins the match. The normal firing interval is 0.25 seconds.
- The match is a draw if both players are defeated during the same server update or the 120-second time limit expires. A timeout is a draw regardless of remaining health.
- Disconnecting during a match, or having no communication for 10 seconds, results in a loss for that player and a win for the opponent. Leaving before a match starts does not affect records.
- After a match ends, both players can press R to start a rematch with health and items reset.
- The first player to join becomes the host and can use the map buttons at the top of the screen while waiting or after a match. The available sizes are Small (1200×800), Medium (1800×1200), and Large (2400×1600). Medium is 1.5 times Small in both width and height; Large is twice Small in both dimensions. Medium is the default. The selected map starts automatically once the second player's connection is ready.
- Both players use the same selected map, and its size cannot change during a match. Changing maps after a match clears existing rematch votes, so both players must press R again. If the host leaves, the remaining player becomes the host.
- Crates and short walls are placed randomly at the start of every match. Larger maps have more structures, and each rematch generates a new layout. Structures are indestructible cover that blocks player movement and both players' bullets.
- Starting positions have clear space around them, and passages remain between structures and along map edges. Items spawn with enough clearance to be approached without overlapping structures. The server determines structures, collisions, item spawns, pickups, and effects, and sends the same state to both players.

Effect duration (`BOOST_DURATION`), spawn interval (`ITEM_SPAWN_INTERVAL`), uncollected item lifetime (`ITEM_LIFETIME`), match duration, simultaneous defeat, and disconnect rules are implementation defaults. Game values and ports can be adjusted in `shared/protocol.py`.

**Requirements and Installation**

The verified environment is Windows, Python 3.12.6, and Pygame 2.6.1. Clients require a desktop environment capable of displaying a game window. The commands below are for Windows Command Prompt (CMD).

On each PC, clone the GitHub repository or download and extract its ZIP archive. Run the following commands from the project root containing `main.py` and `requirements.txt`. If you already have a working `.venv`, you can skip creating it.

```cmd
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

Pygame is the external dependency used for graphics and input. Networking, JSON handling, game rules, and the test runner use Python's standard library; client rendering tests also use Pygame. These commands invoke the virtual environment's Python directly, so activating the environment is unnecessary.

**Running on One PC**

Open three CMD windows in the project root. In the first window, start the server and leave it running.

```cmd
.\.venv\Scripts\python.exe main.py server
```

In the second window, start Player1.

```cmd
.\.venv\Scripts\python.exe main.py client --name Player1
```

In the third window, start Player2.

```cmd
.\.venv\Scripts\python.exe main.py client --name Player2
```

Each client opens a separate game window. When `--host` is omitted, the client connects to `127.0.0.1`, the local PC. Stop the server with Ctrl+C.

You can also run the server and client as `python -m server.main` and `python -m client.main --name Player1`. Use the virtual environment's Python with Pygame installed for these commands as well.

An initial map size can be specified when starting the server. The `--map-size` option accepts `small`, `medium`, or `large`. Clients do not need a map option. Small uses a fixed camera that shows the whole map. Medium and Large retain Small's zoom and field of view while the camera follows the local player at the center of the game view. The player remains centered even at map edges, with the area outside the map shown in a darker color. Movement speed and damage are the same for all sizes.

```cmd
.\.venv\Scripts\python.exe main.py server --map-size large
```

**Running on Different PCs**

Both PCs must be on a LAN that allows communication between them. Wi-Fi and wired Ethernet can be used together when connected through the same router. Complete the installation steps on both PCs.

1. On PC 1, which will run the server, run `ipconfig`. Find the IPv4 address under the Wi-Fi adapter if using Wi-Fi, or the Ethernet adapter if using a wired connection.
2. Start the server on PC 1, then open another CMD window there and start Player1. Use the same commands as in the single-PC instructions.
3. On PC 2, start Player2 with PC 1's IPv4 address specified by `--host`.

The address `192.168.0.10` below is an example. Replace it with the actual IPv4 address of PC 1.

```cmd
.\.venv\Scripts\python.exe main.py client --host 192.168.0.10 --name Player2
```

By default, the server binds to `0.0.0.0` to accept connections through its IPv4 interfaces. Clients must use the server PC's actual IPv4 address. If that address changes, update the client's `--host` argument.

**Windows Firewall on the Server PC**

Firewall rules are stored separately on each Windows PC. Downloading the project from GitHub provides the source and dependency list; firewall settings must be applied on the server PC itself.

Allow inbound TCP 5000 and UDP 5001 on the server PC. The examples below restrict access to PC 2's IPv4 address. Replace `192.168.0.20` with PC 2's actual Wi-Fi or Ethernet IPv4 address. Run these commands in **an administrator CMD window on PC 1, the server PC**.

First, check whether rules with these names already exist.

```cmd
netsh advfirewall firewall show rule name="CN Game TCP 5000" verbose
netsh advfirewall firewall show rule name="CN Game UDP 5001" verbose
```

If they do not exist, create them. `add rule` creates enabled rules.

```cmd
netsh advfirewall firewall add rule name="CN Game TCP 5000" dir=in action=allow protocol=TCP localport=5000 remoteip=192.168.0.20 profile=any
netsh advfirewall firewall add rule name="CN Game UDP 5001" dir=in action=allow protocol=UDP localport=5001 remoteip=192.168.0.20 profile=any
```

If the rules already exist, update the allowed address and enable them with the commands below. Repeating `add rule` can create duplicate rules with the same name.

```cmd
netsh advfirewall firewall set rule name="CN Game TCP 5000" new remoteip=192.168.0.20 enable=yes
netsh advfirewall firewall set rule name="CN Game UDP 5001" new remoteip=192.168.0.20 enable=yes
```

`profile=any` applies to public, private, and domain profiles. Specify the connecting PC's IP address accurately. After testing, stop the server and disable the two rules. The allowed address in these rules is PC 2's address, which connects to the server; it is different from the server address used by the client's `--host` option.

```cmd
netsh advfirewall firewall set rule name="CN Game TCP 5000" new enable=no
netsh advfirewall firewall set rule name="CN Game UDP 5001" new enable=no
```

The game identifies players by name and sends messages and session tokens as JSON. Encryption and account authentication would require additional implementation. Use a trusted router or personal hotspot for demonstrations.

**When a Python Block Rule Overrides an Allow Rule**

In Windows Firewall, an explicit block rule takes precedence over an overlapping allow rule. During testing on two PCs, public-profile rules blocking all TCP and UDP ports for `python.exe` conflicted with the game's allow rules and caused connection timeouts. Excluding the game ports from the applicable Python block rules allowed the other PC to connect. See [Microsoft's firewall rule precedence documentation](https://learn.microsoft.com/en-us/windows/security/operating-system-security/network-security/windows-firewall/rules).

Follow these steps on **PC 1, the server PC**, with the game server running. These instructions use English Windows interface labels; localized Windows installations show their translated equivalents.

1. **Open the firewall console as administrator.** Open Start, search for `cmd`, right-click **Command Prompt**, select **Run as administrator**, and approve the Windows prompt. Enter:

   ```cmd
   wf.msc
   ```

   The **Windows Defender Firewall with Advanced Security** console opens. See [Microsoft's console access instructions](https://learn.microsoft.com/en-us/windows/security/operating-system-security/network-security/windows-firewall/configure).

2. **Identify the server's actual Python executable.** In the administrator CMD window, find the process ID in the last column of the server's TCP `LISTENING` entry:

   ```cmd
   netstat -ano | findstr /C:":5000" /C:":5001"
   ```

   Replace `12345` below with that process ID, then run:

   ```cmd
   powershell -NoProfile -Command "Get-CimInstance Win32_Process -Filter 'ProcessId=12345' | Select-Object ProcessId,ExecutablePath,CommandLine | Format-List"
   ```

   Record `ExecutablePath` and confirm that `CommandLine` belongs to this project's server. A virtual environment can launch a process whose executable is in the base Python installation. Use the observed path when comparing firewall rules. The command uses [Get-CimInstance](https://learn.microsoft.com/en-us/powershell/module/cimcmdlets/get-ciminstance) to inspect the running process.

3. **Check the active network profile.** In the same CMD window, run:

   ```cmd
   powershell -NoProfile -Command "Get-NetConnectionProfile | Select-Object InterfaceAlias,NetworkCategory"
   ```

   Find the Wi-Fi or Ethernet adapter used to connect to PC 2. Note whether it is `Public`, `Private`, or `DomainAuthenticated` (the firewall's Domain profile). This is a read-only check using [Get-NetConnectionProfile](https://learn.microsoft.com/en-us/powershell/module/netconnection/get-netconnectionprofile).

4. **Locate candidate inbound block rules.** Select **Inbound Rules** in the console's left pane. Click the **Name** column heading to group similarly named rules, then look for `python.exe` or Python-related names. Check **Enabled**, **Action**, and **Profile**. A relevant rule is enabled, blocks connections, and applies to the active profile. Several rules can share a name, so inspect each candidate separately.

5. **Confirm the rule before editing it.** Double-click a candidate, or right-click it and select **Properties**. Check these tabs and record the original settings:

   | Properties tab | What to confirm |
   |---|---|
   | **General** | **Enabled** is selected and the action is **Block the connection**. |
   | **Programs and Services** | **This program path** matches the server's observed `ExecutablePath`. |
   | **Advanced** | The selected profiles include the active network profile. |
   | **Protocols and Ports** | **Protocol type** is TCP or UDP, and **Local port** is **All Ports**. |

   Apply the ranges below only to matching TCP/UDP rules whose original local-port setting is **All Ports**. Existing narrower ranges or rules with another protocol need separate review.

6. **Change the local-port range.** In **Protocols and Ports**, keep **Protocol type** unchanged. Under **Local port**, change **All Ports** to **Specific Ports**, then enter the corresponding range below. Leave **Remote port** and the other properties unchanged. The action remains **Block the connection**.

| Python block rule | Value to enter under Local port / Specific Ports | Game port excluded from blocking |
|---|---|---|
| TCP | `1-4999,5001-65535` | TCP 5000 |
| UDP | `1-5000,5002-65535` | UDP 5001 |

For example, the TCP range blocks ports 1-4999 and 5001-65535, leaving 5000 outside this rule. For inbound traffic, **Local port** refers to the server's listening port; PC 2's source port is the remote port. Use the server's configured ports if you changed the defaults.

7. **Save and repeat for matching rules.** Click **Apply**, then **OK**. Repeat for the corresponding UDP rule and any other applicable duplicate block rules. A remaining overlapping block rule can still prevent the connection.

8. **Verify the game allow rules and reconnect.** In **Inbound Rules**, find `CN Game TCP 5000` and `CN Game UDP 5001`. Confirm that they are enabled, use **Allow the connection**, specify the correct local ports, and have PC 2's actual IPv4 address under **Scope → Remote IP address**. The preceding section contains the commands to create or update these rules. Removing the block-rule overlap allows these permissions to take effect; other existing firewall rules still apply.

   From PC 2, test TCP with the server PC's actual address:

   ```cmd
   powershell -Command "Test-NetConnection 192.168.0.10 -Port 5000"
   ```

   `TcpTestSucceeded : True` confirms TCP connectivity only. Then start Player2 and check that `UDP ready` completes and movement/state updates work in the game.

9. **Restore the original settings after testing if needed.** For each modified block rule, reopen **Properties → Protocols and Ports**, restore the recorded original **Local port** setting (for this procedure, **All Ports**), and click **Apply → OK**. Disable the temporary game allow rules with the commands in the preceding section. The block-rule change applies to programs using the same Python executable path, so retain a record of every rule you modified.

**Connection Troubleshooting**

When the server starts, CMD displays a log similar to this:

```text
2026-11-28 20:00:00,000 TCP ('0.0.0.0', 5000), UDP ('0.0.0.0', 5001)
```

While the server is running, enter the following in another CMD window on PC 1.

```cmd
netstat -ano | findstr /C:":5000" /C:":5001"
```

If the ports are open, the output should look like the following. The process ID in the final column can change between runs.

```text
TCP    0.0.0.0:5000    0.0.0.0:0    LISTENING    12345
UDP    0.0.0.0:5001    *:*                       12345
```

To check TCP connectivity from PC 2's CMD, invoke PowerShell as follows. Replace the example address with the server PC's actual IPv4 address.

```cmd
powershell -Command "Test-NetConnection 192.168.0.10 -Port 5000"
```

| Symptom | What to check |
|---|---|
| `WinError 10061` | Check that the server is running and the server IPv4 address and TCP port match. Specify `--host` when connecting from another PC. |
| `timed out` or `TcpTestSucceeded : False` | Check firewall allow/block rules, the allowed client IP, router guest-network or client-isolation settings, VPNs, and security policies. |
| TCP connects but `UDP ready` does not complete, or state updates are delayed | Check UDP 5001 access and Python's UDP block rules. |
| `Room is full` | Check the existing game windows and whether earlier clients have exited. |
| `Name is already in use` | Choose a different `--name` from connected players. |

**Changing Ports and Controls**

If the default ports are already in use, change them as follows. The server supplies its UDP port in the TCP welcome response. Update the firewall allow rules and conflicting block-rule port ranges to match the new ports as well.

```cmd
.\.venv\Scripts\python.exe main.py server --tcp-port 6000 --udp-port 6001
```

```cmd
.\.venv\Scripts\python.exe main.py client --host 192.168.0.10 --tcp-port 6000 --name Player2
```

| Input | Action |
|---|---|
| WASD or arrow keys | Move |
| Mouse | Aim |
| Hold the left mouse button | Fire continuously |
| R | Vote for a rematch after the match ends |
| Map buttons at the top | Host selects the map while waiting or after a match |
| Mouse wheel | Scroll the scoreboard |
| ESC or close the window | Exit the client |

When running two windows on one PC, click the window you want to control. Unfocused windows stop sending movement and firing input.

**Protocol Behavior**

The supplied TCP examples' `bind → listen → accept` and `connect → send/recv` flows, together with the UDP examples' `sendto/recvfrom` flows, form the basis of the game's ongoing communication.

| Transport | Data | Behavior |
|---|---|---|
| TCP 5000 | Named entry, player ID and session token, lobby, match start/end, records, map selection, and rematch requests | Maintains a connection and exchanges UTF-8 JSON with a 4-byte length header. Receive buffers reconstruct fragmented or combined messages, and send buffers handle partial writes. |
| UDP 5001 | Movement direction, aiming direction, and firing-button state | Clients send input at a target rate of 30 times per second, including player ID, session token, match ID, and sequence number. |
| UDP 5001 | Positions, health, bullets, structures, items, effects, and remaining time | The server sends its current state at a target rate of 20 times per second. Clients ignore stale sequence numbers. |

The server targets 60 simulation updates per second, with input and state transmission targeting 30 and 20 times per second respectively. Actual rates depend on the execution environment and scheduling. Clients send their intended movement and firing state; the server calculates actual positions and damage. If no new input arrives for 0.4 seconds, the server stops that player's movement and firing. New input and state updates replace earlier UDP messages. Match results and records are also delivered over TCP.

Counters at the bottom of the screen show TCP messages received, UDP packets sent and received, and stale UDP updates ignored. Packet formats are defined in `shared/protocol.py` and the two `network.py` files.

**Record Storage**

Players are identified by the `--name` supplied at launch. Wins, draws, and losses are stored in the server's in-memory dictionary and displayed in every player's scoreboard. While the same server process is running, a client can exit and reconnect under the same name to retain its record. Players connected at the same time must have different names.

All records disappear when the server stops. The current requirements do not need a database connection or file storage. To preserve records across server restarts in the future, JSON files or Python's built-in `sqlite3` module could be used. SQLite can store records in a single file without a separate database server.

**File Responsibilities**

```text
main.py                 Select server or client mode
server/main.py          Server game loop and network-event handling
server/network.py       TCP connections, receive buffers, UDP sessions and sequences
server/game.py          Health, movement, firing, collisions, items, results, in-memory records
client/main.py          Client options, connection setup, and app launch
client/app.py           Pygame window, input, network polling, and frame-update loop
client/rendering.py     Arena, players, items, buttons, scoreboard, and screen drawing
client/camera.py        Fixed zoom, following camera, and screen-coordinate transforms
client/network.py       TCP entry/events, UDP input sending, and state receiving
shared/protocol.py      Shared constants, JSON encoding, and TCP length headers
requirements.txt        Client dependencies
tests/test_game.py      Damage, items, draws, rematches, and records
tests/test_network.py   Real local TCP/UDP communication and message reconstruction
tests/test_client.py    Fixed zoom, camera tracking, rendering, mouse aim, and map buttons
tests/test_obstacles.py Random layouts, passages, cover collisions, and item placement
tests/test_items.py     Map-wide periodic spawning, item effects, expiry, and 45-degree shots
```

**Development Validation and Agentic AI Use**

Codex was used to read the four supplied socket examples, separate networking from game rules, implement the game, run tests, investigate failures, and apply fixes. Tests use Python's built-in `unittest` runner.

```cmd
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

Validation covers victory after ten normal hits, boosted damage of 15 and effect expiry, periodic map-wide item spawning and disappearance, firing-rate changes from 4 to 6 volleys per second, 45-degree side shots and independent cover collisions, simultaneous effects and same-type duration refreshes, simultaneous defeat and timeout draws, duplicate rematch requests, disconnect losses and name-based reconnection, TCP fragmentation and coalescing, real two-client TCP/UDP matches and item synchronization, invalid UDP tokens, and stale sequence numbers.

Automated tests check fragmented TCP messages and invalid UDP tokens and sequences, and run matches through real local sockets. Agentic AI was used to execute the planned validation, diagnose failures, apply fixes, and verify the results again. During testing, one network test ran for less time than the UDP snapshot interval and therefore did not observe a state packet; its wait duration was adjusted.

Pygame validation renders waiting, playing, and finished states in a headless environment and checks the input and shutdown loop. User testing confirmed a connection between a server PC on Wi-Fi and another PC on wired Ethernet. The Windows Firewall conflict found during that test and its resolution are documented above.

**Files to Include in the GitHub Submission**

Include the game source, `README.md`, `requirements.txt`, `tests/`, and `.gitignore`. The local environment and generated files (`.venv/`, `__pycache__/`, and `*.pyc`) are excluded by `.gitignore`. Each PC's firewall rules and the server's in-memory records belong to that execution environment.

**References**

- Socket setup and TCP message boundaries: [Python Socket Programming HOWTO](https://docs.python.org/3/howto/sockets.html).
- Pygame event handling: [Pygame event documentation](https://www.pygame.org/docs/ref/event.html).
- Creating, updating, and disabling firewall rules: [Microsoft netsh advfirewall documentation](https://learn.microsoft.com/en-us/windows-server/administration/windows-commands/netsh-advfirewall).
