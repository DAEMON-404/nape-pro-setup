// napectl: read, apply and restore a Keychron Nape Pro's settings, over its cable.
//   napectl dump                    print everything on the trackball, as a file that Keychron's launcher can import too
//   napectl check FILE [RECORD]     compare the trackball with FILE, write nothing
//   napectl apply FILE [RECORD]     back up, write only what differs, read back (waits whenever a button is down)
//   napectl status                  mode, battery, firmware, and whether a button is down
//   napectl mode N                  go to mode N, from 1 to 8
//   napectl buttons                 the buttons that are down right now, such as "03 04"
//   napectl watch [SECONDS]         show each button you press and what the trackball sends for it (reads only the trackball)
//   napectl keyboard [NAME]         a keyboard layout's name (yours without NAME), and where its letters and signs are
// FILE is a keymap export of Keychron's launcher, with three extra lists that the launcher ignores: "angles" and "speeds"
// (9 numbers each, by file layer) and "gestures" (up, down, left, right).
// RECORD is a copy of the last FILE that was put on the trackball. With it, what was changed on the trackball since then
// (in Keychron's launcher, say) stays, unless FILE now asks for something new in the same place. Without it FILE wins everywhere.
// Never written: the hidden layer 0, the stored macros, and the firmware. What each command means is in docs/trackball.md.
// Build: mac/build.sh
import Carbon
import CryptoKit
import Foundation
#if !PRETEND                      // the tests build it with a pretend trackball instead (tests/pretend.swift)
import IOKit.hid
let PATIENCE = 20.0               // seconds it waits for a button that is down
#endif

typealias J = [String: Any]
typealias Table = [String: Int]
func die(_ s: String, _ c: Int32 = 1) -> Never { FileHandle.standardError.write((s + "\n").data(using: .utf8)!); exit(c) }
/// The folder all of this is in, wherever it was cloned to: this program is in its build folder.
let DIR = ProcessInfo.processInfo.environment["NAPE_DIR"] ?? Bundle.main.executableURL!.resolvingSymlinksInPath().deletingLastPathComponent().deletingLastPathComponent().path
let args = CommandLine.arguments

// ---- which key makes which sign. The trackball sends places on a keyboard, and the Mac decides what they mean. ----
func about(_ s: TISInputSource, _ k: CFString) -> String { TISGetInputSourceProperty(s, k).map { Unmanaged<CFString>.fromOpaque($0).takeUnretainedValue() as String } ?? "" }
func keyboard(_ name: String?) -> Never {
  let kind = [kTISPropertyInputSourceType as String: kTISTypeKeyboardLayout as String] as CFDictionary, id = { about($0, kTISPropertyInputSourceID).replacingOccurrences(of: "com.apple.keylayout.", with: "") }
  let all = TISCreateInputSourceList(kind, true)?.takeRetainedValue() as? [TISInputSource] ?? []
  let same = { (a: String, b: String) in a.replacingOccurrences(of: " ", with: "").lowercased() == b.replacingOccurrences(of: " ", with: "").lowercased() }
  guard let s = name == nil ? TISCopyCurrentKeyboardLayoutInputSource()?.takeRetainedValue() : all.first(where: { same(id($0), name!) }) ?? all.first(where: { same(about($0, kTISPropertyLocalizedName), name!) }),
    let p = TISGetInputSourceProperty(s, kTISPropertyUnicodeKeyLayoutData) else { die("napectl: this Mac has no keyboard layout called \(name ?? "anything")") }
  // the Mac's number for a key -> the number the trackball sends for it
  let keys: [(Int, Int)] = [(0, 4), (11, 5), (8, 6), (2, 7), (14, 8), (3, 9), (5, 10), (4, 11), (34, 12), (38, 13), (40, 14), (37, 15), (46, 16), (45, 17), (31, 18), (35, 19), (12, 20), (15, 21), (1, 22), (17, 23), (32, 24),
    (9, 25), (13, 26), (7, 27), (16, 28), (6, 29), (27, 0x2D), (24, 0x2E), (33, 0x2F), (30, 0x30), (42, 0x31), (41, 0x33), (39, 0x34), (50, 0x35), (43, 0x36), (47, 0x37), (44, 0x38)]
  var out: [String: Int] = [:]
  (Unmanaged<CFData>.fromOpaque(p).takeUnretainedValue() as Data).withUnsafeBytes { b in
    let layout = b.bindMemory(to: UCKeyboardLayout.self).baseAddress!
    for (key, place) in keys {                             // with Command down, because that is how they are used, and some layouts change then
      var dead: UInt32 = 0, n = 0, c = [UniChar](repeating: 0, count: 4)
      if UCKeyTranslate(layout, UInt16(key), UInt16(kUCKeyActionDown), UInt32(cmdKey >> 8) & 0xFF, UInt32(LMGetKbdType()), OptionBits(kUCKeyTranslateNoDeadKeysMask), &dead, 4, &n, &c) == noErr, n > 0 {
        let sign = String(utf16CodeUnits: c, count: n).lowercased(); if out[sign] == nil { out[sign] = place } } } }
  let j: J = ["name": id(s), "called": about(s, kTISPropertyLocalizedName), "keys": out]
  print(String(data: try! JSONSerialization.data(withJSONObject: j, options: [.sortedKeys]), encoding: .utf8)!); exit(0) }
