<p align="center">
  <img src="beamdeck-icon.svg" alt="BeamDeck icon" width="96">
</p>

<h1 align="center">BeamDeck</h1>

<p align="center"><i>Videos, music and Android Auto on the screens and speakers of any car in BeamNG.drive</i></p>

<p align="center">
  <img src="https://img.shields.io/badge/BeamNG.drive-0.40-3b5bd6?style=for-the-badge" alt="BeamNG.drive 0.40">
  <img src="https://img.shields.io/badge/BeamMP-multiplayer-3b5bd6?style=for-the-badge" alt="BeamMP multiplayer">
  <img src="https://img.shields.io/badge/Linux-supported-3b5bd6?style=for-the-badge&logo=linux&logoColor=white" alt="Linux">
  <img src="https://img.shields.io/badge/Windows-supported-3b5bd6?style=for-the-badge&logo=windows&logoColor=white" alt="Windows">
  <img src="https://img.shields.io/badge/Android_Auto-USB_or_Wi--Fi-3b5bd6?style=for-the-badge&logo=android&logoColor=white" alt="Android Auto">
</p>

<p align="center">
  <a href="../../releases/latest/download/BeamDeck-Setup.exe"><img src="https://img.shields.io/badge/Windows-BeamDeck--Setup.exe-2ea043?style=for-the-badge&logo=windows&logoColor=white" alt="Download BeamDeck-Setup.exe for Windows"></a>
  <a href="../../releases/latest/download/BeamDeck-x86_64.AppImage"><img src="https://img.shields.io/badge/Linux-BeamDeck.AppImage-2ea043?style=for-the-badge&logo=linux&logoColor=white" alt="Download the BeamDeck AppImage for Linux"></a>
  <a href="../../releases/latest/download/RealRoutes-Auto.apk"><img src="https://img.shields.io/badge/Android-RealRoutes--Auto.apk-2ea043?style=for-the-badge&logo=android&logoColor=white" alt="Download the Real Routes app for Android Auto"></a>
</p>
<p align="center"><sub>BeamDeck for the computer with the game (Windows or Linux). The Android app is optional: it puts the Real Routes map on Android Auto.</sub></p>

<p align="center">
  <a href="#install"><b>Install</b></a> ·
  <a href="#features"><b>Features</b></a> ·
  <a href="#android-auto-setup"><b>Android Auto</b></a> ·
  <a href="#multiplayer-setup-beammp"><b>Multiplayer</b></a> ·
  <a href="#real-routes-setup"><b>Real Routes</b></a> ·
  <a href="#game-controls"><b>Game Controls</b></a> ·
  <a href="#troubleshooting"><b>Troubleshooting</b></a>
</p>

<p align="center">
  <img src="screenshots/game-android-auto.jpg" alt="Inside a car in BeamNG: Android Auto on the dashboard screen, with BeamNG's own map in place of Google Maps and a song playing" width="66%">
  &nbsp;
  <img src="screenshots/window-car-tab.png" alt="The BeamDeck window on its Car tab: car screens, car audio, bass shake, multiplayer sharing, voice chat and Android Auto controls" width="27%">
</p>
<p align="center"><sub>Left: Android Auto from a phone on a car's dash, with the game's map in the Maps pane.
Right: the BeamDeck window, Car tab.</sub></p>

