// The app's own code with everything it can touch taken away: no trackball, no keys, no clipboard, no pointer, no preferences, no menu bar,
// nothing on the screen, nothing opened and no program started. tests/test_app.py builds it from mac/app/*.swift with this in place of main.swift.
// A name declared here wins from the one macOS has.
import Cocoa
import Carbon.HIToolbox
import IOKit.hid
import UniformTypeIdentifiers

var sent: [[UInt8]] = [], opened: [String] = [], started: [String] = [], answers: [String: (Int32, String)] = [:], taken: Set<UInt32> = [], drawn = 0
var pointer = NSPoint.zero, clipboard = "https://example.com/x", looked = 0, front: NSRunningApplication?, shown: Set<ObjectIdentifier> = [], keyIsDown = true, onScreen: [[String: Any]] = []
@discardableResult func IOHIDDeviceSetReport(_: IOHIDDevice, _: IOHIDReportType, _: CFIndex, _ p: UnsafePointer<UInt8>, _: CFIndex) -> IOReturn { sent.append(Array(UnsafeBufferPointer(start: p, count: 4))); return 0 }
@discardableResult func IOHIDManagerOpen(_: IOHIDManager, _: IOOptionBits) -> IOReturn { 0 }
func IOHIDEventSystemClientCopyServices(_: IOHIDEventSystemClient) -> CFArray? { nil }
@discardableResult func InstallEventHandler(_: EventTargetRef!, _: EventHandlerUPP!, _: Int, _: UnsafePointer<EventTypeSpec>!, _: UnsafeMutableRawPointer!, _: UnsafeMutablePointer<EventHandlerRef?>!) -> OSStatus { noErr }
@discardableResult func RegisterEventHotKey(_ key: UInt32, _: UInt32, _: EventHotKeyID, _: EventTargetRef!, _: OptionBits, _: UnsafeMutablePointer<EventHotKeyRef?>!) -> OSStatus { taken.contains(key) ? OSStatus(eventHotKeyExistsErr) : noErr }
@discardableResult func UnregisterEventHotKey(_: EventHotKeyRef!) -> OSStatus { noErr }
@discardableResult func CGWarpMouseCursorPosition(_ p: CGPoint) -> CGError { pointer = NSPoint(x: p.x, y: NSScreen.screens[0].frame.maxY - p.y); return .success }
@discardableResult func CGAssociateMouseAndMouseCursorPosition(_: boolean_t) -> CGError { .success }
func NSTemporaryDirectory() -> String { DIR + "/" }
func CGWindowListCopyWindowInfo(_: CGWindowListOption, _: CGWindowID) -> CFArray? { onScreen as CFArray }
enum CGEventSource { static func keyState(_: CGEventSourceStateID, key _: CGKeyCode) -> Bool { keyIsDown }; static func secondsSinceLastEventType(_: CGEventSourceStateID, eventType _: CGEventType) -> Double { 999 } }
enum NSStatusBar { final class Item { var menu: NSMenu?, button: NSButton?, length: CGFloat = 0 }; struct Bar { func statusItem(withLength _: CGFloat) -> Item { Item() } }; static let system = Bar() }
final class UserDefaults { static let standard = UserDefaults(); private var kept: [String: Any] = [:]
  func set(_ v: Any?, forKey k: String) { kept[k] = v }; func string(forKey k: String) -> String? { kept[k] as? String }; func dictionary(forKey k: String) -> [String: Any]? { kept[k] as? [String: Any] } }
enum NSPasteboard { struct Board { func string(forType _: AppKit.NSPasteboard.PasteboardType) -> String? { looked += 1; return clipboard } }; static let general = Board() }
extension NSEvent { @nonobjc class var mouseLocation: NSPoint { pointer } }
extension FloatingPanel {
  override func orderFrontRegardless() { shown.insert(ObjectIdentifier(self)) }
  override func makeKeyAndOrderFront(_: Any?) { shown.insert(ObjectIdentifier(self)) }
  override func orderOut(_: Any?) { shown.remove(ObjectIdentifier(self)) }
  override var isVisible: Bool { shown.contains(ObjectIdentifier(self)) } }
extension LiveView { override var needsDisplay: Bool { get { super.needsDisplay } set { if newValue { drawn += 1 }; super.needsDisplay = newValue } } }
/// It starts nothing. It writes down what was asked for and says what `answers` has for that program.
final class Process {
  var executableURL: URL?, arguments: [String]?, environment: [String: String]?, standardOutput: Any?, standardError: Any?, standardInput: Any?, terminationStatus: Int32 = 0
  func waitUntilExit() {}
  func run() throws {
    let name = executableURL!.lastPathComponent, line = ([name] + (arguments ?? [])).joined(separator: " "), (code, says) = answers[name] ?? (0, ""), end = (standardOutput as! Pipe).fileHandleForWriting
    terminationStatus = code; DispatchQueue.main.async { started.append(line) }; end.write(Data(says.utf8)); try end.close() } }
