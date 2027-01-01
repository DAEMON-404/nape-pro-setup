// A pretend Nape Pro for the tests. napectl is built with this instead of IOKit (-D PRETEND), so a real trackball can't be reached.
// What it knows is kept in the file $PRETEND. How it can misbehave is set with the other variables:
//   PRETEND_AWAY         not plugged in                      PRETEND_FIRMWARE     what it says its version is
//   PRETEND_TWO          two of them are plugged in          PRETEND_OPEN         what macOS says when it is opened, as a number
//   PRETEND_MUTE         it answers nothing at all           PRETEND_LOST         a question, such as "167 40 3", whose first answer gets lost
//   PRETEND_OLD          firmware without angles and speeds for each layer: it doesn't know those questions
//   PRETEND_DOWN         the buttons that are down, as bits (1 is 03, 2 is 04, 4 is 01, 8 is 02, 16 is M1, 32 is M2)
//   PRETEND_DOWN_AFTER   only after this many writes         PRETEND_DOWN_FOR     only until it was asked this many times
//   PRETEND_PATIENCE     seconds napectl waits for a button  PRETEND_SILENT       doesn't say which buttons are down
//   PRETEND_UNPLUG_AFTER the cable comes out after this many writes
//   PRETEND_DEAF         says yes to every write and does nothing
//   PRETEND_SLOW         milliseconds for each write         PRETEND_LOG          a file with every write, one a line
import Foundation

typealias IOReturn = Int32
final class IOHIDDevice: NSObject { let place: Int; init(_ place: Int = 1) { self.place = place } }
final class IOHIDManager: NSObject {}
final class IOHIDValue: NSObject {}
final class IOHIDElement: NSObject {}
let kIOReturnSuccess: IOReturn = 0, kIOHIDReportTypeOutput = 1
let kIOHIDVendorIDKey = "V", kIOHIDProductIDKey = "P", kIOHIDDeviceUsagePageKey = "UP", kIOHIDDeviceUsageKey = "U", kIOHIDLocationIDKey = "L"
let ENV = ProcessInfo.processInfo.environment
let store = ENV["PRETEND"]!
func num(_ k: String) -> Int? { ENV["PRETEND_" + k].flatMap(Int.init) }
let PATIENCE = Double(num("PATIENCE") ?? 20)

typealias ReportCB = (UnsafeMutableRawPointer?, IOReturn, UnsafeMutableRawPointer?, Int, UInt32, UnsafeMutablePointer<UInt8>, Int) -> Void
var reply: ReportCB = { _, _, _, _, _, _, _ in }, inbuf: UnsafeMutablePointer<UInt8>! = nil

// ---- everything it remembers, in one flat list ----
let KNOBS = 63, HOLDS = 81, HOLDN = 40, PAIRS = HOLDS + HOLDN * 6, GEST = PAIRS + 30 * 5, ANG = GEST + 4, MODE = ANG + 9
let OWN = MODE + 1, SPEEDS = OWN + 9, COMMON = SPEEDS + 45, TOTAL = COMMON + 6
var S = [UInt16](repeating: 0, count: TOTAL)
func load() {
  if let d = FileManager.default.contents(atPath: store), d.count == TOTAL * 2 { S = d.withUnsafeBytes { Array($0.bindMemory(to: UInt16.self)) }; return }
  S[MODE] = 1; for l in 0..<9 { S[OWN + l] = 255; factory(l); S[ANG + l] = UInt16(max(0, l - 1) * 45) }      // as firmware 1.3.3 comes: each layer turned an eighth further
  for s in 0..<5 { S[COMMON + s] = UInt16([400, 800, 1600, 3200, 4000][s]) }; S[COMMON + 5] = 2 }
func factory(_ l: Int) { for s in 0..<5 { S[SPEEDS + l * 5 + s] = UInt16([400, 800, 1600, 3200, 4000][s]) } }
func save() { try! S.withUnsafeBytes { Data($0) }.write(to: URL(fileURLWithPath: store)) }
var writes = 0, unplugged = false, asked = 0, lost = false
/// $PRETEND_DOWN: the buttons that are down, from the start or after $PRETEND_DOWN_AFTER writes, for ever or until it was asked $PRETEND_DOWN_FOR times
func down() -> Int { writes >= num("DOWN_AFTER") ?? 0 && asked < num("DOWN_FOR") ?? .max ? num("DOWN") ?? 0 : 0 }
func note(_ s: String) { guard let p = ENV["PRETEND_LOG"] else { return }
  if !FileManager.default.fileExists(atPath: p) { FileManager.default.createFile(atPath: p, contents: nil) }
  let h = FileHandle(forWritingAtPath: p)!; h.seekToEndOfFile(); h.write((s + "\n").data(using: .utf8)!); h.closeFile() }