if args.count > 1, args[1] == "keyboard" { keyboard(args.count > 2 ? args[2] : nil) }

let mgr = IOHIDManagerCreate(kCFAllocatorDefault, 0)
IOHIDManagerSetDeviceMatching(mgr, [kIOHIDVendorIDKey: 13364, kIOHIDProductIDKey: 1088,
  kIOHIDDeviceUsagePageKey: 0xFF60, kIOHIDDeviceUsageKey: 0x61] as CFDictionary)
guard let devs = IOHIDManagerCopyDevices(mgr) as? Set<IOHIDDevice>, let dev = devs.first
else { die("napectl: the trackball isn't plugged in, and this needs its cable") }
if Set(devs.map { IOHIDDeviceGetProperty($0, kIOHIDLocationIDKey as CFString) as? Int ?? 0 }).count > 1 { die("napectl: more than one of these trackballs is plugged in. Leave only the one you mean") }
let opened = IOHIDDeviceOpen(dev, 0)
if opened == kIOReturnNotPermitted { die("napectl: macOS doesn't let your terminal use the trackball. Switch the terminal on in System Settings, Privacy & Security, Input Monitoring, and open it again") }
if opened == kIOReturnExclusiveAccess { die("napectl: another program keeps the trackball for itself. Quit it and try again") }
if opened != kIOReturnSuccess { die("napectl: the trackball is there, but macOS can't open it (\(String(UInt32(bitPattern: opened), radix: 16))). Pull the cable, plug it in again and try once more") }

var got: [UInt8]?; var match: ([UInt8]) -> Bool = { _ in false }
let ibuf = UnsafeMutablePointer<UInt8>.allocate(capacity: 64)
IOHIDDeviceRegisterInputReportCallback(dev, ibuf, 64, { _, _, _, _, _, rep, len in
  let a = Array(UnsafeBufferPointer(start: rep, count: len))
  if got == nil && a.count == 32 && match(a) { got = a }
}, nil)
IOHIDDeviceScheduleWithRunLoop(dev, CFRunLoopGetCurrent(), CFRunLoopMode.defaultMode.rawValue)

func ask(_ b: [UInt8], echo: Int) -> [UInt8] {
  for _ in 0..<3 {
    var p = b + [UInt8](repeating: 0, count: 32 - b.count)
    got = nil; match = { Array($0.prefix(echo)) == Array(b.prefix(echo)) }
    if IOHIDDeviceSetReport(dev, kIOHIDReportTypeOutput, 0, &p, 32) == kIOReturnSuccess {
      let end = Date().addingTimeInterval(0.8)
      while got == nil && Date() < end { CFRunLoopRunInMode(.defaultMode, 0.01, true) }
      if let g = got { return g }
    }
  }
  die("napectl: the trackball stopped answering. Is the cable in?   (command \(b.prefix(5).map(String.init).joined(separator: " ")))", 3)
}
func askOpt(_ b: [UInt8], echo: Int) -> [UInt8]? {   // one short try: an empty pair may not answer
  var p = b + [UInt8](repeating: 0, count: 32 - b.count)
  got = nil; match = { Array($0.prefix(echo)) == Array(b.prefix(echo)) }
  guard IOHIDDeviceSetReport(dev, kIOHIDReportTypeOutput, 0, &p, 32) == kIOReturnSuccess else { return nil }
  let end = Date().addingTimeInterval(0.3)
  while got == nil && Date() < end { CFRunLoopRunInMode(.defaultMode, 0.01, true) }
  return got
}
let SLOTS = 30, TAPHOLDS = 25                          // two-button presses, and buttons with a press and a hold
let BUTTONS = ["03", "04", "01", "02", "M1", "M2"]     // by bit
func said(_ b: Int, _ between: String = " + ") -> String { (0..<6).filter { b >> $0 & 1 == 1 }.map { BUTTONS[$0] }.joined(separator: between) }
// Rewriting a button while it is held once left it stuck until the cable was pulled, so every write first asks
// the trackball whether any button is down, and waits until all of them are up.
func buttons() -> Int {                                // no answer is not "none": then nothing may be written
  for _ in 0..<3 { if let r = askOpt([2, 3], echo: 2) { return Int(r[3]) } }
  die("napectl: the trackball stopped answering. Is the cable in?", 3)
}
func handsOff() {
  guard buttons() != 0 else { return }
  let end = Date().addingTimeInterval(PATIENCE); var calm = false      // after a click it has to be calm for a moment: the next one may be on its way
  while true {
    usleep(120_000); let b = buttons()
    if b == 0 && calm { return }
    if b != 0 && Date() > end { die("napectl: \(said(b)) has been down for 20 seconds, so it stopped. If you aren't holding it, press it a few times or pull the cable for 10 seconds.", 4) }
    calm = b == 0 }
}
func put(_ b: [UInt8], echo: Int) -> [UInt8] { handsOff(); return ask(b, echo: echo) }
func putOpt(_ b: [UInt8], echo: Int) -> [UInt8]? { handsOff(); return askOpt(b, echo: echo) }
func lo(_ v: Int) -> UInt8 { UInt8(v & 255) }
func hi(_ v: Int) -> UInt8 { UInt8(v >> 8 & 255) }