BeamDeck has three parts: a small **helper** program, a **control window** (where things are picked and where the sound plays) and a **BeamNG mod** (it puts the picture on the car's screens and reports where the car and camera are, so the sound behaves like it comes from the car). An optional **relay** connects players on a BeamMP server.

## Install

> [!NOTE]
> BeamDeck is **its own window on your computer**, next to the game. It does **not** add an app to BeamNG's in-game UI apps list.

### Windows

1. Start BeamNG.drive once, if you never have, so that its user folder exists. Then close it.
2. Download **`BeamDeck-Setup.exe`** from the [Releases](../../releases) page and run it.
3. The setup is not code-signed, so Windows may say **"Windows protected your PC"**. Choose **More info → Run anyway**.
4. Tick **Android Auto** if you want your phone on the car's screen (this downloads Google's head unit and `adb`).
5. Open **BeamDeck** from the Start menu and follow [First Run](#first-run).

No Python, PowerShell, administrator rights or other tools are needed. The setup includes everything BeamDeck uses (ffmpeg, yt-dlp, which keeps itself up to date, Deno, offline speech and head tracking) and puts the game mod into BeamNG's folder. **To update**, press **Update** when the BeamDeck window offers a newer version (it checks the [Releases](../../releases) page, verifies the download and keeps your settings), or run the newer setup over the old one. An earlier `install.ps1` installation is taken over, and its settings are kept.

<details>
<summary><b>Optional on Windows: sound from other apps and from Android Auto</b></summary>

<br>

Install [VB-CABLE](https://vb-audio.com/Cable/), and copy NirSoft's [`svcl.exe`](https://www.nirsoft.net/utils/sound_volume_command_line.html) into `%LOCALAPPDATA%\BeamDeck` (paste that into Explorer's address bar). Keep your normal speakers or headphones as the default output device. Without these, everything else works; only **App sound** and Android Auto's sound are missing.

</details>

<details>
<summary><b>Windows from the source files</b> (for development; most players should use the setup above)</summary>

<br>

Download or clone this repository, then in PowerShell:

```powershell
winget install Python.Python.3.12 Gyan.FFmpeg yt-dlp.yt-dlp
cd "$env:USERPROFILE\Downloads\BeamDeck"      # the folder that holds install.ps1, not System32
powershell -ExecutionPolicy Bypass -File install.ps1                # add -AndroidAuto to download the head unit
```

Use Python from python.org (the `winget` line above), not the Microsoft Store one. `svcl.exe` goes into `%LOCALAPPDATA%\BeamDeck\app`.

</details>

### Linux

1. Start BeamNG.drive once, if you never have, so that its user folder exists. Then close it.
2. Download **`BeamDeck-x86_64.AppImage`** from the [latest release](../../releases/latest), put it where it should stay (for example `~/Applications`), and make it runnable and add it to the application menu:

   ```sh
   chmod +x BeamDeck-x86_64.AppImage
   ./BeamDeck-x86_64.AppImage --add-to-menu
   ```

3. Open **BeamDeck** from the menu (or run the file) and follow [First Run](#first-run).

The AppImage includes Python, ffmpeg, yt-dlp (which keeps itself up to date), Deno, offline speech and head tracking, and it puts the game mod into BeamNG's folder. It needs a Chromium-based browser (Edge, Chrome, Chromium, Brave or Vivaldi, installed as a normal package rather than Flatpak or Snap). **To update**, press **Update** in the window, then close and reopen BeamDeck.

| Option | Does |
| :--- | :--- |
| `--run-at-login` / `--no-run-at-login` | Keeps the helper running from login, so the tablet console and Live GPS work while the window is closed. Without it BeamDeck stops shortly after its window is closed |
| `--get-android-auto` | Downloads Google's head unit (and `adb`) for Android Auto |
| `--add-to-menu` / `--remove-from-menu` | The application menu entry; run `--add-to-menu` again after moving the file |

For some features the system's own tools are needed:

| For | Install |
| :--- | :--- |
| **App sound** | PipeWire or PulseAudio (`pactl`); `playerctl` for the song title |
| **Android Auto** | `Xvfb`, `xdotool`, `libc++`, and USB access to the phone (e.g. the `android-udev` rules) |

<details>
<summary><b>Linux from the source files</b> (for development, or other processors)</summary>

<br>

Needs Python 3, `ffmpeg`, `yt-dlp` and `bsdtar` besides the tools above.

```sh
git clone <this repository> BeamDeck && cd BeamDeck
./install.sh                                   # helper, window, launcher, icon, user service, BeamNG mod, head unit
systemctl --user enable --now beamdeck         # start the helper now and at login
```

If BeamNG's user folder isn't found: `BEAMNG_USERFOLDER=/path/to/BeamNG.drive/current ./install.sh`.

</details>

Both the AppImage and the installers find BeamNG's user folder, also a moved one (from `BeamNG.drive.ini`).

### First Run

1. Open **BeamDeck** from the Start menu or app menu. **Leave its window open while playing**, since the sound comes from it.
2. Start BeamNG (restart it if it was already running, so it loads the mod). The dot at the top right of the window turns green with the car's name once the game is connected.
3. **Settings** tab: add music folders, a Navidrome server, or a different browser or BeamNG folder if needed, then **Save**.
4. **Car** tab: turn on **Car screens** (the picture on the car's screens) and **Car audio** (the sound coming from the car instead of plainly from the speakers).
5. **Play** tab: paste a link and press **Play**, or pick music in the **Music** tab.

**TV prop (optional):** in BeamNG's vehicle selector, pick **TV** and its **BeamDeck** configuration. With **Car screens** on, it shows the same as the car's screen.

## Features

### Car Screens

* **Videos:** paste a YouTube (or any yt-dlp supported) link or a file path. Links stream within seconds; **Save** keeps a copy, and the **Files** button opens the saved videos' folder (to delete them, for example).
* **Any screen:** dashboard and infotainment screens of any car that has them, and the windscreen BeamNavigator accessory. Screens are found from each car's own configuration; nothing per car is hard-coded.
* **Now playing card** with title, artist, progress and cover when music is playing.
* **Dims with the headlights**, and Android Auto switches to its night theme.

### Music

* **Local library** (any folders), **Navidrome**, or **App sound**: any program's audio (Spotify, a browser, a music player) picked from a list and played through the car.
* Queue, shuffle, previous / next, and a now-playing bar at the bottom of the window.

### Car Audio

Everything BeamDeck plays (videos, the music library, Navidrome, **App sound** and Android Auto's own music and navigation voice) goes through the same car-speaker effect, worked out about 20 times a second from where the camera is and what the car looks like.

| Where the camera is | How it sounds |
| :--- | :--- |
| **Inside the car** (any interior camera) | Clear, like the door speakers: full range with a little extra low end, slightly panned to the car's centre |
| **Outside, car closed** | Muffled through the body (high frequencies cut, more so further away), with a boomy low end, quieter with distance and panned to where the car is |
| **Outside, door open or window broken** | Opens up towards the interior sound: an opening on the listener's side counts fully, the far side less; a broken window counts about 84% of an open door, and several openings add up |
| **Walking away** | The music stays in the car that was left (walking mode and, in multiplayer, spectating never move it), like a parked car with the stereo on |
| **Car audio off** | Plain stereo sound, the same everywhere, for third-person play or headphones without the effect |

* **Smooth:** changes glide over a fraction of a second, so opening a door or walking around the car never clicks or jumps.
* **Volume:** the slider in the window, or the **music volume** game controls (shown on screen); remembered between sessions.
* **Pause with game:** optional, pauses BeamDeck's player while the game is paused.
* **Any car:** doors, lids and windows are found from each car's own parts (door latches, glass break groups), so modded cars work too.

#### Other Sound Sources

* **BeamDeck TV:** when the camera is nearer a BeamDeck TV than the car (and not inside the car), the sound comes from the TV instead: clear, never muffled, quieter with distance and panned to it. It plays from one place at a time, never both.
* **Other players' cars (BeamMP):** each car plays its owner's music through the same effect (muffled from outside, louder with their doors or windows open on the listener's side), plus **Doppler**: higher and faster as a car approaches, lower as it drives away (kept within real car speeds, about ±12%).
* **Voice chat (BeamMP):** voices come from where each player is, in a car or on foot, and are never muffled by cars or doors: full volume within 2 m, half at about 12 m, silent past 90 m. Their own volume control and game controls.

#### Bass Shake

Heavy bass physically moves the car: the doors flex in and out and lids buzz (about 12 Hz), and on big hits the body bounces and rocks (about 3 Hz). It only reacts to real bass (a gate ignores quiet or mid-range music), follows the strength slider in the **Car** tab (0 turns it off), and works on any car with doors or a body to move. On BeamMP, players who share music also see each other's cars shake: each BeamDeck measures the bass from the stream it is playing, and the strength follows the sender's slider while their screen is shared (0 on your own slider turns it off). With head tracking on, the driver figure in your car turns its head with yours, and other BeamMP players with the mod see it.

### Android Auto

* The phone's **Android Auto on the car's screen**, through Google's Desktop Head Unit. **USB** by default (no developer mode needed), or **Wi-Fi** through the head unit server.
* **Click the dash to tap:** a two-pass set-up (four corners from two camera positions) ties taps to the screen itself, so any camera angle works afterwards.
* **Game map** over the Maps pane: BeamNG's own map at the car's position, following wherever Maps sits in Android Auto's layout (left, right, full screen), day and night. The real map is never shown on the car.
* Its music and navigation voice play through the car, like any other source.
* **Android phones only, no Apple CarPlay:** CarPlay only connects to head units that contain Apple's authentication chip (from Apple's MFi programme), which a PC can't provide, so an iPhone can't connect to a software head unit like this one. iPhone users can still use everything else, including **App sound** for music.

### BeamMP Multiplayer

* **Everyone's car plays their own music**, positioned and muffled the same way, with **Doppler** when cars pass.
* **Shared screens:** each player's car screen (video, Android Auto with the game map, or now playing) shows on their car in the other players' games.
* **Proximity voice chat:** players hear each other from where they are (in a car or on foot), quieter with distance, never muffled. Voice activation or push to talk, with a microphone picker and sensitivity meter.
* Built to stay in sync: reconnects, freezes and song changes rebuild cleanly, and a listener that can't join a stream asks for a fresh one.

### BeamDeck TV

* The TV prop gets a **BeamDeck** configuration: it shows the same as the car screen, and when the camera is nearer the TV than the car, the sound comes from the TV, clear and positioned.

### Real Routes

Driving jobs inside BeamDeck, on **BeamNG.Earth** (real streets) or any regular map, run from a tablet, phone or second screen.

**Bus**
* Drive real transit routes from a GTFS feed (OC Transpo by default): stops, timetable, passengers getting on and off, stop requests, a score for timekeeping and comfort, and the bus's destination signs.
* On regular maps that come with bus lines (West Coast USA, East Coast USA, Italy, Utah, Jungle Rock Island), the map's own lines are offered, so BeamNG.Earth isn't needed. Timetables are worked out from each line's length, with a bus every 15 minutes.

**Rides**
* A ride-share shift: riders, alone or in groups of two or three, ask for trips and rate the pickup time, trip time, smoothness and safety.
* Long runs and airport runs, surge fares at rush hour and late at night, and now and then a rider changes destination on the way.
* **Emergency riders** only care about getting there fast. The tablet and Android Auto maps switch to an emergency mode with a flash, a banner, the route in red and red and blue light at the edges. (Preview it by adding `#demo-emergency` to the console's address.)
* Going offline shows a summary of the shift. Fares, tips, history, a day-by-day record and a driver profile are kept between sessions.

**Freight**
* Trucking jobs from a job board, in the style of Euro Truck Simulator: local, regional and long-haul jobs between real towns (the Ottawa to Toronto corridor and every town on the 416 and 401 are built in), themed scenarios such as the 450 km Ottawa to Toronto Express, and a planner for your own route.
* A job starts a short drive from the pickup (or at it): stop in the pickup area to load, stop at each drop to unload. The clock starts once the truck is loaded.
* Any truck the game has, stock or mod, spawned with a trailer that fits its hitch or loaded with its own built-in load (pipes, planks, marble, pallets, rocks, tanker liquids).
* Pay depends on smooth driving, speeding and time. Fines, cargo damage and lateness can each be switched off, and the clock stops while the game is paused.
* **Multiplayer:** a shared job board, **convoys** with a four-letter code (5% more pay per extra driver, up to 20%), a list of drivers online, meet-up routes and a radio. It needs the [freight hub](#5-run-the-relay).
* **Truck control panel:** map and directions beside live gauges, with the truck's own controls (retarder, engine brake, parking brake, cruise control, differential locks, transfer case, lift axle, couplers, trailer air, dump bed, mixer and a **PTO** slider). Only the controls the truck has are shown.

**For every mode**
* **Directions and speech:** turn-by-turn prompts, next-stop announcements and riders' own voices, spoken through the car's sound, by the phone or by the tablet.
* **Riders you can see:** 100 built-in people plus anyone you add with a name and picture. They wait at the roadside and sit in the car; any seat can also be filled by hand.
* **Android Auto app:** the same map, route and directions on the car's dash, in step with the tablet.

See [Real Routes Setup](#real-routes-setup).

### Head Tracking

A webcam turns the in-game view as you turn your head, in any vehicle. Start it from the person icon in the Real Routes console, using the PC's camera (also from the tablet) or the device's own. The picture never leaves your own devices.

**Xbox 360 Kinect (Linux):** with a Kinect picked as the camera, its depth sensor measures where the head is instead of guessing it from the size of the face, so turning the head does not count as leaning. When the face is turned too far to be seen, the view is held for a few seconds instead of returning to the centre. The Kinect tilts itself to find the face and switches to infrared in a dark room; both can be changed under **Kinect** in the head tracking settings. It needs `tacet_kinect.py` and libfreenect in `~/.local/share/tacet-hands`; without them the Kinect works as an ordinary webcam.

### Light on the Game

* Car screens get pictures only when they change, nearby TVs at most 15 times a second (the 2 nearest within 60 m), and everything heavy (downloads, video, Android Auto capture, audio) runs in the helper and the window, outside the game.

## Android Auto Setup

Android phones only; Apple CarPlay isn't possible (see [Android Auto](#android-auto) above). First get the head unit: on Windows tick **Android Auto** in the setup (run it again if you skipped it); on Linux run the AppImage once with `--get-android-auto` (from source, `./install.sh` downloads it).

> [!TIP]
> The Windows setup keeps `adb` in BeamDeck's folder. Wherever a step below says `adb`, type `& "$env:LOCALAPPDATA\BeamDeck\platform-tools\adb.exe"` in PowerShell instead.

**USB (default, no developer mode):**

1. On the phone: **Android Auto settings → Previously connected cars → ⋮ → Add new cars to Android Auto** must be on.
2. Plug the phone in by USB and turn on **Car → Android Auto** in the BeamDeck window. The phone switches to car mode and a window titled **Android Auto - Desktop Head Unit** opens (on Windows, keep it visible somewhere on screen; BeamDeck copies its picture).
3. **Windows only, once per PC:** in car mode the phone appears as USB ID `18D1 2D01`, which Windows binds to the wrong driver. Run `adb kill-server`, turn Android Auto on in BeamDeck, then in **Zadig** (Options → List All Devices, untick "Ignore Hubs or Composite Parents") pick the composite device `18D1 2D01` (current driver `usbccgp`), choose **WinUSB** and **Replace Driver**. Unplug, replug, and turn Android Auto off and on. Normal phone USB (file transfer, charging) is unaffected, since that's a different USB ID. To undo it: **Device Manager → Universal Serial Bus devices →** the phone's entry **→ Uninstall device**, tick "Attempt to remove the driver", and replug.
4. **Set up the screen once per car model:** sit in the car, press **Car → Set up screen**, click the screen's four corners in the game, move the camera a little (W/S), and click the four corners again. Clicking the car's screen then taps Android Auto.
5. **Car → Game map** puts BeamNG's map over Google Maps.

**Wi-Fi (optional; the phone and PC on the same network):**

1. Have `adb`: it comes with the Windows setup's **Android Auto** option; on Linux install the `android-tools` package. (Windows from source: `winget install Google.PlatformTools`, then **restart the PC**.)
2. Phone, once: **Settings → About phone →** tap **Build number** 7 times (developer options), then **Developer options → Wireless debugging → Pair device with pairing code**, and on the PC run `adb pair <phone-ip>:<pairing-port>` with the 6-digit code.
3. Phone, once: **Android Auto settings →** tap **Version** 10 times (Android Auto's developer mode).
4. BeamDeck: **Settings → Android Auto → Phone connection: Head unit server**, then **Save**.
5. Each time: turn on Wireless debugging, run `adb connect <phone-ip>:<port>` (the port on the phone's Wireless debugging screen changes each time), start **Android Auto settings → ⋮ → Start head unit server**, then **Car → Android Auto** in BeamDeck.

## Multiplayer Setup (BeamMP)

> [!IMPORTANT]
> Multiplayer needs **your own server**: a BeamMP server you control (the BeamDeck mod goes into its `Resources/Client` folder, so public servers run by others won't have it), and a machine to run the **relay** that every player can reach. Both can be the same machine: a home server, a VPS, or a PC that stays on while you play. Single player needs neither.

### 1. Choose the Server Machine

Any always-on Linux or Windows machine works; the BeamMP server and the relay are both light. The BeamMP server only syncs cars, and the relay passes on about 100 kbit/s per player sharing music, plus video frames while screens are shared and around 20 kbit/s while someone talks.

### 2. Make It Reachable

Every player needs to reach the machine on port **30814** (BeamMP, TCP and UDP) and **47140** (relay, TCP). Pick one:

* **Same home network:** use the machine's LAN address (e.g. `192.168.1.20`). Nothing else to set up.
* **[Tailscale](https://tailscale.com) (recommended for friends elsewhere):** install it on the server and on every player's PC, and share the server with them (or invite them to the tailnet). Use the server's Tailscale address (`100.x.y.z`). No router changes, and nothing is exposed to the internet.
* **Port forwarding:** forward TCP and UDP 30814 and TCP 47140 on the router to the server, and use the public IP. The relay has no password, so anyone who finds the port can listen in; Tailscale or a LAN is safer.

If the server has a firewall, allow those ports (e.g. `sudo ufw allow 30814` and `sudo ufw allow 47140/tcp`).

### 3. Set Up the BeamMP Server

1. Download **BeamMP-Server** for the server's system from its [releases page](https://github.com/BeamMP/BeamMP-Server/releases) into its own folder (e.g. `~/beammp-server`).
2. Get an **AuthKey**: sign in at [keymaster.beammp.com](https://keymaster.beammp.com) and create a key for the server.
3. Run the server once (`./BeamMP-Server` on Linux after `chmod +x BeamMP-Server`, or the `.exe` on Windows). It creates `ServerConfig.toml` and a `Resources` folder; stop it with Ctrl+C.
4. Edit `ServerConfig.toml`, section `[General]`:

   ```toml
   AuthKey = "your-key-from-keymaster"
   Name = "My BeamDeck server"
   Map = "/levels/italy/info.json"      # any map, e.g. /levels/west_coast_usa/info.json
   MaxPlayers = 8
   Port = 30814
   Private = true                       # hidden from the public server list; players use Direct Connect
   ```

5. Start it again and leave it running (for example in `tmux`/`screen` or as a systemd service on Linux).
6. Players join from the BeamMP launcher with **Direct Connect**: the server's address and port 30814.

### 4. Add BeamDeck to the Server

Build the game mod and put it in the server's `Resources/Client` folder:

```sh
./make-beammp-zip.sh                                          # builds beamdeck.zip
./make-beammp-zip.sh myserver:beammp-server/Resources/Client/ # or build and copy it there with scp
```

Nothing goes in `Resources/Server`. Restart the BeamMP server after adding or updating it; players download it when they join.

### 5. Run the Relay

The relay passes music, car screens and voice between players. It is a single Python script using only the standard library, in [`relay/`](relay). Copy the `relay` folder to the server, then either:

```sh
# with Docker (Linux: the docker package or get.docker.com; Windows: Docker Desktop)
cd relay
RELAY_BIND=0.0.0.0 docker compose up -d       # or one address only, e.g. the Tailscale IP: RELAY_BIND=100.x.y.z
```

```sh
# without Docker (needs Python 3); keep it running like the BeamMP server
cd relay
python3 beamdeck-relay.py                    # listens on port 47140; BEAMDECK_RELAY_PORT changes it
```

Check it from a player's PC: opening `http://<server-address>:47140/players` in a browser should show `[]` (nobody sharing yet).

**The freight hub.** The same `docker compose up -d` also starts the freight hub (`relay/freight-hub.py`, port 47141), which shares freight jobs, convoys and the radio between players. Without Docker, run `python3 freight-hub.py` (`BEAMDECK_HUB_PORT` and `BEAMDECK_HUB_DATA` change the port and data folder). Players don't need a second address: BeamDeck takes the hub from the music relay's address (the same machine, port 47141), or it can be typed in the Freight → Multiplayer tab. Check it with `http://<server-address>:47141/api/ping`, which answers `{"ok": true, ...}`. The hub only keeps what is happening now (drivers online, shared jobs, convoys, recent chat) in memory.

### 6. On Each Player's PC

1. [Install BeamDeck](#install) (the server only hands out the game mod; the sound is played by the BeamDeck window).
2. **Settings → Multiplayer → Music relay address:** `ws://<server-address>:47140` (just `<server-address>:47140` works too), **Save**, then **Test**: it should say "Connected".
3. **Car** tab: **Share my music**, **Share my screen** and **Voice chat** are on by default. **Settings → Multiplayer** has push to talk, the microphone and the voice sensitivity. Allow the microphone when the window asks, and use headphones for voice chat.
4. Click once anywhere in the BeamDeck window after opening it, then join the server.

**Sending BeamDeck to a friend:** Windows players only need the [setup file](#windows) and your relay address. To share your own copy of the source files instead, `./make-friend-zip.sh [output-folder] [ws://server-address:47140]` builds `BeamDeck-Windows.zip` (into `dist/` by default) with the relay address included.

## Real Routes Setup

### What Goes Where

| Device | What | From |
| :--- | :--- | :--- |
| PC | **BeamDeck** (helper, window and game mod) | This repository; see [Install](#install) |
| PC, optional | **BeamNG.Earth**, for real streets and real bus routes. Without it, Rides works on any regular map | [TecnaGamer/BeamNG.Earth](https://github.com/TecnaGamer/BeamNG.Earth) (its own app and mod; follow its instructions) |
| Tablet or any second screen | **The console**: nothing to install, it is a web page served by BeamDeck | See [The Tablet Console](#the-tablet-console) |
| Phone, optional | **Real Routes for Android Auto**: the map and directions on the car's dash | `RealRoutes-Auto.apk` on this repository's [Releases](../../releases) page, or built from `realroutes-auto/` |
| PC and phone, optional | **BeamNG.Earth Live GPS**: the phone's location follows the car on BeamNG.Earth | [Leopri2008/BeamNG.Earth-LiveGPS](https://github.com/Leopri2008/BeamNG.Earth-LiveGPS) (a PC script and a phone app) |

BeamNG.Earth and Live GPS are separate projects by other authors with their own licences; they are not included here and are downloaded from their own pages.

BeamDeck runs the Real Routes helper itself; the game side is part of the BeamDeck mod. The first time the console opens it offers to download and prepare the transit feed (set another feed with `routes_gtfs` and `routes_agency` in `config.json`).

### The Tablet Console

The console is a web page served by BeamDeck at `http://127.0.0.1:47130/routes/`. On the PC itself, open that address in a browser.

BeamDeck only listens on the PC, so another device needs the page passed on to it. Any address that ends up at `/routes/` works; the page uses relative links, so nothing in it needs to be changed. Two ways:

* **Tailscale** (PC and tablet in the same tailnet): `tailscale serve --bg --https=8447 http://127.0.0.1:47130/routes/`, then open `https://<pc-name>.<tailnet>.ts.net:8447` on the tablet. Only the console is passed on, not the rest of BeamDeck.
* **Home network:** a reverse proxy on the PC (Caddy, nginx) from a LAN port to the same address, and the firewall opened for that port.

The helper answers private and Tailscale addresses only, and it refuses requests that other web sites send to it. Only BeamDeck's own window can change BeamDeck's settings. In Chrome on the tablet, **⋮ → Add to Home screen → Install** makes it a full-screen app that keeps the screen awake.

| Part of the console | Does |
| :--- | :--- |
| **Bus** | Pick a route, direction and trip (own clock or real time), then drive: schedule deviation, next stop, stop request bell, doors and kneeling, stops list or map, and a summary at the end. On a regular map the list shows that map's own bus lines |
| **Rides → Drive** | Go online, accept or decline offers, the map with the route to the pickup or drop-off, and the rider's profile |
| **Rides → History / Profile** | Past trips with ratings and comments; earnings, rating, the driver's name and picture (upload one, or use one of your people), and a day-by-day table of rides, earnings, time online and bus trips |
| **Rides → People** | Add a rider with a name and a picture chosen on that device, remove one, and choose who asks for rides: everyone, only your own people, or only the built-in ones |
| **Rides → Seats** | Put any character in any seat, the driver's seat included. The car reloads in place (about a second) when a seat changes, so do it while stopped |
| **Freight → Jobs** | The job board for the market town (pick any town), filtered to what fits the selected truck, or by local, regional, long haul and scenarios. Take a job and the truck and trailer appear at the pickup |
| **Freight → Garage** | Every truck the game reports, with its specs and what it can carry (semi tractor, box, flatbed, tanker, dump, mixer, eye hitch for drawbar trailers, pickup or van). A mod truck that is misread can be corrected here. The star marks a favourite model |
| **Freight → Multiplayer** | Switch multiplayer on, set your driver name, see who is online and what they are hauling (with a **Route** button to meet up), open or join a convoy with its code, take a friend's job with **Take it too**, and talk on the radio. While driving, the speedometer pill at the bottom left shows your convoy mates' progress |
| **Freight → Plan / History** | Plan a route between any two towns with drops in the towns between them; past deliveries with pay, rating, cargo condition and time |
| **Freight (driving)** | The map with turn-by-turn directions, the job's drops, time left and cargo condition, live truck gauges and the truck control panel with the PTO slider |
| **Music bar** (bottom of every view) | What is playing, volume, previous, play / pause, next, and the time. Controls BeamDeck's player, the app picked under App sound, or the phone's music through Android Auto |
| **Speech** (speech-bubble button in the music bar) | Turn announcements, directions and riders' voices on or off, pick the announcer's voice, and choose where it speaks: **BeamDeck** (an offline voice on the PC, played through the car's sound), the **phone** (through Android Auto) or the **tablet** (tap the page once first, as browsers only speak after a touch). Automatic picks them in that order |
| **Head tracking** (person icon in the bottom bar) | Pick a camera, **Start tracking**, sit as you drive and **Recenter** (or **Alt+C**). From a tablet, choose a camera under **This computer (BeamDeck)** |

The console reloads itself when BeamDeck has a newer version of it, so a tablet that keeps it open picks up updates without a manual reload.

### The Android Auto App

`realroutes-auto/` is an Android app (Android 12 or newer) that puts the Real Routes map on Android Auto: the car's position, the route, pickup and drop-off pins and turn-by-turn steps, light with the headlights off and dark with them on.

1. Install it: download [`RealRoutes-Auto.apk`](../../releases/latest/download/RealRoutes-Auto.apk) (attached to every BeamDeck release) onto the phone and open it (allow the browser or file manager to install apps when asked). To build it instead: `cd realroutes-auto && ./gradlew installDebug` with the phone connected by USB (needs the Android SDK).
2. Open **Real Routes** on the phone and enter the console's address (the same one the tablet uses).
3. In **Android Auto settings**, tap **Version** ten times, then **⋮ → Developer settings → Unknown sources**, so Android Auto shows apps that didn't come from the Play Store.
4. Start Android Auto (in BeamDeck: **Car → Android Auto**) and open **Real Routes** from its app list.

**Updates:** from version 0.2.0 the app checks this repository's Releases when it opens (at most every 6 hours, or straight away with **Check for updates**) and offers new versions with **Update / Later / Skip this version**. The first update asks once for permission to install apps. Versions before 0.2.0 have no update check, so install 0.2.0 by hand.

Publishing a new version: raise `versionCode` and `versionName` in `realroutes-auto/app/build.gradle.kts`, build it, and attach the APK to a release tagged `v<versionName>-realroutes` (e.g. `v0.2.0-realroutes`). The app only picks up non-draft, non-pre-release releases with that tag ending, and the APK must be signed with the same key as the installed one, or Android refuses the update.

On BeamNG.Earth, the game's position can also be fed to the phone as its location with the [**Live GPS**](https://github.com/Leopri2008/BeamNG.Earth-LiveGPS) add-on: install its phone app, download its PC script, give the script's path under **Settings → Live GPS** in the BeamDeck window, and turn **Live GPS** on there; BeamDeck then runs the script.

### Riders' Pictures and Models

BeamDeck comes with 100 generic riders, shown as plain pictograms; no pictures or models of real people or characters are included. Everything else is the player's own and stays in the player's data folder (`~/.local/share/beamdeck/realroutes` on Linux, `%LOCALAPPDATA%\BeamDeck\realroutes` on Windows), outside the repository.

* **One person at a time:** **Rides → People** in the console. The picture is cropped on the device and saved as the person's round picture and roadside card. People with only a picture ride as BeamNG's own seat dummy.
* **A folder of pictures:** `python3 realroutes/make_avatars.py "<folder>"`, where the folder holds one sub-folder of pictures per person. It finds the face, crops a round picture and a roadside card for each (crop and resize only), and keeps an `@artist` in the file name as the credit. Needs `opencv-python` below version 5 and the `lbpcascade_animeface.xml` detector in `~/.cache/realroutes/`.
* **3D models (optional):** `realroutes/tools/` has the Blender scripts to pose a model you have the right to use (standing, and seated for the car) and export it for BeamNG: `rig.py` (poses with the model's own skeleton, or builds one), then `export_beamng.py`. The results go in `<data>/realroutes/models/<Name>/` and BeamDeck copies them into the game at start.

## Game Controls

Bound in BeamNG under **Options → Controls** (search "BeamDeck"). All are unbound by default.

| Control | Does |
| :--- | :--- |
| Play / pause, next song, previous song | BeamDeck's player while it plays; otherwise the phone's music through Android Auto |
| Music volume up / down | Everything BeamDeck plays, with an on-screen level |
| Voice volume up / down | Other players' voices |
| Push to talk | Hold to talk (when voice chat is set to push to talk) |
| Mute / unmute mic | Turns the microphone off or on |

## Troubleshooting

| Problem | Fix |
| :--- | :--- |
| Nothing new appears in BeamNG's UI apps | That is expected: open the **BeamDeck** window from the Start menu or app menu and keep it open while playing. |
| Windows: "Windows protected your PC", or antivirus holds the setup | The setup is not code-signed. **More info → Run anyway**; it is built from this repository by [GitHub Actions](.github/workflows/build.yml). |
| The window doesn't open, or the helper doesn't start (Windows) | `%LOCALAPPDATA%\BeamDeck\helper.log` (and `launcher.log` for source installs) show why. Include them when [reporting a problem](../../issues). |
| `The argument 'install.ps1' to the -File parameter does not exist` | PowerShell is in the wrong folder (often `System32`). Use [the setup file](#windows), or `cd` into the BeamDeck folder first. |
| "Game not connected" | Restart BeamNG after installing (it loads the mod at start). If BeamNG's folder was moved, set it under **Settings**. Check the mod is in `mods/unpacked/beamdeck` in BeamNG's user folder. |
| No sound | The window must stay open; click once inside it. Check **Car audio** and the volume slider. |
| YouTube links stop working | The Windows setup and the AppImage update yt-dlp every few days: restart BeamDeck. From source, run `yt-dlp -U` or your package manager's update. |

### Android Auto

| Problem | Fix |
| :--- | :--- |
| "Attaching to USB device…" on Windows | The Zadig step above (WinUSB on the `18D1 2D01` composite device). |
| The picture only fills part of the car screen, or the game map doesn't cover Maps (Windows) | Fixed for Windows display scaling (125 %, 150 %): update BeamDeck. |
| The phone doesn't connect | "Add new cars to Android Auto" on the phone; try another cable or port. |

### Multiplayer

| Problem | Fix |
| :--- | :--- |
| Others can't hear or see each other | Same relay address for everyone, and **Test** says "Connected". |

<details>
<summary><b>Real Routes and Freight</b></summary>

<br>

| Problem | Fix |
| :--- | :--- |
| "this request didn't come from BeamDeck" on the tablet | The console is reached by a domain name of your own: add it to `"console_hosts": ["name.example"]` in `config.json` and restart BeamDeck. |
| Real Routes: the tablet shows "game not connected" | BeamNG must be running with the BeamDeck mod; after an update, press **Ctrl+L** in the game. |
| Freight: the Garage is empty | The truck list comes from the game: start BeamNG with the BeamDeck mod once (it is remembered afterwards), or press **Refresh from the game**. |
| Freight: no load shows on a rigid truck | The load is the truck's own built-in load part, switched on when loading finishes (the truck reloads in place for about a second). A truck or mod config with no load slot for that cargo gets none and the cockpit says so. The part names tried are in `LOAD_PATTERNS` in `mod/lua/ge/extensions/realroutes.lua`. **Skip the drive** on the cockpit moves the truck to the pickup if the starting point is somewhere awkward. |
| Freight: a trailer is in place but not hooked up | Press **Hook up again** on the cockpit, or back onto it with the coupler button. A trailer is only spawned if its hitch matches one on the truck, so a truck that no trailer fits says so and the job returns to the board. |
| Freight: pay or ratings feel wrong | The limits are at the top of `realroutes/freight.py` (`LIMIT`, `SPEEDING_KMH`, `TICKET`, `SLACK`); the cargo catalogue, towns and truck classes are in `realroutes/freight_data.py`. |
| Real Routes: a seated rider doesn't appear | Seats use BeamNG's seat occupants, so the car needs occupant seats (the official cars have them). The car reloads when a seat changes; if it didn't, pick the seat again. |
| Real Routes: riders rate too harshly or too kindly | The limits are at the top of `realroutes/rides.py` (`JOLT`, `CRASH`, `SPEEDING_KMH`). |

</details>

## For Developers

### How It Fits Together

| Part | Role |
| :--- | :--- |
| `beamdeck-server.py` | The helper (port 47130): streams and downloads, music library and Navidrome, app sound, Android Auto head unit and capture, and the link to the game |
| `beamdeck-ui.html` | The window: picking what plays, all the audio processing, multiplayer sending and receiving, voice chat |
| `beamdeck-launch.py` | Starts the helper if needed and opens the window in its own browser profile |
| `mod/` | The BeamNG mod: game script, car-screen script and page, TV prop configuration, game controls |
| `relay/` | The multiplayer relay (`beamdeck-relay.py`) and its compose file |
| `realroutes/` | Real Routes: the helper (`realroutes_helper.py`, `rides.py`), the tablet console (`console.html`), the feed baker, and the tools for riders' pictures and models |
| `realroutes-auto/` | The Real Routes app for Android Auto |
| `install.sh`, `install.ps1` | Installers from the source files, for Linux and Windows |
| `windows/` | The Windows app and `BeamDeck-Setup.exe` (PyInstaller and Inno Setup) |
| `linux/` | The Linux `BeamDeck-x86_64.AppImage` |
| `tests/` | Checks of which web requests the helper accepts |
| `make-beammp-zip.sh`, `make-friend-zip.sh` | Build the server's mod package and the Windows package for other players |

The full design, the reasoning behind it and the problems solved along the way are in [**docs/beamdeck.md**](docs/beamdeck.md). Google's Desktop Head Unit and NirSoft's `svcl.exe` are not included; it is downloaded from Google when asked for, and `svcl.exe` comes from NirSoft's site.

### Building the Releases

GitHub Actions ([`build.yml`](.github/workflows/build.yml)) builds and tests `BeamDeck-Setup.exe` and the AppImage on every push that changes the app (download them from the run's **Artifacts**). A version tag that matches `VERSION` publishes a release with both, plus the newest Real Routes APK:

```sh
git tag v1.2.0 && git push origin v1.2.0
```

On your own machine:

* **Windows:** `py -3.12 -m pip install pyinstaller piper-tts mediapipe`, install Inno Setup 6, then `py -3.12 windows/build.py`.
* **Linux** (x86-64, with [uv](https://docs.astral.sh/uv/)): `python3 linux/build.py`.

`python3 tests/test_requests.py` checks which requests the helper accepts, and `python3 tests/test_update.py` how updates are chosen and verified.

## About This Project

AI was used to handle troubleshooting and bug fixes in this project, as I am still learning Python.

## Disclaimer

**BeamDeck** is an independent, community-developed open-source project and is not affiliated, associated, authorized, endorsed by, or in any way officially connected with Google, Spotify, Meta (WhatsApp), BeamNG, or any of their subsidiaries or affiliates.

All product and company names, logos, brands, trademarks, and registered trademarks mentioned or displayed in this repository are the property of their respective owners. Their use in this project is strictly for descriptive, identification, and compatibility purposes ("nominative fair use") and does not imply any endorsement, sponsorship, or official relationship.

## License

This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details.
