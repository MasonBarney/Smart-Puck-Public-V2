# Work in progress (December 2026)

Notes on what was added after firmware 0.27.0, so it's easy to pick back up.

## Round case (`hardware/source/round_model.py`, `hardware/stl/round/`)
- 95 mm round case, 41 mm tall at the center (about 53.5 mm at the back). Same knob opening as the original, but the top is tilted 17.5° (original 7.5°).
- The knob rests on a 1.5 mm lip; a full ring, with the middle open so it can be pushed out from inside. Its JST power connector sits 2.5 mm in from the edge, inside the opening.
- Four rubber-foot spots, evenly spaced 90° apart.
- Built for the TP4056 USB-C charger, MT3608 boost converter, a LiPo battery and an SS12D10 slide switch.
- Closes with three M3 × 12 screws from below, threading straight into 2.5 mm pilot holes in the lid (no heat-set inserts). Counterbores are 8.5 mm deep so about 7.5 mm of thread bites. USB-C wall thickened to 1 mm.
- **Not final:** board, battery and switch sizes are typical values. Measure the real parts and update the sizes at the top of `round_model.py` before printing. Preview: `docs/images/round-case-preview.png`.
- Measured so far (with a ruler, so ±0.5 mm; the model adds ~0.5 mm slack): TP4056 board 28 × 17 × 4 mm (slot then shortened 2.5 mm and narrowed 0.35 mm after test prints), MT3608 37 × 17 mm (slot then made 1.5 mm narrower and 1.5 mm shorter after test prints) and 8 mm tall with its trimmer screw. USB-C slot made 4.8 mm tall so the guessed connector height still lines up. Switch matches the SS-12D10G5 spec (13 × 6.8 × 6.6 mm, 5 mm lever). Battery not measured yet: its spot was enlarged to the most the layout allows, 53 × 35 × 11 mm.
- Switch wiring: middle pin to TP4056 OUT+, one outer pin to MT3608 VIN+, other outer pin unused.
- Wiring diagram: `docs/images/round-case-wiring.png`. Parts layout (top view of the tub): `docs/images/round-case-layout.png`.

## Printed knob ring (`hardware/source/knob_ring.py`, `hardware/stl/round/knob_ring.stl`)
- Replaces the display's silver dial ring: 67.3 mm across (stock 47.3), 42.7 mm inside (+0.15 for printing), 12.1 mm tall.
- Four inside notches at 90°, matching the stock ring (1 deep, 1 wide, 3 tall, +0.2 for printing), a 9.5 mm finger dip on top, and 53 straight ribs around the outside (2 mm wide, 2 mm apart, 1 mm proud).
- Clears the round case's tilted top by 2.9 mm. Preview: `docs/images/knob-ring-preview.png`. Not test-printed yet.

## Microsoft Teams sidekick (`firmware/tools/teams_link.py`, firmware `ui.cpp`)
- Press to mute or unmute, turn for Mac volume. MUTED (dark, brass) / LIVE (red) screens.
- Shows **MIC ?** when it can't confirm mute state, and falls back to Cmd+Shift+M.
- Needs the Teams desktop app with Settings > Privacy > Third-party app API > Enable API.
- Tested against a stand-in Teams (`test_teams_link.py`), not real Teams or the puck yet.

## Fusion 360 orbit sidekick (`fusion-addin/SmartPuck/`, firmware `applink.*`, `ui.cpp`)
- Turn to spin the view, double-press to tilt, press to change step (15 / 5 / 1°). Mini cube shows the current view.
- Copy `fusion-addin/SmartPuck` into Fusion's add-ins folder and turn it on under Utilities > Add-Ins.
- `puck_address.txt` points it at `smart-puck.local`.
- Tested in real Fusion with a stand-in puck: the view now redraws on each step. Not tested with the real dial yet.

## Next steps
- Flash the display (back up stock firmware first) and test dial, screen and Wi-Fi with Fusion and Teams.
- Check that turning right spins the Fusion model the expected way.
- Still to build: Outlook sidekick, and Calendar, To-do, Claude Code and Smart home modes.