/// Its own words for the version, such as v1.3.3-ZK.
func firmware() -> String { askOpt([161], echo: 1).map { String(decoding: $0.dropFirst().prefix { $0 > 31 && $0 < 127 }, as: UTF8.self) } ?? "" }
/// Older ones have no angle and no pointer speed for each layer. They say so by not knowing the question.
func newEnough() {
  _ = ask([161], echo: 1)                                // is it there at all?
  if let r = askOpt([167, 68, 1], echo: 2) ?? askOpt([167, 68, 1], echo: 2), r[2] == 0 { return }
  die("napectl: the trackball's firmware is too old for this (\(firmware())). Update it in Keychron's launcher first, to 1.3.3 or newer: launcher.keychron.com", 5) }

// ---- pointer speed. A layer has a slot of its own (0 to 4, each with a speed) or 255: then it follows the trackball's own speed. ----
func ownSlot(_ l: Int) -> Int { Int(ask([167, 64, UInt8(l)], echo: 2)[2]) }
func ownSpeed(_ l: Int, _ s: Int) -> Int { let r = ask([167, 62, UInt8(l), UInt8(s)], echo: 2); return r[2] == 0 ? Int(r[5]) | Int(r[6]) << 8 : -1 }
func common() -> (slot: Int, speed: Int) { let s = Int(ask([167, 33], echo: 2)[2]), r = ask([167, 36, UInt8(s)], echo: 2); return (s, Int(r[2]) | Int(r[3]) << 8) }
func speed(_ l: Int) -> Int { let s = ownSlot(l); return s > 4 ? common().speed : ownSpeed(l, s) }
/// Modes that follow the trackball's own speed keep following it, so the launcher's setting still counts for them.
func setSpeeds(_ w: Table) {
  let follow = (1..<9).filter { ownSlot($0) > 4 }, now = common()
  if let most = Dictionary(grouping: follow.map { w["speed \($0)"]! }, by: { $0 }).max(by: { $0.value.count < $1.value.count })?.key, most != now.speed {
    _ = put([167, 35, UInt8(now.slot), lo(most), hi(most)], echo: 2) }
  for l in 1..<9 where speed(l) != w["speed \(l)"]! {
    let want = w["speed \(l)"]!, has = ownSlot(l), s = has <= 4 ? has : 0
    // The slot first: when a layer gets its first one, all five of its speeds go back to the factory's (measured).
    if has > 4 { _ = put([167, 65, UInt8(l), UInt8(s)], echo: 2) }
    if ownSpeed(l, s) != want { _ = put([167, 63, UInt8(l), UInt8(s), lo(want), hi(want)], echo: 2) } }
}

