// The box firmware with both links: the same switching rules (logic.h) over Bluetooth
// (always on, the primary link) and, if chosen, the box's own Wi-Fi as well. The app is app/.
// Bluetooth: encrypted (Just Works pairing); a phone does nothing until it has sent the 4-digit code (gate.h),
// and only here can settings be changed. Wi-Fi: WPA2 password only, switching only (http.h, page.h),
// so anyone with that password can switch, blocked or not. Firmware over Wi-Fi: ota.sh (password OTA_PASS).
// A phone leaving changes nothing (owner's rule, so no phoneGone here). At power-on the relays start in the state
// chosen in the app (Off unless changed), and always Off after a crash or brownout.
// Owner phone lost: wipe the saved phones and settings over USB (esptool erase-region 0x9000 0x5000).
//
// Command characteristic, written by app/src/ledbar/bt/Main.java:
//   "p <code> <name>"       let me in                      "<want> <boot> <n>"  switch, as http.h's /set
//   owner only: "d <0|1|2>" power-on state, "c <code>" new code, "o <0|1>" new phones may join,
//   "b <i> <0|1>" block, "k <i>" disconnect until restart, "f <i>" forget phone i,
//   "n <0|1>" default link (0 Bluetooth, 1 Wi-Fi too), "w <digits>" Wi-Fi password, "a <ms>" amber reset time
// Reading it: "<boot> <state> <n> <owner 0|1> <link 0|1>", or "code" | "wait <s>" | "blocked" | "closed" | "full".
// Reading the list characteristic (owner): "<power-on> <open> <link> <amber ms> <wifi pass>\n" then
// "<i>|<name>|<blocked>|<online>|<paused>\n".
#include <ArduinoOTA.h>
#include <BLE.h>
#include <WiFi.h>
#include <esp_wifi.h>
#include <Preferences.h>
#include <esp_task_wdt.h>
#include <esp_random.h>
#include <map>
#include "gate.h"
#include "logic.h"
#include "http.h"
#include "secrets.h"            // BLE_CODE (4 digits), WIFI_PASS (default), OTA_PASS
static_assert(sizeof(WIFI_PASS) > 8, "Wi-Fi password needs 8 or more characters");

const int PIN_LED = 10;         // box status LED: solid = running, fast flash = fault
const int PIN_BOARD_LED = 8;    // onboard blue LED, lit when low; shows the state on a bare board
const uint32_t WATCHDOG_MS = 5000;
const BLEUUID SVC("6e400001-b5a3-f393-e0a9-e50e24dcca9e"), CHR("6e400002-b5a3-f393-e0a9-e50e24dcca9e"),
    LIST("6e400003-b5a3-f393-e0a9-e50e24dcca9e");

Box box;
Gate gate;                      // touched by the Bluetooth task only (and setup)
Preferences prefs;
BLEServer server;
std::map<uint16_t, String> who;      // connection -> phone address, for phones that sent the right code
std::map<uint16_t, Answer> said;     // connection -> answer to its last code, for the next read
SemaphoreHandle_t lock;         // box is used by loop() and by the Bluetooth task
uint8_t powerOn = OFF;          // state to start in
bool starting;                  // still stepping up to powerOn; any command ends it
bool bleUp, dogOk, crashed;
Http http;                      // loop() only
bool wifiLink;                  // default link: true = the box also raises its Wi-Fi (saved as "net")
String wifiPass;
volatile bool wifiStale;        // password changed: loop() restarts the access point

void save() {
  prefs.putString("code", gate.code);
  prefs.putUChar("def", powerOn);
  prefs.putBool("open", gate.open);
  prefs.putBool("net", wifiLink);
  prefs.putString("pass", wifiPass);
  prefs.putUInt("amber", box.resetMs);
  prefs.putBytes("devs", gate.dev, gate.count * sizeof(Dev));
}

