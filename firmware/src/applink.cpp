#include "applink.h"

#include <Arduino.h>
#include <WiFi.h>
#include <WiFiUdp.h>

namespace applink {

constexpr uint16_t PORT = 47800;
constexpr uint32_t FRESH_MS = 3500;

struct Peer {
  const char *app, *type;
  IPAddress ip;
  uint16_t port;
  uint32_t heardAt;
  char key[33];
  char out[112];
  int resends;
  uint32_t sentAt;
};
static Peer peers[APP_COUNT] = {{"teams", "mic"}, {"fusion", "view"}};

static WiFiUDP udp;
static bool listening = false;
static uint32_t session = 0;
static long totalAz = 0, totalEl = 0;

static void sendOut(Peer &p) {
  udp.beginPacket(p.ip, p.port);
  udp.write((const uint8_t *)p.out, strlen(p.out));
  udp.endPacket();
  p.sentAt = millis();
}

bool linked(App a) { return peers[a].heardAt && millis() - peers[a].heardAt < FRESH_MS; }

void micToggle() {
  Peer &p = peers[TEAMS];
  if (!linked(TEAMS)) return;
  snprintf(p.out, sizeof p.out, "{\"evt\":\"mic_toggle\",\"n\":%lu,\"k\":\"%s\"}", (unsigned long)esp_random(), p.key);
  sendOut(p);
  p.resends = 2;
}

void orbit(int az, int el) {
  Peer &p = peers[FUSION];
  if (!linked(FUSION)) return;
  totalAz += az, totalEl += el;
  snprintf(p.out, sizeof p.out, "{\"evt\":\"orbit\",\"s\":%lu,\"az\":%ld,\"el\":%ld,\"k\":\"%s\"}", (unsigned long)session,
           totalAz, totalEl, p.key);
  sendOut(p);
  p.resends = 2;
}

bool poll(JsonDocument &msg) {
  if (WiFi.status() != WL_CONNECTED) {
    if (listening) udp.stop();
    listening = false;
    return false;
  }
  if (!listening) listening = udp.begin(PORT);
  if (!listening) return false;
  for (auto &p : peers)
    if (p.resends && millis() - p.sentAt > 50) p.resends--, sendOut(p);
  if (udp.parsePacket() <= 0) return false;
  char buf[256];
  int n = udp.read(buf, sizeof buf - 1);
  if (n <= 0) return false;
  buf[n] = 0;
  if (deserializeJson(msg, buf)) return false;
  const char *k = msg["k"] | "";
  if (!*k || strlen(k) > 32 || strspn(k, "0123456789abcdef") != strlen(k)) return false;
  for (auto &p : peers) {
    if (strcmp(msg["t"] | "", p.type) || strcmp(msg["app"] | "", p.app)) continue;
    if (strcmp(p.key, k)) {  // the program (re)started
      strcpy(p.key, k);
      p.resends = 0;
      if (&p == &peers[FUSION]) session = esp_random(), totalAz = totalEl = 0;
    }
    p.ip = udp.remoteIP(), p.port = udp.remotePort();
    p.heardAt = millis();
    return true;
  }
  return false;
}

}  // namespace applink