// ---- one flat table: setting name -> value. Everything below compares these. ----
/// A pair by its two buttons, not by its place in the list: "pair 03+04 press", "... hold", "... wait", "... modes", "... place".
func name(_ cols: Int, in t: Table) -> String { let n = said(cols, "+"); return t["pair \(n) place"] == nil ? n : n + "-again" }
func readDevice() -> Table {
  var t: Table = [:]
  newEnough()
  guard ask([17], echo: 1)[1] == 9 else { die("napectl: unexpected layer count, stopping") }
  for l in 0..<9 {
    let k = ask([18, 0, UInt8(l * 14), 14], echo: 4)
    for c in 0..<7 { t["key \(l) \(c)"] = Int(k[4 + 2*c]) << 8 | Int(k[5 + 2*c]) }
    for d in 0..<2 { let r = ask([20, UInt8(l), 0, UInt8(d)], echo: 4); t["knob \(l) \(d)"] = Int(r[4]) << 8 | Int(r[5]) }
    for c in 0..<6 {
      let r = ask([167, 38, UInt8(l), 0, UInt8(c)], echo: 5)
      t["tap \(l) \(c)"] = Int(r[5]) | Int(r[6]) << 8
      t["held \(l) \(c)"] = Int(r[7]) | Int(r[8]) << 8
      t["term \(l) \(c)"] = Int(r[9]) | Int(r[10]) << 8
    }
    let a = ask([167, 68, UInt8(l)], echo: 2)
    t["angle \(l)"] = a[2] == 0 ? Int(a[3]) | Int(a[4]) << 8 : -1
    if l > 0 { t["speed \(l)"] = speed(l) }
  }
  let g = ask([167, 42], echo: 2)
  for i in 0..<4 { t["gesture \(i)"] = Int(g[2 + 2*i]) | Int(g[3 + 2*i]) << 8 }
  for i in 0..<SLOTS {
    guard let r = askOpt([167, 40, UInt8(i)], echo: 3) ?? askOpt([167, 40, UInt8(i)], echo: 3), r[6] != 0 else { continue }      // asked again, because a lost answer would look like a pair that is gone
    let n = name(Int(r[6]), in: t)
    t["pair \(n) place"] = i; t["pair \(n) buttons"] = Int(r[6]); t["pair \(n) modes"] = Int(r[5]); t["pair \(n) wait"] = Int(r[3]) | Int(r[4]) << 8
    t["pair \(n) press"] = Int(r[7]) | Int(r[8]) << 8; t["pair \(n) hold"] = Int(r[9]) | Int(r[10]) << 8
  }
  return t
}
func load(_ path: String) -> Table {
  guard let d = FileManager.default.contents(atPath: path), let j = try? JSONSerialization.jsonObject(with: d) as? J,
    let km = j["keymap"] as? [[[String: Int]]], let kn = j["knob"] as? [[String: Int]],
    let th = j["tapHold"] as? [[[String: Int]]], km.count == 9, kn.count == 9, th.count == 9,
    "\(j["id"] ?? "")" == "875824192" else { die("napectl: \(path) is not a Nape Pro keymap") }
  func part(_ d: [String: Int], _ k: String) -> Int { guard let v = d[k] else { die("napectl: \(path) is not a Nape Pro keymap: there is no \"\(k)\" in one of its parts") }; return v }
  var t: Table = [:]
  for l in 1..<9 {                                       // layer 0 is hidden in the launcher and stays as it is
    for k in km[l] { t["key \(l) \(part(k, "col"))"] = part(k, "val") }
    guard km[l].count == 7, (0..<7).allSatisfy({ t["key \(l) \($0)"] != nil }), th[l].allSatisfy({ (0..<6).contains(part($0, "col")) }) else {
      die("napectl: \(path) is not a Nape Pro keymap: layer \(l) has too many buttons, or too few") }
    t["knob \(l) 1"] = part(kn[l], "cw"); t["knob \(l) 0"] = part(kn[l], "ccw")
    for c in 0..<6 { for f in ["tap", "held", "term"] { t["\(f) \(l) \(c)"] = 0 } }
    for x in th[l] { let c = part(x, "col"); t["tap \(l) \(c)"] = part(x, "tap"); t["held \(l) \(c)"] = part(x, "held"); t["term \(l) \(c)"] = x["tappingTerm"] ?? 0 }
  }
  if let a = j["angles"] as? [Int], a.count == 9 { for l in 1..<9 { t["angle \(l)"] = a[l] } }
  if let s = j["speeds"] as? [Int], s.count == 9 { for l in 1..<9 { t["speed \(l)"] = s[l] } }
  if let g = j["gestures"] as? [Int], g.count == 4 { for i in 0..<4 { t["gesture \(i)"] = g[i] } }
  if let sm = j["simult"] as? [[String: Int]] {      // absent = leave the pairs alone; [] = none
    if sm.count > SLOTS { die("napectl: \(sm.count) two-button presses, the trackball keeps \(SLOTS)") }
    t["pairs"] = 1
    for (i, x) in sm.enumerated() {
      let cols = part(x, "cols"), n = name(cols, in: t)
      t["pair \(n) place"] = i; t["pair \(n) buttons"] = cols; t["pair \(n) modes"] = x["layer"] ?? 0; t["pair \(n) wait"] = x["timeout"] ?? 200
      t["pair \(n) press"] = x["tap"] ?? 0; t["pair \(n) hold"] = x["held"] ?? 0 }
  }
  for (k, v) in t where v < 0 || v > (k.hasSuffix(" buttons") || k.hasSuffix(" modes") ? 255 : 65535) { die("napectl: bad value for \(k)") }      // those two are one byte each
  return t
}
func pairs(_ t: Table) -> [String] { t.keys.filter { $0.hasSuffix(" place") }.sorted { t[$0]! < t[$1]! }.map { String($0.dropFirst(5).dropLast(6)) } }
func toJSON(_ t: Table) -> String {
  func s(_ o: Any) -> String { String(data: try! JSONSerialization.data(withJSONObject: o, options: [.sortedKeys]), encoding: .utf8)! }
  let km = (0..<9).map { l in (0..<7).map { ["col": $0, "val": t["key \(l) \($0)"]!] } }
  let kn = (0..<9).map { ["cw": t["knob \($0) 1"]!, "ccw": t["knob \($0) 0"]!] }
  let th = (0..<9).map { l in (0..<6).filter { t["tap \(l) \($0)"]! != 0 || t["held \(l) \($0)"]! != 0 }
    .map { ["col": $0, "tap": t["tap \(l) \($0)"]!, "held": t["held \(l) \($0)"]!, "tappingTerm": t["term \(l) \($0)"]!] } }
  let two = pairs(t).map { ["cols": t["pair \($0) buttons"]!, "layer": t["pair \($0) modes"]!, "timeout": t["pair \($0) wait"]!, "tap": t["pair \($0) press"]!, "held": t["pair \($0) hold"]!] }
  // The launcher only takes a file whose checksum is right, and it counts these four in this order.
  let sum = Insecure.MD5.hash(data: Data("{\"keymap\":\(s(km)),\"knob\":\(s(kn)),\"tapHold\":\(s(th)),\"simult\":\(s(two))}".utf8)).map { String(format: "%02x", $0) }.joined()
  return s(["id": 875824192, "version": 2, "keymap": km, "knob": kn, "tapHold": th, "simult": two, "MD5": sum, "firmware": firmware(),
            "angles": (0..<9).map { t["angle \($0)"]! }, "speeds": [0] + (1..<9).map { t["speed \($0)"]! }, "gestures": (0..<4).map { t["gesture \($0)"]! }] as J)
}
/// Every setting FILE has something to say about that is different on the device. A pair only the device has counts too.
func diff(_ want: Table, _ have: Table) -> [String] {
  (want.keys.filter { $0 != "pairs" && want[$0] != have[$0] } + (want["pairs"] == nil ? [] : have.keys.filter { $0.hasPrefix("pair ") && want[$0] == nil })).sorted() }