void load() {
  prefs.begin("ledbar");
  String code = prefs.getString("code", BLE_CODE);
  snprintf(gate.code, sizeof gate.code, "%s", code.c_str());
  powerOn = prefs.getUChar("def", OFF);
  if (powerOn > OFFROAD) powerOn = OFF;
  gate.open = prefs.getBool("open", false);
  wifiLink = prefs.getBool("net", false);
  wifiPass = prefs.getString("pass", WIFI_PASS);
  box.resetMs = prefs.getUInt("amber", BAR_RESET_MS);
  size_t len = prefs.getBytesLength("devs");
  if (len <= sizeof gate.dev && len % sizeof(Dev) == 0) gate.count = prefs.getBytes("devs", gate.dev, len) / sizeof(Dev);
}

// The phone's place in the list, or -1. Looked up on every access, so blocking takes effect at once.
int place(uint16_t conn) { return who.count(conn) ? gate.allowed(who[conn].c_str()) : -1; }

void drop(int i) {   // hang up phone i; its app comes back, is told "blocked", and stops
  for (auto &p : who) if (gate.find(p.second.c_str()) == i) server.disconnect(p.first);
}

void onWrite(const String &v, const BLEConnInfo &conn) {
  uint16_t h = conn.getHandle();
  unsigned a = 0, b = 0;
  if (v.startsWith("p ")) {
    char given[8] = "";
    int at = 0;
    sscanf(v.c_str(), "p %7s %n", given, &at);
    String addr = conn.getIdAddress().toString();
    int before = gate.count, i = gate.find(addr.c_str());
    String name = i >= 0 ? String(gate.dev[i].name) : String();
    said[h] = gate.enter(addr.c_str(), at ? v.c_str() + at : "", given, millis());
    if (said[h] == IN) who[h] = addr; else who.erase(h);
    i = gate.find(addr.c_str());
    if (gate.count != before || (i >= 0 && name != gate.dev[i].name)) save();
    return;
  }
  int me = place(h);
  if (me < 0) return;
  if (v.length() && isdigit((unsigned char)v[0])) {   // "<want> <boot hex> <n>"
    unsigned want;
    unsigned long id = 0, from = 0;
    int got = sscanf(v.c_str(), "%u %lx %lu", &want, &id, &from);
    if (got < 1 || want > OFFROAD || (want != OFF && got != 3)) return;
    xSemaphoreTake(lock, portMAX_DELAY);
    if (box.command(State(want), id, from, millis())) starting = false;
    xSemaphoreGive(lock);
    return;
  }
  if (me != 0) return;   // the rest is for the owner
  if (v.startsWith("c ")) {
    if (!Gate::isCode(v.c_str() + 2)) return;
    snprintf(gate.code, sizeof gate.code, "%s", v.c_str() + 2);
    for (auto it = who.begin(); it != who.end();) it = it->first == h ? ++it : who.erase(it);   // others: type the new one
  } else if (sscanf(v.c_str(), "d %u", &a) == 1) {
    if (a > OFFROAD) return;
    powerOn = a;
  } else if (sscanf(v.c_str(), "n %u", &a) == 1) {
    wifiLink = a;
  } else if (v.startsWith("w ")) {
    if (!Gate::isPass(v.c_str() + 2)) return;
    wifiPass = v.substring(2);
    wifiStale = true;
  } else if (sscanf(v.c_str(), "a %u", &a) == 1) {
    if (a < 100 || a > 5000) return;   // shortest that still clears amber: found by trying in the car
    xSemaphoreTake(lock, portMAX_DELAY);
    box.resetMs = a;
    xSemaphoreGive(lock);
  } else if (sscanf(v.c_str(), "o %u", &a) == 1) {
    gate.open = a;
  } else if (sscanf(v.c_str(), "b %u %u", &a, &b) == 2) {
    if (!gate.block(a, b)) return;
    if (b) drop(a);
  } else if (sscanf(v.c_str(), "k %u", &a) == 1) {
    if (!gate.pause(a)) return;
    drop(a);
  } else if (sscanf(v.c_str(), "f %u", &a) == 1) {
    if (a < 1 || a >= (unsigned)gate.count) return;
    drop(a);
    gate.forget(a);
  } else return;
  save();
}