final class NSWorkspace {
  typealias Real = AppKit.NSWorkspace; typealias OpenConfiguration = Real.OpenConfiguration; typealias Then = (NSRunningApplication?, Error?) -> Void
  static let shared = NSWorkspace(), didActivateApplicationNotification = Real.didActivateApplicationNotification, didTerminateApplicationNotification = Real.didTerminateApplicationNotification
  static let didWakeNotification = Real.didWakeNotification, applicationUserInfoKey = Real.applicationUserInfoKey
  let notificationCenter = NotificationCenter(); var runningApplications: [NSRunningApplication] = []; var frontmostApplication: NSRunningApplication? { front }
  var installed: [String: URL] = [:], forLinks: [URL] = [], forPages: [URL] = [], forPrograms: [URL] = []
  func icon(forFile _: String) -> NSImage { NSImage() }
  @discardableResult func open(_ u: URL) -> Bool { opened.append(u.absoluteString); return true }
  func open(_ u: URL, configuration c: OpenConfiguration, completionHandler _: Then? = nil) { opened.append((c.activates ? "" : "behind ") + u.absoluteString) }
  func open(_ u: [URL], withApplicationAt a: URL, configuration _: OpenConfiguration, completionHandler _: Then? = nil) { opened += u.map { "\($0.absoluteString) in \(a.lastPathComponent)" } }
  func openApplication(at u: URL, configuration _: OpenConfiguration, completionHandler _: Then? = nil) { opened.append(u.lastPathComponent) }
  func urlForApplication(withBundleIdentifier id: String) -> URL? { installed[id] }
  func urlForApplication(toOpen _: UTType) -> URL? { URL(fileURLWithPath: "/pretend/Editor.app") }
  func urlsForApplications(toOpen _: URL) -> [URL] { forLinks }
  func urlsForApplications(toOpen t: UTType) -> [URL] { t == .html ? forPages : forPrograms } }
final class Pretend: NSRunningApplication, @unchecked Sendable {
  let name: String, id: pid_t, bundle: String; init(_ n: String = "Pretend", _ i: pid_t = 900_000, bundle b: String = "pretend") { name = n; id = i; bundle = b; super.init() }
  override var activationPolicy: NSApplication.ActivationPolicy { .regular }; override var bundleIdentifier: String? { bundle }; override var localizedName: String? { name }
  override var processIdentifier: pid_t { id }; override var bundleURL: URL? { URL(fileURLWithPath: "/pretend/\(name).app") }; override var icon: NSImage? { nil }; override var isTerminated: Bool { false }
  override func isEqual(_ other: Any?) -> Bool { (other as? Pretend) === self }; override var hash: Int { Int(id) }
  override func terminate() -> Bool { opened.append("quit"); return true } }

