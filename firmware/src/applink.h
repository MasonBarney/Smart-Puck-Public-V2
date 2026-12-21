// A small UDP link to programs on the computer that need more than key presses.
//
// The program speaks first, about once a second and at once when something changes, and the puck
// answers the address it came from. "k" is a random key the program picks; the puck repeats it.
//   Teams, through the companion (tools/teams_link.py):
//     in   {"t":"mic","app":"teams","muted":true,"vol":55,"k":"..."}
//     out  {"evt":"mic_toggle","n":<random>,"k":"..."}          the same n = the same press
//   Fusion, through its add-in (fusion-addin/):
//     in   {"t":"view","app":"fusion","az":35.0,"el":20.0,"k":"..."}
//     out  {"evt":"orbit","s":<session>,"az":45,"el":0,"k":"..."}  running totals since the session began
// Everything goes out three times in case Wi-Fi drops one.
#pragma once
#include <ArduinoJson.h>

namespace applink {

enum App { TEAMS, FUSION, APP_COUNT };

// Call from the main loop. Fills `msg` for ui::host and returns true when a program sent something.
bool poll(JsonDocument &msg);
// True while that program is there.
bool linked(App a);
void micToggle();
void orbit(int az, int el);  // degrees to turn the view by

}  // namespace applink