// A press-and-hold button: used, layer, column, press, hold, time. used: 0 free, 1 live, 2 left over (reads back empty, still takes a place)
func slot(_ l: Int, _ c: Int, live: Bool) -> Int? { (0..<HOLDN).first { let b = HOLDS + $0 * 6; return (live ? S[b] == 1 : S[b] != 0) && Int(S[b+1]) == l && Int(S[b+2]) == c } }
func writing(_ p: [UInt8]) -> Bool { [5, 21].contains(p[0]) || p[0] == 167 && [35, 37, 39, 41, 45, 46, 47, 63, 65, 69].contains(p[1]) }
func answer(_ p: [UInt8]) -> [UInt8]? {
  var r = p; func w16(_ at: Int, _ v: UInt16) { r[at] = UInt8(v & 255); r[at+1] = UInt8(v >> 8) }
  func le(_ at: Int) -> UInt16 { UInt16(p[at]) | UInt16(p[at+1]) << 8 }
  if ENV["PRETEND_OLD"] != nil, p[0] == 167, (62...69).contains(p[1]) { r[0] = 255; return r }      // how it says that it doesn't know
  switch (p[0], p[1]) {
  case (161, _): for (i, c) in (ENV["PRETEND_FIRMWARE"] ?? "v1.3.3-ZK Nov 10 2026").utf8.prefix(30).enumerated() { r[1 + i] = c; r[2 + i] = 0 }
  case (17, _): r[1] = 9
  case (18, _): let off = (Int(p[1]) << 8 | Int(p[2])) / 2; for i in 0..<Int(p[3]) / 2 { r[4+2*i] = UInt8(S[off+i] >> 8); r[5+2*i] = UInt8(S[off+i] & 255) }
  case (5, _): S[Int(p[1]) * 7 + Int(p[3])] = UInt16(p[4]) << 8 | UInt16(p[5]); if let s = slot(Int(p[1]), Int(p[3]), live: true) { S[HOLDS + s*6] = 2 }
  case (20, _): let v = S[KNOBS + Int(p[1]) * 2 + Int(p[3])]; r[4] = UInt8(v >> 8); r[5] = UInt8(v & 255)
  case (21, _): S[KNOBS + Int(p[1]) * 2 + Int(p[3])] = UInt16(p[4]) << 8 | UInt16(p[5])
  case (167, 38): for i in 5...10 { r[i] = 0 }; if let s = slot(Int(p[2]), Int(p[4]), live: true) { let b = HOLDS + s*6; w16(5, S[b+3]); w16(7, S[b+4]); w16(9, S[b+5]) }
  case (167, 37):
    let l = Int(p[2]), c = Int(p[4])
    if le(5) == 0 && le(7) == 0 && slot(l, c, live: true) == nil { break }
    let s = slot(l, c, live: true) ?? ((0..<HOLDN).filter { S[HOLDS + $0*6] != 0 }.count < 25 ? (0..<HOLDN).first { S[HOLDS + $0*6] == 0 } : nil)
    if let s { let b = HOLDS + s*6; S[b] = 1; S[b+1] = UInt16(l); S[b+2] = UInt16(c); S[b+3] = le(5); S[b+4] = le(7); S[b+5] = le(9) }
  // A place only comes free while the key is plain. Asked for earlier, the real one keeps it taken.
  case (167, 47): if S[Int(p[2]) * 7 + Int(p[4])] == 32297 { r[2] = 0; break }; while let s = slot(Int(p[2]), Int(p[4]), live: false) { S[HOLDS + s*6] = 0 }; r[2] = 0
  case (167, 40): let b = PAIRS + Int(p[2]) * 5; if S[b+3] == 0 { for i in 3...10 { r[i] = 0 }; break }; w16(3, S[b+2]); r[5] = UInt8(S[b+4]); r[6] = UInt8(S[b+3]); w16(7, S[b]); w16(9, S[b+1])
  case (167, 39): let b = PAIRS + Int(p[2]) * 5; S[b+2] = le(3); S[b+4] = UInt16(p[5]); S[b+3] = UInt16(p[6]); S[b] = le(7); S[b+1] = le(9)
  case (167, 46): for i in 0..<150 { S[PAIRS + i] = 0 }
  case (167, 42): for i in 0..<4 { w16(2 + 2*i, S[GEST + i]) }
  case (167, 41): for i in 0..<4 { S[GEST + i] = le(2 + 2*i) }
  case (167, 68): r[2] = 0; w16(3, S[ANG + Int(p[2])])
  case (167, 69): S[ANG + Int(p[2])] = le(3); r[2] = 0
  case (167, 64): r[2] = UInt8(S[OWN + Int(p[2])])
  case (167, 65): let l = Int(p[2]); if S[OWN + l] > 4 { factory(l) }; S[OWN + l] = UInt16(p[3]); r[2] = 0    // its first own slot resets all five
  case (167, 62): r[2] = 0; r[3] = p[3]; r[4] = 0; w16(5, S[SPEEDS + Int(p[2]) * 5 + Int(p[3])])
  case (167, 63): let v = le(4); S[SPEEDS + Int(p[2]) * 5 + Int(p[3])] = min(4000, max(400, v)); r[2] = 0
  case (167, 33): r[2] = UInt8(S[COMMON + 5])
  case (167, 36): w16(2, S[COMMON + Int(p[2])])
  case (167, 35): S[COMMON + Int(p[2])] = le(3)
  case (167, 49): r[2] = 87
  case (167, 45): S[MODE] = UInt16(p[2])
  case (163, _): r[1] = UInt8(S[MODE])
  case (2, 3): if ENV["PRETEND_SILENT"] != nil { return nil }; r[3] = UInt8(down()); if r[3] != 0 { asked += 1 }
  default: return nil }
  return r
}
func IOHIDManagerCreate(_ a: CFAllocator?, _ o: Int) -> IOHIDManager { IOHIDManager() }
func IOHIDManagerSetDeviceMatching(_ m: IOHIDManager, _ d: CFDictionary) {}
func IOHIDManagerCopyDevices(_ m: IOHIDManager) -> NSSet? { ENV["PRETEND_AWAY"] != nil ? nil : NSSet(array: ENV["PRETEND_TWO"] != nil ? [IOHIDDevice(1), IOHIDDevice(2)] : [IOHIDDevice()]) }
func IOHIDDeviceGetProperty(_ d: IOHIDDevice, _ k: CFString) -> CFTypeRef? { d.place as CFNumber }
func IOHIDDeviceOpen(_ d: IOHIDDevice, _ o: Int) -> IOReturn { load(); return IOReturn(truncatingIfNeeded: num("OPEN") ?? 0) }
func IOHIDDeviceRegisterInputReportCallback(_ d: IOHIDDevice, _ b: UnsafeMutablePointer<UInt8>, _ n: Int, _ c: @escaping ReportCB, _ x: Int?) { reply = c; inbuf = b }
func IOHIDDeviceScheduleWithRunLoop(_ d: IOHIDDevice, _ l: CFRunLoop?, _ m: CFString) {}
func IOHIDDeviceSetReport(_ d: IOHIDDevice, _ t: Int, _ id: Int, _ p: inout [UInt8], _ n: Int) -> IOReturn {
  if unplugged { return -536870208 }
  if ENV["PRETEND_MUTE"] != nil { return 0 }
  if !lost, ENV["PRETEND_LOST"] == p.prefix(3).map(String.init).joined(separator: " ") { lost = true; return 0 }
  let w = writing(p)
  if w, let n = num("UNPLUG_AFTER"), writes >= n { unplugged = true; return -536870208 }
  let was = S, r = answer(p); if w, ENV["PRETEND_DEAF"] != nil { S = was }     // it says yes and does nothing
  if w, let ms = num("SLOW") { usleep(UInt32(ms) * 1000) }
  if w { if down() != 0 { note("STUCK") }; writes += 1; note(p.prefix(11).map(String.init).joined(separator: " ")); save() }
  if let r { for i in 0..<32 { inbuf[i] = r[i] }; reply(nil, 0, nil, 0, 0, inbuf, 32) }
  return 0
}
// only `watch` uses these
func IOHIDManagerRegisterInputValueCallback(_ m: IOHIDManager, _ c: @escaping (UnsafeMutableRawPointer?, IOReturn, UnsafeMutableRawPointer?, IOHIDValue) -> Void, _ x: Int?) {}
func IOHIDValueGetElement(_ v: IOHIDValue) -> IOHIDElement { IOHIDElement() }
func IOHIDValueGetIntegerValue(_ v: IOHIDValue) -> Int { 0 }
func IOHIDElementGetUsagePage(_ e: IOHIDElement) -> UInt32 { 0 }
func IOHIDElementGetUsage(_ e: IOHIDElement) -> UInt32 { 0 }
func IOHIDManagerScheduleWithRunLoop(_ m: IOHIDManager, _ l: CFRunLoop?, _ s: CFString) {}
func IOHIDManagerOpen(_ m: IOHIDManager, _ o: Int) -> IOReturn { 0 }