guard DIR.contains("/nape-tests-"), NSHomeDirectory().contains("/nape-tests-"), class_getMethodImplementation(FloatingPanel.self, #selector(NSWindow.orderFrontRegardless)) != class_getMethodImplementation(NSPanel.self, #selector(NSWindow.orderFrontRegardless)) else { print("WRONG place to run this"); exit(2) }
NSApplication.shared.setActivationPolicy(.prohibited)
var wrong = 0
func wait(_ secs: Double) { RunLoop.main.run(until: Date().addingTimeInterval(secs)) }
func until(_ secs: Double = 5, _ done: () -> Bool) { let end = Date().addingTimeInterval(secs); while !done() && Date() < end { wait(0.01) } }     // a busy Mac takes longer, so wait for the thing itself
func check(_ what: String, _ got: String, _ want: String) { if got != want { wrong += 1; print("WRONG \(what): \(got.isEmpty ? "nothing" : got), not \(want.isEmpty ? "nothing" : want)") } }
/// For what has to happen within a part of a second: on a busy Mac one of five goes will do.
func soon(_ what: String, _ want: String, _ go: () -> String) { var got = go(); for _ in 0..<4 where got != want { got = go() }; check(what, got, want) }
let middle = NSPoint(x: NSScreen.screens[0].frame.midX, y: NSScreen.screens[0].frame.midY), screen = NSScreen.screens[0].frame

// ---- what a private key, a place on the ring or the menu does ----
/// What was opened or started by it, or else what it said.
func gives(_ what: String, _ name: String = "", _ label: String? = nil) -> String {
  opened = []; started = []; nape.note.view.words = NSAttributedString(); nape.act(what, name, label)
  until(1) { !opened.isEmpty || !started.isEmpty || nape.note.view.words.length > 0 }; return opened.first ?? started.first ?? nape.note.view.words.string }
func app(_ name: String, _ id: String, _ version: String = "1.0") -> URL {      // a folder that macOS takes for an app
  let u = URL(fileURLWithPath: "\(DIR)/apps/\(name).app"), info = ["CFBundleIdentifier": id, "CFBundleShortVersionString": version] as NSDictionary
  try! FileManager.default.createDirectory(at: u.appendingPathComponent("Contents"), withIntermediateDirectories: true); info.write(to: u.appendingPathComponent("Contents/Info.plist"), atomically: true); return u }
let ws = NSWorkspace.shared, safari = Pretend("Safari", 900_001, bundle: "browser"), notes = Pretend("Notes", 900_002)
ws.runningApplications = [safari, notes]; front = notes; nape.recent = [notes, safari]
check("an app", gives("app", "Safari"), "Safari.app"); check("an app that isn't there", gives("app", "Nowhere"), "Nowhere isn't in Applications")
check("the app in front has no window, so it gets one", gives("app", "Notes"), "Notes.app")
onScreen = [[kCGWindowOwnerPID as String: notes.id, kCGWindowLayer as String: 0, kCGWindowNumber as String: 1]]; check("the app in front has one, so back to the one before", gives("app", "Notes"), "Safari.app"); onScreen = []
check("a folder", gives("folder", "~/Downloads").replacingOccurrences(of: NSHomeDirectory(), with: ""), "file:///Downloads"); check("the settings", gives("edit").components(separatedBy: "/").last!, "settings.toml in Editor.app")
check("the PDF", gives("pdf").components(separatedBy: "/").last!.replacingOccurrences(of: "light", with: "dark"), "cheat-sheet-dark.pdf"); check("a word it doesn't know", gives("dance"), "Nape doesn't know “dance”. In a terminal: nape apply")

ws.forLinks = [app("Browser", "browser"), app("Terminal", "terminal")]; ws.forPages = ws.forLinks + [app("Editor", "editor")]; ws.forPrograms = [app("Terminal", "terminal")]
check("which of them are browsers", ["browser", "terminal", "editor", "pretend"].filter { nape.isBrowser(Pretend(bundle: $0)) }.joined(separator: " "), "browser")
check("the copied link, in an app that is no browser", gives("link"), "https://example.com/x"); front = safari; check("the copied link, in the browser that is in front", gives("link"), "https://example.com/x in Safari.app")
check("an address with the link in it", gives("url", "https://example.org/?q=$LINK"), "https://example.org/?q=https%3A%2F%2Fexample.com%2Fx"); check("an address of another app", gives("url", "things:///show?id=today"), "things:///show?id=today")
check("an address that acts on the window in front", gives("url", "rectangle://execute-action?name=center"), "behind rectangle://execute-action?name=center"); check("no address at all", gives("url", "no address"), "no address isn't an address")
let began = Date(); check("a link with thousands of brackets behind it", linkIn("https://example.com/" + String(repeating: ")", count: 20_000))?.absoluteString ?? "", "https://example.com/"); check("which takes no time", Date().timeIntervalSince(began) < 2 ? "" : "slow", "")
nape.say(String(repeating: "long ", count: 900)); check("a message as long as a book", "\(nape.note.view.words.string.count)", "401")
clipboard = "just words"; for what in ["link", "qr"] { check("\(what) without a link", gives(what), "No link copied") }; check("an address that needs the link", gives("url", "https://example.org/$LINK"), "No link copied")
clipboard = "https://example.com/x"; nape.act("qr", ""); check("the QR code", "\(nape.code.panel.isVisible) \(nape.code.view.link)", "true example.com/x"); nape.act("qr", ""); check("and gone again", "\(nape.code.panel.isVisible)", "false")

let left = "left-half/left-half", next = "next-display|move-to-next-display/next-display"
check("a window, and nothing that can move it", gives("window", left), "Moving windows takes Rectangle or Raycast, and neither is installed")
ws.installed = ["com.raycast.macos": app("Raycast", "com.raycast.macos", "2.0.0")]; check("a window with Raycast 2", gives("window", next), "behind raycast://extensions/raycast/window-management/move-to-next-display")
ws.installed = ["com.raycast.macos": app("Raycast 1", "com.raycast.macos", "1.0.0")]; check("a window with Raycast 1", gives("window", next), "behind raycast://extensions/raycast/window-management/next-display")
ws.installed["com.knollsoft.Rectangle"] = app("Rectangle", "com.knollsoft.Rectangle"); check("a window with both", gives("window", left), "behind rectangle://execute-action?name=left-half")
ws.runningApplications.append(Pretend("Raycast", 900_003, bundle: "com.raycast.macos")); check("a window with both, and only Raycast is running", gives("window", left), "behind raycast://extensions/raycast/window-management/left-half")

// One of Raycast's lists comes to the front. When it is gone, the app from before comes back.
let raycast = ws.runningApplications.last as! Pretend; opened = []; nape.openAddress("raycast://extensions/raycast/clipboard-history/clipboard-history"); check("one of Raycast's lists", opened.joined(), "raycast://extensions/raycast/clipboard-history/clipboard-history")
opened = []; front = raycast; onScreen = [[kCGWindowOwnerPID as String: raycast.id, kCGWindowLayer as String: 8, kCGWindowNumber as String: 2]]; wait(0.6); check("while it is there", opened.joined(), ""); onScreen = []; until(3) { !opened.isEmpty }; check("and when it is gone", opened.joined(), "Notes.app"); front = notes

// Commands. tests/test_app.py runs the script afterwards: what is in the link has to stay text.
clipboard = "https://example.com/?x='$(touch$IFS~/pwned)'&y=`id`;z"; let link = linkIn(clipboard)!
let file = gives("run", "print -r -- \"$LINK\" > ~/got", "Save it"); check("a command", file.components(separatedBy: "/").last!, "Save%20it.command in Terminal.app"); check("and what it says", nape.note.view.words.string, "Save it: example.com")
try! FileManager.default.copyItem(at: URL(string: file.replacingOccurrences(of: " in Terminal.app", with: ""))!, to: URL(fileURLWithPath: DIR + "/script")); try! link.absoluteString.write(toFile: DIR + "/link", atomically: true, encoding: .utf8)
opened = []; nape.act("run", "print -r -- \"$LINK\" > ~/got", "Save it"); wait(0.2); check("the same command again at once is a slip", opened.joined(), "")
nape.config.terminal = "Alacritty"; check("a terminal that can't be given a command", gives("run", "date"), "Alacritty can't be given a command from outside. Put another terminal at [run] in settings.toml")
nape.config.terminal = "Nowhere"; check("a terminal that isn't there", gives("run", "uptime"), "Nowhere isn't in Applications. [run] in settings.toml says which terminal to use"); nape.config.terminal = nil
clipboard = "no link"; check("a command that needs a link", gives("run", "echo $LINK"), "No link copied"); check("a command that needs none", gives("run", "echo hi").components(separatedBy: "/").last!, "echo.command in Terminal.app"); looked = 0; _ = gives("run", "echo ho"); check("which leaves the clipboard alone", "\(looked)", "0")
_ = gives("shortcut", "Read Later"); until(1) { !started.isEmpty }; check("a shortcut", started.joined(), "shortcuts run Read Later"); clipboard = "https://example.com/x"
_ = gives("shortcut", "Save Link"); until(1) { !started.isEmpty }; check("a shortcut gets the link", started.joined().replacingOccurrences(of: "[^ ]*/nape-[-0-9A-F]+", with: "FILE", options: .regularExpression), "shortcuts run Save Link --input-path FILE.txt")
answers["shortcuts"] = (1, "Error: The shortcut couldn’t be found."); _ = gives("shortcut", "Missing"); until(1) { nape.note.view.words.string != "Missing" }; check("a shortcut that isn't there", nape.note.view.words.string, "Missing didn't run. Error: The shortcut couldn’t be found."); answers = [:]

// ---- the ring: hold its buttons, turn the wheel, roll, let go. What was opened? ----
let place = { (s: String) in Place(label: s, what: "url", name: "go:" + s.replacingOccurrences(of: " ", with: "-")) }
nape.config = Config(announce: false, ring: [Page(name: "all", places: Dictionary(uniqueKeysWithValues: WAYS.map { ($0, place($0)) })), Page(name: "gaps", places: ["up": place("second")]), Page(name: "third", places: ["up": place("third")])])
func ring(_ x: CGFloat, _ y: CGFloat, wheel: Int = 0, back: Bool = false) -> String {
  opened = []; pointer = middle; nape.ring.open(holding: 1); if wheel != 0 { nape.ring.view.onWheel(wheel) }
  pointer = NSPoint(x: middle.x + x, y: middle.y + y); if x != 0 || y != 0 { until { nape.ring.view.lean != .zero } } else { wait(0.15) }
  if back { pointer = middle; until { nape.ring.view.lean == .zero } }
  nape.ring.letGo(); until(0.4) { !opened.isEmpty || nape.ring.panel.isVisible }; return opened.first ?? (nape.ring.panel.isVisible ? "still open" : "") }
for (way, x, y) in [("up", 0, 100), ("up-right", 70, 70), ("right", 100, 0), ("down-right", 70, -70), ("down", 0, -100), ("down-left", -70, -70), ("left", -100, 0), ("up-left", -70, 70)] as [(String, CGFloat, CGFloat)] { check("rolled \(way)", ring(x, y), "go:" + way) }
check("next page", ring(0, 100, wheel: 1), "go:second"); check("a place that is empty", ring(0, -100, wheel: 1), ""); check("a little beside it", ring(40, 100, wheel: 1), "go:second"); check("the page before the first is the last", ring(0, 100, wheel: -1), "go:third")
check("rolled back", ring(0, 100, back: true), ""); check("never rolled", ring(0, 0), "still open")
pointer = NSPoint(x: middle.x + 100, y: middle.y); until { nape.ring.view.picked != nil }; nape.ring.view.onClick(); until(0.4) { !opened.isEmpty }; check("then a click", opened.joined(), "go:right")
opened = []; pointer = middle; nape.act("ring", ""); wait(0.1); pointer = NSPoint(x: middle.x + 400, y: middle.y); wait(0.1); check("opened from the menu, the pointer is far away", nape.ring.view.picked ?? "", "")
pointer = NSPoint(x: middle.x, y: middle.y - 100); until { nape.ring.view.picked != nil }; nape.ring.view.onClick(); until(0.4) { !opened.isEmpty }; check("and then on a place", opened.joined(), "go:down")
pointer = middle; nape.ring.open(holding: 1); pointer = NSPoint(x: middle.x + 100, y: middle.y); until { nape.ring.view.picked != nil }; opened = []; keyIsDown = false; until(3) { !nape.ring.panel.isVisible }; wait(0.1); check("letting go was missed", "\(nape.ring.panel.isVisible) \(opened.joined())", "false "); keyIsDown = true
nape.ring.open(holding: 1); nape.key(Ring.ESC, down: true); check("Esc", "\(nape.ring.panel.isVisible)", "false"); nape.config.ring = []; check("an empty ring", gives("ring"), "The ring is empty. Put a page like [ring.Apps] into settings.toml")

// ---- the buttons follow the app in front, but never while one is down or the second set is on ----
func hear(_ b: UInt8...) { var p = b + [UInt8](repeating: 0, count: 32 - b.count); nape.heard(&p) }
func modes() -> String { sent.filter { $0[0] == 167 && $0[1] == 45 }.map { String($0[2]) }.joined(separator: " ") }
func asked() { until { sent.last?.prefix(2) == [2, 3] }; sent.removeAll { $0[0] == 2 } }            // "is a button down?"
nape.device = unsafeBitCast(nape.hid, to: IOHIDDevice.self); hear(163, 1); until { nape.mode == 1 }
sent = []; nape.pinned = 3; nape.sync(after: 0); asked(); hear(2, 3, 0, 0); nape.applicationWillTerminate(Notification(name: Notification.Name("quit"))); check("no settings are in use yet", modes(), ""); nape.stamp = Date()
sent = []; nape.pinned = 3; nape.sync(after: 0); asked(); hear(2, 3, 0, 2); asked(); check("while 04 is down", modes(), "")
hear(2, 3, 0, 0); check("when it is up", modes(), "3"); hear(163, 3); until { nape.mode == 3 }
sent = []; nape.pinned = 4; nape.sync(after: 0); asked(); hear(163, 7); hear(2, 3, 0, 0); wait(0.1); check("the second set came on just before", modes(), "")
nape.sync(after: 0); wait(0.1); hear(2, 3, 0, 0); check("while it is on", modes(), "")
hear(163, 3); asked(); hear(2, 3, 0, 0); check("after it", modes(), "4"); hear(163, 4); until { nape.mode == 4 }
sent = []; hear(163, 7); nape.leaveHeld(); hear(2, 3, 0, 8); check("its button really is down", modes(), ""); nape.leaveHeld(); hear(2, 3, 0, 0); check("nothing is held, so out of the second set", modes(), "4")
hear(163, 4); until { nape.mode == 4 }; nape.pinned = nil; hear(163, 2); until { nape.mode == 2 }; check("a mode chosen in the launcher stays", nape.wanted().map(String.init) ?? "", "2")
nape.pinned = nil; nape.config.apps = ["safari": 2, "notes": 3]; front = safari; check("in Safari", nape.wanted().map(String.init) ?? "", "2"); front = Pretend("Paint"); check("in an app without a mode", nape.wanted().map(String.init) ?? "", "1")
front = .current; check("Spotlight or a password prompt in front", nape.wanted().map(String.init) ?? "", "")
nape.command("mode 4"); check("nape mode Terminal", nape.wanted().map(String.init) ?? "", "4"); nape.command("follow off"); check("nape follow off", "\(nape.follow) \(nape.wanted().map(String.init) ?? "")", "false "); nape.command("mode auto"); check("nape mode auto", "\(nape.follow)", "true")
front = safari; nape.pinned = nil; nape.follow = false; nape.config.follow = false; check("on = false in the settings", nape.wanted().map(String.init) ?? "", "1"); nape.command("mode 4"); check("and then nape mode Terminal", nape.wanted().map(String.init) ?? "", "4"); nape.command("mode auto"); nape.config.follow = true; front = .current
sent = []; hear(163, 9); nape.leaveHeld(); wait(0.1); check("a scroll lock that was set in the launcher", "\(sent.count)", "0"); hear(163, 4); wait(0.1); nape.pinned = nil
sent = []; ["0", "5", "7", "8", "9", "300", "-1"].forEach { nape.command("mode " + $0) }; nape.use(9); wait(0.1); check("a mode that isn't one", "\(modes()) \(nape.pinned.map(String.init) ?? "")", " ")

// ---- "switch tabs", on 01 + M2 here: Control goes down, the wheel gets the tabs, and gives them back when it comes up ----
nape.config = Config(announce: false, hintAfter: 0.2, tabs: 36)
wait(0.1); hear(2, 3, 0, 0); hear(163, 3); until { nape.mode == 3 }; nape.pinned = nil; sent = []          // the first two finish what the part above had begun
nape.control(true); asked(); hear(2, 3, 0, 0); check("Control on the keyboard", modes(), ""); nape.control(false); hear(2, 3, 0, 0)
nape.control(true); asked(); hear(2, 3, 0, 32); check("Control on the keyboard while M2 is down", modes(), ""); nape.control(false); hear(2, 3, 0, 0)
nape.control(true); asked(); nape.control(false); hear(2, 3, 0, 36); check("let go before the trackball had answered", modes(), "")
nape.control(true); asked(); hear(2, 3, 0, 36); check("both held", modes(), "5"); hear(163, 1); hear(163, 5); sent = []
nape.sync(after: 0); wait(0.15); check("the wheel keeps the tabs while they are held", "\(modes()) in \(nape.mode), \(nape.wanted().map(String.init) ?? "")", " in 3, ")
until { nape.note.view.words.string.hasPrefix("Turn the wheel") }; check("and nothing turned", nape.note.view.words.string, "Turn the wheel to go through the tabs"); sent = []
nape.control(false); asked(); hear(2, 3, 0, 4); asked(); check("M2 is up, 01 not yet", modes(), ""); hear(2, 3, 0, 0); check("both are up", modes(), "3"); hear(163, 1); hear(163, 3); wait(0.1)
check("and all is as it was", "\(nape.mode) \(nape.asked) \(nape.pinned.map(String.init) ?? "")", "3 3 ")
nape.note.panel.orderOut(nil); sent = []; nape.control(true); asked(); hear(2, 3, 0, 36); hear(163, 5); nape.control(false); asked(); hear(2, 3, 0, 0); hear(163, 3); wait(0.3); check("let go at once: no advice", nape.note.panel.isVisible ? "a note" : "", "")
sent = []; nape.control(true); asked(); hear(2, 3, 0, 36); hear(163, 5); sent = []; nape.leaveHeld(); hear(2, 3, 0, 36); check("really held", modes(), ""); nape.leaveHeld(); hear(2, 3, 0, 0); check("nobody said that Control came up", modes(), "3"); nape.control(false); hear(2, 3, 0, 0); hear(163, 3); wait(0.1)
nape.config = Config(announce: false); sent = []; nape.control(true); wait(0.1); check("no buttons for the tabs", "\(sent.count)", "0"); nape.control(false)
hear(163, 2); until { nape.mode == 2 }; nape.pinned = nil

// ---- keys that do one thing for a press and another for a hold, quitting, a saved file ----
nape.config = Config(keys: [Key(key: 1, mods: 0, what: "url", name: "go:hold", short: Do(what: "url", name: "go:press"))], announce: false, madeFrom: "an older one")
soon("two buttons, the second one late, let go at once", "go:press") { opened = []; nape.key(0, down: true); wait(0.05); nape.key(0, down: false); wait(0.3); return opened.joined(separator: " ") }
opened = []; nape.key(0, down: true); until { !opened.isEmpty }; nape.key(0, down: false); wait(0.1); check("and kept down", opened.joined(separator: " "), "go:hold")
front = notes; soon("quit, but let go in time", "") { opened = []; nape.startQuit(); wait(0.1); nape.stopQuit(); wait(0.6); return opened.joined() }; check("and it says so", nape.note.view.words.string, "Notes stays open")
opened = []; nape.startQuit(); until { !opened.isEmpty }; check("quit, and kept holding", opened.joined(), "quit"); front = Pretend("Finder", bundle: "com.apple.finder"); nape.startQuit(); check("quit in the Finder", nape.note.view.words.string, "Nothing to quit here")
started = []; answers["nape"] = (0, "reading settings.toml\n  2 buttons changed, and it is on the trackball\n"); wait(1.1); nape.watchSettings(); until { nape.note.view.words.string.hasPrefix("2 buttons") }; nape.watchSettings(); wait(0.3)
check("settings.toml was saved", started.joined(separator: ", "), "nape saved"); check("and what the command says last", nape.note.view.words.string, "2 buttons changed, and it is on the trackball"); answers = [:]

// ---- the settings that are really there, and the menu made from them ----
func rows(_ m: NSMenu, _ deep: Int = 0) -> [String] { m.items.flatMap { [String(repeating: "    ", count: deep) + ($0.isSeparatorItem ? "-" : $0.title) + ($0.state == .on ? " <" : "")] + ($0.submenu.map { rows($0, deep + 1) } ?? []) } }
func choose(_ path: String...) -> String {                 // clicks its way through the menu. What did that start?
  let m = NSMenu(); nape.menuNeedsUpdate(m); var at: NSMenu? = m, item: NSMenuItem?
  for p in path { item = at?.items.first { $0.title.trimmingCharacters(in: .whitespaces).hasPrefix(p) }; at = item?.submenu }
  guard let item, let a = item.action else { return "there is no \(path.joined(separator: " > "))" }
  started = []; _ = nape.perform(a, with: item); until(1) { !started.isEmpty }; return started.joined() }
nape.loadConfig(force: true); front = safari; hear(163, 2); until { nape.mode == 2 }; hear(167, 49, 80); check("trouble", nape.trouble, "")
let menu = NSMenu(); nape.menuNeedsUpdate(menu); let all = rows(menu)
let expected = ["Browser buttons   battery 80%", "Cheat sheet   (01 + 03)", "The ring   (02 + M1)", "Live view", "Follow the app in front <", "   Browser <", "Safari always gets", "    Browser <", "Buttons that open apps", "    hold 04 + M2   Mail", "        Mail <", "        Notes",
  "    Normally   1600", "        1600 <", "    With 02 held   600", "        1600   (no slowing down)", "Edit settings…", "Quit"].filter { !all.contains($0) }
if !expected.isEmpty { wrong += 1; print("WRONG the menu has no \(expected.joined(separator: ", no "))\n" + all.joined(separator: "\n")) }
check("nothing to undo yet", all.contains("Undo the last change") ? "there is" : "", ""); try! FileManager.default.createDirectory(atPath: DIR + "/backups/before", withIntermediateDirectories: true); FileManager.default.createFile(atPath: DIR + "/backups/before/settings.toml", contents: nil)
check("this app gets another mode", choose("Safari always gets", "Writing"), "nape use Writing Safari"); check("another app on a press", choose("Buttons that open apps", "04 + M2", "Notes"), "nape open 04+M2 Notes"); check("another app on a hold", choose("Buttons that open apps", "hold 04 + M2", "Notes"), "nape open 04+M2 hold Notes")
check("the speed", choose("Pointer speed", "Normally", "2000"), "nape speed 2000"); check("the slow speed", choose("Pointer speed", "With 02", "400"), "nape speed second 400"); check("undo", choose("Undo"), "nape undo")
let f15 = nape.config.keys.last { $0.key == UInt32(kVK_F16) }!; taken = [f15.key]; nape.loadConfig(force: true); check("a key that another app has", nape.trouble, "Another app has taken the key for “\(Nape.called[f15.what] ?? f15.name)”"); taken = []
let json = DIR + "/made/app.json", good = FileManager.default.contents(atPath: json)!
try! FileManager.default.removeItem(atPath: json); nape.loadConfig(); check("no settings", nape.trouble, "Nothing is in use yet. In a terminal: nape apply"); FileManager.default.createFile(atPath: json, contents: Data("{".utf8)); nape.loadConfig(force: true); check("broken settings", nape.trouble, "made/app.json can't be read. In a terminal: nape apply")
FileManager.default.createFile(atPath: json, contents: good); nape.loadConfig(force: true); check("and all is well again", nape.trouble, ""); nape.config.announce = false; nape.config.hintAfter = 0.2
nape.pinned = 3; nape.follow = false; nape.loadConfig(force: true); check("new settings, and the mode somebody chose stays", "\(nape.pinned ?? 0) \(nape.follow)", "3 false"); nape.pinned = 6; nape.loadConfig(force: true); check("unless it is gone", "\(nape.pinned ?? 0)", "0"); nape.follow = true
nape.act("live", ""); nape.loadConfig(force: true); check("new settings while the live view is open", "\(nape.live.panel.isVisible)", "true"); nape.act("live", "")
func card(_ width: CGFloat, old: TimeInterval) { let f = DIR + "/made/card-2.pdf"; var box = CGRect(x: 0, y: 0, width: width, height: 100); let c = CGContext(URL(fileURLWithPath: f) as CFURL, mediaBox: &box, nil)!; c.beginPDFPage(nil); c.endPDFPage(); c.closePDF(); try! FileManager.default.setAttributes([.modificationDate: Date(timeIntervalSinceNow: -old)], ofItemAtPath: f) }
hear(163, 2); until { nape.mode == 2 }; card(300, old: 60); nape.sheet.toggle(); card(400, old: 0); nape.sheet.renew(); check("a new cheat sheet while the old one is open", "\(nape.sheet.view.image?.size.width ?? 0)", "400.0"); nape.sheet.toggle(); try! FileManager.default.removeItem(atPath: DIR + "/made/card-2.pdf"); nape.config.announce = false; nape.config.hintAfter = 0.2

// ---- the hint: the second set is on and nothing is used ----
pointer = middle; hear(163, 7); until(2) { nape.hint.panel.isVisible }; check("the hint", "\(nape.hint.panel.isVisible)", "true"); hear(163, 2); check("and gone", "\(nape.hint.panel.isVisible)", "false")
hear(163, 7); pointer.x += 40; wait(0.5); check("but not when you go on with something", "\(nape.hint.panel.isVisible)", "false"); hear(163, 2); until { nape.mode == 2 }

// ---- practice puts the trackball on a mode where only the click works. However it ends, the other buttons have to come back ----
func practice(_ end: () -> Void) -> String {               // started in mode 2: which modes was the trackball put on, before and after?
  hear(163, 2); until { nape.mode == 2 }; nape.pinned = nil; sent = []; let idle = { hear(2, 3, 0, 0); return !modes().isEmpty }
  nape.practice.toggle(); until(5, idle); let on = modes(); hear(163, 8); sent = []
  end(); until(0.6, idle); let after = modes(); nape.practice.close(); return "\(on), \(after)" }
front = .current
check("practice was closed", practice { nape.practice.close() }, "8, 2")
nape.follow = false; check("practice was closed, and following is off", practice { nape.practice.close() }, "8, 2")
check("Nape was quit during practice", practice { nape.applicationWillTerminate(Notification(name: Notification.Name("quit"))) }, "8, 1")
front = notes; check("the settings were read again during practice", practice { nape.loadConfig(force: true) }, "8, "); front = .current; nape.follow = false; nape.config.announce = false
hear(163, 2); until { nape.layer == 2 }; sent = []; nape.practice.toggle(); until { hear(2, 3, 0, 0); return !modes().isEmpty }; nape.practice.close(); hear(163, 8); wait(0.1); sent = []
nape.sync(after: 0); until(1) { hear(2, 3, 0, 0); return !modes().isEmpty }; check("practice was closed before the trackball had answered", modes(), "2")
hear(163, 2); until { nape.mode == 2 }; nape.pinned = nil; sent = []; nape.practice.toggle(); until { hear(2, 3, 0, 0); return !modes().isEmpty }; hear(163, 8); hear(163, 7); nape.practice.close(); wait(0.1); sent = []; hear(163, 8); wait(0.1)
until(1) { hear(2, 3, 0, 0); return !modes().isEmpty }; check("practice was closed while the second set was on", modes(), "2"); hear(163, 2); until { nape.layer == 2 }
hear(163, 8); until { nape.pinned == 8 }; check("the silent mode chosen in the launcher", nape.wanted().map(String.init) ?? "", "8"); nape.pinned = nil

// A card, done right, and one done wrong twice. The answer comes from the card itself.
hear(163, 2); until { nape.mode == 2 }; nape.pinned = nil; nape.practice.toggle(); hear(163, 8)
func bits(_ b: [String]) -> UInt8 { b.map { UInt8(1 << BUTTONS.firstIndex(of: $0)!) }.reduce(0, |) }
func press(_ w: Card.Way) {
  let first: UInt8 = w.second ? 8 : 0; if w.second { hear(2, 3, 0, 8); wait(0.5) }                     // 02 is the button for the second set
  hear(2, 3, 0, first | bits(w.buttons)); wait(w.hold ? 0.5 : 0.05); hear(2, 3, 0, first); wait(0.05); hear(2, 3, 0, 0); wait(0.05) }
let view = nape.practice.view, card = view.card!
press(card.ways[0]); check("practice, \(card.words)", String(view.message.string.prefix(6)), "Right."); until(3) { view.count == "2 of 10" }; check("the next one", view.count, "2 of 10")
let other = Card.all(Labels.load()!).first { c in c.words != view.card!.words && c.mode == view.card!.mode && !c.ways[0].second && !c.ways[0].hold }!
press(other.ways[0]); check("not that one", view.message.string, "That was \(other.words). Try once more."); press(other.ways[0]); check("twice wrong", String(view.message.string.suffix(20)), "Do it once to go on.")
press(view.card!.ways[0]); check("and then as shown", String(view.message.string.prefix(12)), "There it is."); nape.practice.close(); hear(2, 3, 0, 0); hear(163, 2); until { nape.mode == 2 }

// ---- the live view may stay open all day, so it is only drawn when something moves ----
nape.live.toggle(); until { drawn = 0; wait(0.2); return drawn == 0 }; check("nothing happens", "\(drawn) times", "0 times")
hear(2, 3, 0, 1); until(2) { drawn > 0 }; check("03 goes down", drawn > 0 ? "drawn" : "", "drawn"); hear(2, 3, 0, 0); nape.live.toggle()
wait(0.1); drawn = 0; nape.live.toggle(); until(2) { drawn > 0 }; check("opened once more", drawn > 0 ? "drawn" : "", "drawn")
nape.live.panel.setFrameOrigin(NSPoint(x: screen.minX + 40, y: screen.minY + 60)); nape.live.view.onMoved(); nape.live.toggle(); nape.live.panel.setFrameOrigin(.zero); nape.live.toggle(); check("the live view is where it was left", "\(nape.live.panel.frame.origin)", "\(NSPoint(x: screen.minX + 40, y: screen.minY + 60))")
nape.device = nil; nape.layer = -1; until(2) { !nape.live.panel.isVisible }; check("the cable was pulled", "\(nape.live.panel.isVisible) \(nape.note.view.words.string)", "false The trackball isn't plugged in any more")

// ---- the switcher: the last app first, one icon for one app ----
let apps = [Pretend("One", 900_011), Pretend("Two", 900_012), Pretend("Three", 900_013), Pretend("Two", 900_014)], v = nape.switcher.view; ws.runningApplications = apps; pointer = middle
answers["lsappinfo"] = (0, "\"pid\"=900013 \"StatusLabel\"={ \"label\"=\"12\" }\n\"pid\"=900011 \"StatusLabel\"=[ NULL ]\n"); nape.switcher.open(apps, key: 1); check("one icon for one app", v.apps.map(\.name).joined(separator: " "), "One Two Three")
until(2) { !v.badges.isEmpty }; check("unread messages", v.badges.map { "\($0.key) \($0.value)" }.joined(separator: ", "), "900013 12"); opened = []; nape.switcher.close(go: true); check("held and let go", opened.joined(), "Two.app")
nape.switcher.open(apps, key: 1); v.onWheel(1); check("the wheel", v.apps[v.picked].name, "Three"); v.onWheel(1); check("and round", v.apps[v.picked].name, "One"); opened = []; nape.switcher.close(go: true); check("let go there", opened.joined(), "One.app")
func rolled(to i: Int) -> String { opened = []; pointer = middle; nape.switcher.open(apps, key: 1); let r = v.rect(i); pointer = NSPoint(x: screen.minX + r.midX, y: screen.minY + r.midY); until(1) { v.picked == i }; nape.switcher.close(go: true); return opened.joined() }
check("rolled to the first", rolled(to: 0), "One.app"); check("rolled to the third", rolled(to: 2), "Three.app")
opened = []; pointer = middle; nape.switcher.open(apps, key: 1); pointer = NSPoint(x: screen.minX + v.grid.minX - 300, y: pointer.y); until(1) { v.picked < 0 }; nape.switcher.close(go: true); check("rolled far away: stay here", opened.joined(), "")
opened = []; nape.switcher.open(apps, key: 1); keyIsDown = false; until(3) { !nape.switcher.panel.isVisible }; check("letting go was missed", "\(nape.switcher.panel.isVisible) \(opened.joined())", "false "); keyIsDown = true
check("a press that is over at once", gives("switcher"), "Two.app"); ws.runningApplications = [apps[0]]; check("no other app", gives("switcher"), "No other app is open")

// ---- the wheel ----
func turned(_ all: Int32...) -> String {
  var w = WheelSteps(); return all.compactMap { w.step(NSEvent(cgEvent: CGEvent(scrollWheelEvent2Source: nil, units: .pixel, wheelCount: 1, wheel1: $0, wheel2: 0, wheel3: 0)!)!) }.map(String.init).joined(separator: " ") }
soon("one on, and straight back while it still glides", "1 -1") { turned(10, 8, 4, -10, -8) }
soon("one on, with a tremble in it", "1") { turned(10, 8, -5, 6, 4) }

// ---- the ring near the edge of the screen, which stops the pointer one way and lets it slide on the other ----
nape.config = Config(announce: false, ring: [Page(name: "all", places: Dictionary(uniqueKeysWithValues: WAYS.map { ($0, place($0)) }))])
func flick(_ turns: (degrees: Double, length: CGFloat)..., from p: NSPoint) -> String {
  opened = []; pointer = p; nape.ring.open(holding: 1); wait(0.1)
  for t in turns { for _ in 0..<12 {
    pointer = NSPoint(x: max(screen.minX, min(pointer.x + t.length / 12 * sin(t.degrees * .pi / 180), screen.maxX - 1)), y: max(screen.minY + 1, min(pointer.y + t.length / 12 * cos(t.degrees * .pi / 180), screen.maxY))); wait(0.015) } }
  wait(0.05); nape.ring.letGo(); until(0.3) { !opened.isEmpty }; return opened.first ?? "" }
let bar = NSPoint(x: screen.midX, y: screen.maxY - 5)
for d in [-8, 0, 8] as [Double] { soon("flicked up from a title bar, \(d) degrees off", "go:up") { flick((d, 800), from: bar) } }
check("right and back again in the middle", flick((90, 300), (270, 300), from: middle), ""); check("right, then down", flick((90, 200), (180, 200), from: middle), "go:down-right"); check("and the pointer is back where it was", "\(pointer == middle)", "true")
print("the app: \(wrong) wrong"); exit(wrong == 0 ? 0 : 1)