func lines(_ d: [String], _ want: Table, _ have: Table, _ word: String = "") -> [String] { d.map { "\(word)\($0): device \(have[$0].map(String.init) ?? "-"), file \(want[$0].map(String.init) ?? "-")" } }
func count(_ w: Table) -> Int { w.count - (w["pairs"] ?? 0) }

// ---- what was changed on the trackball itself since the layout was last written ----
/// Settings that only make sense together: the four numbers of a button, those of a pair, all four ball shortcuts.
func unit(_ k: String) -> String {
  let p = k.split(separator: " ").map(String.init)
  switch p[0] { case "key", "tap", "held", "term": return "button \(p[1]) \(p[2])"
  case "pair": return "pair \(p[1])"
  case "gesture": return p[0]
  default: return k } }
/// The layout, with whatever was changed on the device since `last` left as it is. Where both changed the same thing, the layout wins.
func merge(_ w: Table, _ last: Table, _ h: Table) -> (want: Table, kept: [String], over: [String]) {
  func units(_ t: Table) -> [String: Table] { t.reduce(into: [:]) { if $1.key != "pairs" && !$1.key.hasSuffix(" place") { $0[unit($1.key), default: [:]][$1.key] = $1.value } } }
  let W = units(w), L = units(last), H = units(h), kinds = Set(w.keys.map { $0.split(separator: " ")[0] })
  var out = w, kept: [String] = [], over: [String] = []
  for u in Set(W.keys).union(L.keys).union(H.keys) {
    let layout = W[u] ?? [:], before = L[u] ?? [:], now = H[u] ?? [:]
    if u.hasPrefix("pair ") ? w["pairs"] == nil || last["pairs"] == nil : layout.isEmpty || before.isEmpty || !kinds.contains(layout.keys.first!.split(separator: " ")[0]) { continue }
    guard now != before, now != layout else { continue }
    if u == "gesture", now.values.allSatisfy({ $0 == 0 }) { continue }         // an Import in the launcher clears them; nobody chose that
    let names = Set(layout.keys).union(now.keys).filter { layout[$0] != now[$0] && !$0.hasSuffix(" buttons") }
    if layout == before {
      kept += names; for k in layout.keys { out[k] = nil }; for (k, v) in now { out[k] = v }
      if now.isEmpty { out[u + " place"] = nil }
    } else { over += names } }
  // The layout's own order, then whatever was added on the device.
  let order = pairs(w).filter { out["pair \($0) buttons"] != nil } + pairs(h).filter { out["pair \($0) buttons"] != nil && w["pair \($0) place"] == nil }
  for (i, n) in order.enumerated() { out["pair \(n) place"] = i }
  return (out, kept.sorted(), over.sorted()) }

// ---- watch: physical buttons on the left, what the Mac receives on the right ----
let KEYNAMES: [Int: String] = [0x28: "Enter", 0x29: "Esc", 0x2A: "Backspace", 0x2B: "Tab", 0x2C: "Space", 0x2D: "-", 0x2E: "=", 0x2F: "[", 0x30: "]", 0x31: "\\", 0x33: ";", 0x34: "'", 0x35: "`", 0x36: ",", 0x37: ".", 0x38: "/",
  0x4A: "Home", 0x4B: "PageUp", 0x4C: "ForwardDelete", 0x4D: "End", 0x4E: "PageDown", 0x4F: "Right", 0x50: "Left", 0x51: "Down", 0x52: "Up", 0xE0: "Ctrl", 0xE1: "Shift", 0xE2: "Opt", 0xE3: "Cmd"]
  .merging((0..<10).map { (0x1E + $0, "\(($0 + 1) % 10)") }) { $1 }.merging((0..<12).map { (0x3A + $0, "F\($0 + 1)") }) { $1 }.merging((0..<8).map { (0x68 + $0, "F\($0 + 13)") }) { $1 }