String status(uint16_t h) {
  char s[40];
  int me = place(h);
  if (me >= 0) {
    xSemaphoreTake(lock, portMAX_DELAY);
    snprintf(s, sizeof s, "%08lx %d %lu %d %d", (unsigned long)box.boot, box.state, (unsigned long)box.n, me == 0, wifiLink);
    xSemaphoreGive(lock);
    return s;
  }
  Answer a = said.count(h) ? said[h] : WRONG;
  if (who.count(h) && gate.find(who[h].c_str()) >= 0) return "blocked";
  if (a == WAIT) { snprintf(s, sizeof s, "wait %lu", (unsigned long)(gate.lockLeft(millis()) / 1000 + 1)); return s; }
  return a == BLOCKED ? "blocked" : a == CLOSED ? "closed" : a == FULL ? "full" : "code";
}

String list(uint16_t h) {
  if (place(h) != 0) return "";
  String out = String(powerOn) + " " + String(gate.open) + " " + String(wifiLink) + " " + String(box.resetMs) + " " +
               wifiPass + "\n";
  for (int i = 0; i < gate.count; i++) {
    bool online = false;
    for (auto &p : who) if (gate.find(p.second.c_str()) == i) online = true;
    out += String(i) + "|" + gate.dev[i].name + "|" + String(gate.dev[i].blocked) + "|" + String(online) + "|" +
           String(gate.paused >> i & 1) + "\n";
  }
  return out;
}

bool startBle() {
  if (!BLE.begin("ledbar-bt")) return false;
  BLESecurity sec = BLE.getSecurity();
  sec.setIOCapability(BLEIOCapability::NoInputNoOutput);
  sec.setAuthenticationMode(true, false, true);   // bond and encrypt (Secure Connections); the code is checked by us
  server = BLE.createServer();
  // Advertise again after each change, so the next phone can still find the box.
  server.onConnect([](BLEServer s, const BLEConnInfo &) { s.startAdvertising(); });
  server.onDisconnect([](BLEServer s, const BLEConnInfo &c, uint8_t) {
    who.erase(c.getHandle());
    said.erase(c.getHandle());
    s.startAdvertising();
  });
  BLEService svc = server.createService(SVC);
  BLECharacteristic cmd = svc.createCharacteristic(CHR, BLEProperty::Read | BLEProperty::Write, BLEPermission::ReadWriteEncrypted);
  cmd.onWrite([](BLECharacteristic c, const BLEConnInfo &i) { onWrite(c.getStringValue(), i); });
  cmd.onRead([](BLECharacteristic c, const BLEConnInfo &i) { c.setValue(status(i.getHandle())); });
  BLECharacteristic all = svc.createCharacteristic(LIST, BLEProperty::Read, BLEPermission::ReadEncrypted);
  all.onRead([](BLECharacteristic c, const BLEConnInfo &i) { c.setValue(list(i.getHandle())); });
  if (!server.start()) return false;
  BLEAdvertising adv = BLE.getAdvertising();
  adv.addServiceUUID(SVC);
  return !!adv.start();
}

void outputs(State s, bool beam) { writePins(s, beam, [](int pin, bool high) { digitalWrite(pin, high); }); }

// Access point, web server and firmware-over-Wi-Fi together; if one fails the whole Wi-Fi counts as down.
bool startWifi() {
  WiFi.mode(WIFI_AP);
  if (!WiFi.softAP("ledbar", wifiPass.c_str(), 1, 0, 4)) return false;
  // no WiFi.setSleep(false) here : with Bluetooth on, ESP-IDF aborts without modem sleep
  WiFi.setTxPower(WIFI_POWER_8_5dBm);         // SuperMini ceramic antenna drops clients at full power
  if (esp_wifi_set_inactive_time(WIFI_IF_AP, 30) != ESP_OK || !http.begin(80)) return false;
  ArduinoOTA.begin();
  return true;
}

void stopWifi() {
  ArduinoOTA.end();
  for (auto &c : http.conn) Http::drop(c);
  if (http.server >= 0) close(http.server);
  http.server = -1;
  WiFi.softAPdisconnect(true);
  WiFi.mode(WIFI_OFF);
}

