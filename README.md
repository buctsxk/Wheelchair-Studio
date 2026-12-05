# Wheelchair Studio — Beta 1.0

Universal wheelchair passenger support for **OpenOMSI**. Adapt compatible buses with a graphical Windows tool rather than manually editing Lua scripts.

[English user manual](docs/User_Manual_English.pdf) · [中文说明书](docs/User_Manual_Chinese.pdf) · [Downloads](../../releases)

## Features

- Automatic wheelchair passengers waiting before the bus arrives, with random destinations.
- Ramp and lift support, vehicle-specific routes and persistent in-game calibration.
- Multiple wheelchair bays, mouse-controlled boarding and alighting, restraint handling and departure reminders/interlocks.
- Passenger profiles, customizable shortcuts, English and Chinese interfaces.
- Local vehicle adaptation without overwriting original vehicle files.

## Getting started

1. Download the appropriate Windows EXE from Releases (when available).
2. Read the illustrated user manual and select your OMSI 2 and OpenOMSI folders.
3. Set up a passenger profile and adapt a vehicle, install its generated support and calibrate the device in game.
4. Start an active timetable. Keep only one wheelchair Lua installed at a time.

If the in-game settings window captures input, press **Ctrl+Alt+F11** (default) to release it.

## Beta testing

Tested with OpenOMSI 0.3.52; compatibility varies with vehicles and maps. The basic Gillig ramp service has been tested in game. Wider lift, multiple-bay and map coverage is still being evaluated. Report reproducible issues with the vehicle, map, OpenOMSI version, steps, screenshots and relevant log excerpts. Remove personal paths and other private information before uploading. Do not upload third-party vehicle or passenger assets.

## Source and license

The repository contains the program source, documentation and tests. See [BUILD.md](BUILD.md) for build requirements. Two local wheelchair model assets must be supplied separately unless their redistribution rights have been confirmed; see [ASSETS.md](ASSETS.md).

Free of charge and source-available under the [PolyForm Noncommercial License 1.0.0](LICENSE). Commercial use and sale are not permitted under this license. Third-party material remains subject to its own rights and licenses. This is an independent project.

AI-assisted development and documentation: **ChatGPT (OpenAI)**.