func keyName(_ page: UInt32, _ use: UInt32) -> String? {
  switch page {
  case 7 where use >= 4 && use <= 231: let u = Int(use); return KEYNAMES[u] ?? (u < 30 ? String(UnicodeScalar(UInt8(u + 61))) : "key 0x" + String(u, radix: 16))
  case 9: return [1: "left click", 2: "right click", 3: "middle click", 4: "mouse back", 5: "mouse forward"][Int(use)] ?? "mouse \(use)"
  case 12 where [0xCD, 0xE2, 0xE9, 0xEA, 0xB5, 0xB6].contains(use): return [0xCD: "play/pause", 0xE2: "mute", 0xE9: "volume up", 0xEA: "volume down", 0xB5: "next", 0xB6: "previous"][Int(use)]
  default: return nil }
}
/// The modes by name, and what Nape.app does with the keys only it listens for. Both from app.json. Letters are those of an American keyboard.
struct AppFile: Decodable { struct Key: Decodable { let key: Int, mods: Int, `do`: String, name: String }; let names: [String: String], keys: [Key] }
let appFile = FileManager.default.contents(atPath: DIR + "/made/app.json").flatMap { try? JSONDecoder().decode(AppFile.self, from: $0) }
let DOES = ["link": "open the copied link", "sheet": "cheat sheet", "pdf": "cheat sheet pdf", "switcher": "switch apps", "quit": "quit app", "ring": "the ring", "qr": "qr code", "live": "live view", "edit": "nape settings"]
let MINE: [String: String] = Dictionary((appFile?.keys ?? []).map { k in
  let mods = [(0x1000, "Ctrl"), (0x800, "Opt"), (0x200, "Shift"), (0x100, "Cmd")].filter { k.mods & $0.0 != 0 }.map(\.1)
  let key = [105: "F13", 106: "F16", 64: "F17", 79: "F18", 80: "F19", 90: "F20"][k.key] ?? "?"
  return ((mods + [key]).joined(separator: "+"), DOES[k.do] ?? (["app", "url", "folder"].contains(k.do) ? "open \(k.name)" : "\(k.do) \(k.name)")) }, uniquingKeysWith: { a, _ in a })
var sent: [String] = [], held: [String: Date] = [:], t0 = Date(), wheelAt = Date.distantPast
func line(_ s: String) { print(String(format: "%7.2f  ", Date().timeIntervalSince(t0)) + s) }
func watch(_ secs: Double) {
  setvbuf(stdout, nil, _IOLBF, 0)
  let all = IOHIDManagerCreate(kCFAllocatorDefault, 0)
  IOHIDManagerSetDeviceMatching(all, [kIOHIDVendorIDKey: 13364, kIOHIDProductIDKey: 1088] as CFDictionary)
  IOHIDManagerRegisterInputValueCallback(all, { _, _, _, v in
    let e = IOHIDValueGetElement(v), n = IOHIDValueGetIntegerValue(v)
    if IOHIDElementGetUsagePage(e) == 1 && IOHIDElementGetUsage(e) == 0x38 && n != 0 { if Date().timeIntervalSince(wheelAt) > 0.4 { line("                    wheel \(n > 0 ? "up" : "down")") }; wheelAt = Date(); return }
    guard let k = keyName(IOHIDElementGetUsagePage(e), IOHIDElementGetUsage(e)) else { return }
    if n != 0 { if held[k] == nil { held[k] = Date(); sent.append(k) } }
    else if let d = held.removeValue(forKey: k), held.isEmpty {
      let mods = ["Ctrl", "Opt", "Shift", "Cmd"]; let keys = (mods.filter(sent.contains) + sent.filter { !mods.contains($0) }).joined(separator: "+")
      line("                    sends \(keys)" + (MINE[keys].map { "  = \($0)" } ?? "") + (Date().timeIntervalSince(d) > 0.15 ? String(format: "  held %.0f ms", Date().timeIntervalSince(d) * 1000) : "")); sent = [] }
  }, nil)
  IOHIDManagerScheduleWithRunLoop(all, CFRunLoopGetCurrent(), CFRunLoopMode.defaultMode.rawValue)
  if IOHIDManagerOpen(all, 0) != kIOReturnSuccess { die("napectl: this terminal may not see what the trackball sends. Switch it on in System Settings, Privacy & Security, Input Monitoring, and open it again. nape live shows the presses without that") }
  var was = buttons(), at: [Int: Date] = [:], mode = -1
  print("Press buttons on the trackball. Ctrl-C to stop.   (only the trackball is read, never your keyboard)")
  let began = Date(), end = began.addingTimeInterval(secs)
  while Date() < end {
    let now = buttons(), l = Int(ask([163], echo: 1)[1])
    if l != mode { mode = l; line(appFile?.names["\(l)"].map { "\($0) buttons" } ?? (l == 9 ? "roll the ball for a shortcut" : l == 10 ? "roll the ball to scroll" : "layer \(l)")) }
    for b in 0..<6 where (now ^ was) >> b & 1 == 1 {
      if now >> b & 1 == 1 { at[b] = Date(); line("\(BUTTONS[b]) down") } else { line(String(format: "\(BUTTONS[b]) up  (%.0f ms)", Date().timeIntervalSince(at[b] ?? began) * 1000)) } }
    was = now; CFRunLoopRunInMode(.defaultMode, 0.004, false)
  }
}