void setupOta() {
  ArduinoOTA.setHostname("ledbar");
  ArduinoOTA.setPassword(OTA_PASS);
  ArduinoOTA.setMdnsEnabled(false);           // ota.sh uses 192.168.4.1
  ArduinoOTA.onStart([]() { outputs(OFF, false); });  // nothing stays on while the chip rewrites itself
  ArduinoOTA.onProgress([](unsigned, unsigned) { esp_task_wdt_reset(); });
}

bool startWatchdog() {
  esp_task_wdt_config_t dog = {.timeout_ms = WATCHDOG_MS, .idle_core_mask = 0, .trigger_panic = true};
  esp_err_t e = esp_task_wdt_reconfigure(&dog);
  if (e == ESP_ERR_INVALID_STATE) e = esp_task_wdt_init(&dog);
  return e == ESP_OK && esp_task_wdt_add(NULL) == ESP_OK;
}

void setup() {
  pinMode(PIN_OFFROAD, OUTPUT); pinMode(PIN_POWER, OUTPUT); pinMode(PIN_BEAM, OUTPUT); outputs(OFF, false);   // first: relays off
  pinMode(PIN_LED, OUTPUT); pinMode(PIN_BOARD_LED, OUTPUT); digitalWrite(PIN_BOARD_LED, HIGH);
  esp_reset_reason_t why = esp_reset_reason();
  crashed = why == ESP_RST_PANIC || why == ESP_RST_INT_WDT || why == ESP_RST_TASK_WDT || why == ESP_RST_WDT ||
            why == ESP_RST_BROWNOUT || why == ESP_RST_CPU_LOCKUP;
  Serial.begin(115200);
  lock = xSemaphoreCreateMutex();
  load();
  WiFi.persistent(false);
  setupOta();
  bleUp = startBle();
  xSemaphoreTake(lock, portMAX_DELAY);
  box.boot = esp_random() | 1;   // after Bluetooth: the radio feeds the random generator
  starting = !crashed && powerOn != OFF;
  xSemaphoreGive(lock);
  dogOk = startWatchdog();
  Serial.printf("ledbar-bt: reset=%d ble=%d watchdog=%d wifi=%d heap=%u\n", why, bleUp, dogOk, wifiLink, ESP.getFreeHeap());
}

void loop() {
  static bool wifiUp;
  static uint32_t tried;
  uint32_t now = millis();
  // Wi-Fi follows the setting while running; Bluetooth is untouched, so a failure here switches nothing off
  if (wifiUp && (!wifiLink || wifiStale)) { stopWifi(); wifiUp = false; tried = 0; }
  if (!wifiUp && wifiLink && (!tried || now - tried >= 5000)) {
    wifiStale = false;
    tried = now | 1;
    wifiUp = startWifi();
    if (!wifiUp) stopWifi();
    Serial.printf("ledbar-bt: wifi up=%d heap=%u\n", wifiUp, ESP.getFreeHeap());
  }
  if (wifiUp) ArduinoOTA.handle();
  xSemaphoreTake(lock, portMAX_DELAY);
  if ((!bleUp || !dogOk) && box.state != OFF) { box.go(OFF, now); }   // without these, nothing may stay on
  // power-on state: one step at a time with the same pause as a phone (logic.h), never straight to Off-road
  if (starting && bleUp && dogOk) {
    if (box.state >= powerOn) starting = false;
    else if (now - box.changed >= UP_WAIT_MS) box.go(State(box.state + 1), now);
  }
  if (wifiUp) {
    uint32_t before = box.n;
    http.poll(box, now);
    if (box.n != before) starting = false;   // a Wi-Fi command ends the power-on stepping too
  }
  State s = box.output(now);
  bool beam = box.state != OFF;
  xSemaphoreGive(lock);
  outputs(s, beam);
  // bare board: blue LED solid = Normal, blinking = Off-road
  digitalWrite(PIN_BOARD_LED, !(s == NORMAL || (s == OFFROAD && (now / 250) % 2)));
  digitalWrite(PIN_LED, (bleUp && dogOk && !crashed) || (now / 125) % 2);
  delay(2);
  if (dogOk) dogOk = esp_task_wdt_reset() == ESP_OK;
}