/// Is it the trackball this Mac wrote to? One that was reset, or another one, has none of the button pairs that were put on it,
/// and then nothing on it is a change of yours.
func knows(_ h: Table, _ last: Table) -> Bool {
  pairs(last).isEmpty || pairs(last).contains { p in ["press", "hold", "modes"].allSatisfy { last["pair \(p) \($0)"] == h["pair \(p) \($0)"] } } }
/// What was on the trackball before a write that was cut off. Until one gets through, that says what was changed on it, not the half that is on it now.
let HALF = DIR + "/backups/half-written.json"
func before(_ h: Table) -> Table { FileManager.default.fileExists(atPath: HALF) ? load(HALF) : h }

func apply(_ file: String, _ record: String?) {
  let layout = load(file), h = readDevice(); var w = layout
  if let record, FileManager.default.fileExists(atPath: record), case let last = load(record), knows(before(h), last) {
    let m = merge(layout, last, before(h)); w = m.want
    (lines(m.kept, layout, before(h), "KEPT ") + lines(m.over, layout, before(h), "OVER ")).forEach { print($0) } }
  let holds = (1..<9).flatMap { l in (0..<6).filter { w["tap \(l) \($0)"]! != 0 || w["held \(l) \($0)"]! != 0 } }.count
  if holds > TAPHOLDS { die("napectl: \(holds) buttons would have both a press and a hold, the trackball keeps \(TAPHOLDS)") }
  if pairs(w).count > SLOTS { die("napectl: \(pairs(w).count) two-button presses, the trackball keeps \(SLOTS)") }
  let remember = { if let record { try? FileManager.default.createDirectory(atPath: (record as NSString).deletingLastPathComponent, withIntermediateDirectories: true)
    try? FileManager.default.contents(atPath: file)?.write(to: URL(fileURLWithPath: record), options: .atomic) }
    try? FileManager.default.removeItem(atPath: HALF) }
  var d = Set(diff(w, h))
  if d.isEmpty { remember(); print("already applied: \(count(w)) settings match"); exit(0) }
  handsOff()                                           // a button that stays down stops it here, before anything is written
  let f = DateFormatter(); f.locale = Locale(identifier: "en_US_POSIX"); f.dateFormat = "yyyyMMdd-HHmmss"
  let dir = DIR + "/backups"
  try? FileManager.default.createDirectory(atPath: dir, withIntermediateDirectories: true)
  let name = "\(dir)/device-\(f.string(from: Date()))"; var bak = name + ".json", n = 2
  while FileManager.default.fileExists(atPath: bak) { bak = "\(name)-\(n).json"; n += 1 }      // two in one second: neither is written over
  // From here on the trackball may end up with half of it, if the cable slips: HALF says so.
  do { try toJSON(h).write(toFile: bak, atomically: true, encoding: .utf8)
    if !FileManager.default.fileExists(atPath: HALF) { try FileManager.default.copyItem(atPath: bak, toPath: HALF) } } catch { die("napectl: backup failed, nothing written") }
  [SIGINT, SIGHUP, SIGTERM, SIGPIPE].forEach { signal($0, SIG_IGN) }   // stopping half way would leave dead buttons
  print("backup: \(bak)"); fflush(stdout)
  // One that was made plain in Keychron's launcher reads back empty but still takes its place, and writing it again would need another.
  // So its old place is given up while the key is plain. For that moment it does what a press will do, in case the cable slips just then.
  for l in 1..<9 { for c in 0..<6 where (w["tap \(l) \(c)"]! | w["held \(l) \(c)"]!) != 0 && (h["tap \(l) \(c)"]! | h["held \(l) \(c)"]!) == 0 {
    let v = w["tap \(l) \(c)"]!; _ = put([5, UInt8(l), 0, UInt8(c), hi(v), lo(v)], echo: 4); _ = putOpt([167, 47, UInt8(l), 0, UInt8(c)], echo: 1); d.insert("key \(l) \(c)") } }
  for l in 1..<9 {
    for c in 0..<7 where d.contains("key \(l) \(c)") { let v = w["key \(l) \(c)"]!; _ = put([5, UInt8(l), 0, UInt8(c), hi(v), lo(v)], echo: 4) }
    for k in 0..<2 where d.contains("knob \(l) \(k)") { let v = w["knob \(l) \(k)"]!; _ = put([21, UInt8(l), 0, UInt8(k), hi(v), lo(v)], echo: 4) }
  }
  // Press-and-hold buttons next. One whose key changed type reads back empty but still holds its place (25 in all) until it is
  // deleted, so delete every one the file does not want before writing the ones it does.
  if d.contains(where: { $0.hasPrefix("tap ") || $0.hasPrefix("held ") || $0.hasPrefix("term ") || $0.hasPrefix("key ") }) {
    for l in 1..<9 { for c in 0..<6 where w["tap \(l) \(c)"]! == 0 && w["held \(l) \(c)"]! == 0 {
      _ = putOpt([167, 47, UInt8(l), 0, UInt8(c)], echo: 1) } }
  }
  for l in 1..<9 {
    for c in 0..<6 where !d.isDisjoint(with: ["key \(l) \(c)", "tap \(l) \(c)", "held \(l) \(c)", "term \(l) \(c)"]) {
      let a = w["tap \(l) \(c)"]!, b = w["held \(l) \(c)"]!, m = w["term \(l) \(c)"]!
      _ = put([167, 37, UInt8(l), 0, UInt8(c), lo(a), hi(a), lo(b), hi(b), lo(m), hi(m)], echo: 2)
    }
  }
  if (0..<4).contains(where: { d.contains("gesture \($0)") }) {
    _ = put([167, 41] + (0..<4).flatMap { [lo(w["gesture \($0)"]!), hi(w["gesture \($0)"]!)] }, echo: 2)
  }
  if d.contains(where: { $0.hasPrefix("pair ") }) {    // they are a list: clear it, then write it again
    _ = put([167, 46, 255], echo: 2)
    for (i, n) in pairs(w).enumerated() {
      let v = { (f: String) in w["pair \(n) \(f)"]! }, m = v("wait"), a = v("press"), b = v("hold")
      _ = put([167, 39, UInt8(i), lo(m), hi(m), UInt8(v("modes")), UInt8(v("buttons")), lo(a), hi(a), lo(b), hi(b)], echo: 2)
    }
  }
  if d.contains(where: { $0.hasPrefix("speed ") }) { setSpeeds(w) }
  // Last: this is the change that turns the pointer.
  for l in 1..<9 where d.contains("angle \(l)") {
    let v = w["angle \(l)"]!
    if put([167, 69, UInt8(l), lo(v), hi(v)], echo: 2)[2] != 0 { print("layer \(l): angle refused") }
  }
  let after = readDevice(), left = diff(w, after)
  lines(left, w, after, "NOT SET ").forEach { print($0) }
  if left.isEmpty { remember() }
  print(left.isEmpty ? "applied: \(d.count) changed, all \(count(w)) settings read back correctly" : "\(left.count) settings did not take")
  exit(left.isEmpty ? 0 : 1)
}

switch args.count > 1 ? args[1] : "" {
case "dump": print(toJSON(readDevice()))
case "check" where args.count == 3 || args.count == 4:
  let layout = load(args[2]), h = readDevice(); var w = layout
  if args.count == 4, FileManager.default.fileExists(atPath: args[3]), case let last = load(args[3]), knows(before(h), last) {
    let m = merge(layout, last, before(h)); w = m.want; lines(m.kept, layout, before(h), "KEPT ").forEach { print($0) } }
  let d = diff(w, h); lines(d, w, h).forEach { print($0) }
  print(d.isEmpty ? "same: \(count(w)) settings match" : "\(d.count) of \(count(w)) settings differ"); exit(d.isEmpty ? 0 : 1)
case "apply" where args.count == 3 || args.count == 4: apply(args[2], args.count == 4 ? args[3] : nil)
case "status":
  let l = Int(ask([163], echo: 1)[1]), b = askOpt([167, 49], echo: 2), down = buttons()
  print("mode \(l)\nbattery \(b.map { Int($0[2]) } ?? -1)\nbuttons \(down == 0 ? "up" : said(down))\nfirmware \(firmware())\nspeed \((askOpt([167, 68, 1], echo: 2)?[2] ?? 1) == 0 ? speed(l > 8 ? 1 : l) : -1)\nangle \(askOpt([167, 68, 1], echo: 2).map { $0[2] == 0 ? Int($0[3]) | Int($0[4]) << 8 : -1 } ?? -1)")
case "buttons": print(said(buttons(), " "))
case "mode" where args.count == 3 && (1...8).contains(Int(args[2]) ?? 0): _ = putOpt([167, 45, UInt8(args[2])!], echo: 2)
case "watch": watch(args.count > 2 ? Double(args[2]) ?? 60 : 60)
default: die("usage: napectl dump | check FILE [RECORD] | apply FILE [RECORD] | status | mode N | buttons | watch [SECONDS] | keyboard [NAME]", 2)
}
