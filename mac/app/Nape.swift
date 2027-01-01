// The app itself: what it listens for, which buttons suit the app in front, what the private keys do, and the menu.
import Cocoa
import Carbon.HIToolbox
import CryptoKit
import IOKit.hid
import IOKit.hidsystem

let COMMAND = Notification.Name("io.github.daemon-404.nape-pro-setup.command"), SIGNATURE: OSType = 0x4e415045       // "NAPE", whose keys these are

/// Something to do, as lib/build.py writes it: what, and with which app, address or command.
struct Do: Decodable { let what: String, name: String; enum CodingKeys: String, CodingKey { case what = "do", name } }
/// A key that no keyboard has and only the trackball sends. `short`: what the press does, where press and hold are both done here.
struct Key: Decodable { let key: UInt32, mods: UInt32, what: String, name: String; var short: Do? = nil
  enum CodingKeys: String, CodingKey { case key, mods, what = "do", name, short } }
struct Speeds: Decodable { let pointer: Int, second: Int }
struct Config: Decodable {                                 // made/app.json, written by lib/build.py
  var names: [String: String] = [:], follow = true, apps: [String: Int] = [:], keys: [Key] = []
  var announce: Bool? = nil, repeatAfter: Double? = nil, repeatEvery: Double? = nil, hintAfter: Double? = nil, tabs: Int? = nil, madeFrom: String? = nil, terminal: String? = nil      // tabs: the two buttons for them, as bits
  var speeds: Speeds? = nil, ring: [Page]? = nil, opens: [String: String]? = nil, `where`: [String: String]? = nil, tells: [String: [[String]]]? = nil }

func clean(_ s: String?) -> String { (s ?? "").unicodeScalars.filter { $0.properties.generalCategory != .format }.map(String.init).joined().lowercased() }
func fileName(_ u: URL?) -> String { clean(u?.deletingPathExtension().lastPathComponent) }

let nape = Nape()
final class Nape: NSObject, NSApplicationDelegate, NSMenuDelegate {
  var config = Config(), stamp = Date.distantPast, trouble = ""
  var follow = true, pinned: Int?                          // pinned: a mode somebody chose, until the next app
  let hid = IOHIDManagerCreate(kCFAllocatorDefault, 0), events = IOHIDEventSystemClientCreateSimpleClient(kCFAllocatorDefault)
  var device: IOHIDDevice?, layer = -1, asked = -1, mode = 1, battery = -1, onButtons: ((Int) -> Void)?          // layer: what the trackball is on. mode: the last one that wasn't only held
  var waiting: [(Int) -> Void] = [], syncToken = 0, pressToken = 0, controlToken = 0, controlled = false, early: Do?, quitting: NSRunningApplication?
  var hotkeys: [EventHotKeyRef?] = [], recent: [NSRunningApplication] = [], ran = (what: "", at: Date.distantPast), tried = ""
  lazy var item = NSStatusBar.system.statusItem(withLength: 100)
  let note = Note(), sheet = Sheet(), hint = Hint(), code = Code(), switcher = Switcher(), ring = Ring(), live = Live(), practice = Practice()

  func applicationDidFinishLaunching(_: Notification) {
    let menu = NSMenu(); menu.delegate = self; item.menu = menu
    var kinds = [EventTypeSpec(eventClass: OSType(kEventClassKeyboard), eventKind: UInt32(kEventHotKeyPressed)),
                 EventTypeSpec(eventClass: OSType(kEventClassKeyboard), eventKind: UInt32(kEventHotKeyReleased))]
    InstallEventHandler(GetEventDispatcherTarget(), { _, event, _ in
      var id = EventHotKeyID()
      GetEventParameter(event, EventParamName(kEventParamDirectObject), EventParamType(typeEventHotKeyID), nil, MemoryLayout<EventHotKeyID>.size, nil, &id)
      nape.key(Int(id.id), down: GetEventKind(event) == UInt32(kEventHotKeyPressed)); return noErr }, 2, &kinds, nil, nil)
    loadConfig()

    let ws = NSWorkspace.shared.notificationCenter
    recent = appsFrontToBack()
    ws.addObserver(forName: NSWorkspace.didActivateApplicationNotification, object: nil, queue: .main) { [self] n in
      guard let a = n.userInfo?[NSWorkspace.applicationUserInfoKey] as? NSRunningApplication, a.activationPolicy == .regular else { return }
      recent.removeAll { $0.processIdentifier == a.processIdentifier }; recent.insert(a, at: 0); if practice.panel.isVisible { practice.close() }; pinned = nil; sync() }
    ws.addObserver(forName: NSWorkspace.didTerminateApplicationNotification, object: nil, queue: .main) { [self] _ in recent.removeAll { $0.isTerminated } }
    ws.addObserver(forName: NSWorkspace.didWakeNotification, object: nil, queue: .main) { [self] _ in ask([163]); sync(after: 1); slowRepeat() }
    NSEvent.addGlobalMonitorForEvents(matching: .flagsChanged) { [self] e in if e.keyCode == kVK_Control { control(e.modifierFlags.contains(.control)) } }      // the one kind of key macOS tells every app about
    DistributedNotificationCenter.default().addObserver(forName: COMMAND, object: nil, queue: .main) { [self] n in command(n.object as? String ?? "") }
    startTrackball()
    Timer.scheduledTimer(withTimeInterval: 2, repeats: true) { [self] _ in ask([163]); loadConfig(); watchSettings(); leaveHeld(); sync(after: 0); sheet.renew() }.tolerance = 0.5
    Timer.scheduledTimer(withTimeInterval: 300, repeats: true) { [self] _ in ask([167, 49]); slowRepeat() }.tolerance = 30
    refresh()
  }
  func applicationWillTerminate(_: Notification) { if layer > 1 { use(1) } }      // the trackball keeps its mode, and nobody would be there to change it

  // MARK: settings
  func loadConfig(force: Bool = false) {
    let file = DIR + "/made/app.json"
    guard let when = (try? FileManager.default.attributesOfItem(atPath: file))?[.modificationDate] as? Date else { trouble = "Nothing is in use yet. In a terminal: nape apply"; return }
    if when == stamp && !force { return }
    guard let d = FileManager.default.contents(atPath: file), let c = try? JSONDecoder().decode(Config.self, from: d) else { trouble = "made/app.json can't be read. In a terminal: nape apply"; return }
    if !inUse || c.follow != config.follow { follow = c.follow }      // or it stays the way the menu or `nape follow` left it
    if let p = pinned, c.names["\(p)"] == nil { pinned = nil }
    stamp = when; config = c; trouble = ""
    hotkeys.forEach { if let h = $0 { UnregisterEventHotKey(h) } }; hotkeys = []
    for (i, k) in c.keys.enumerated() {
      var ref: EventHotKeyRef?
      if RegisterEventHotKey(k.key, k.mods, EventHotKeyID(signature: SIGNATURE, id: UInt32(i)), GetEventDispatcherTarget(), OptionBits(kEventHotKeyExclusive), &ref) != noErr { trouble = "Another app has taken the key for “\(Self.called[k.what] ?? k.name)”" }
      hotkeys.append(ref) }
    item.length = c.names.values.map { Self.inBar($0, .labelColor).size().width }.max().map { ceil($0) + 14 } ?? 100      // as wide as the longest name, so that the menu bar doesn't jump
    sync(); slowRepeat(); refresh()
    if live.panel.isVisible { live.close(); live.toggle() }      // it has the words from when it was opened
  }
  /// Until there are settings, what the trackball does is no business of this app.
  var inUse: Bool { stamp != .distantPast }
  static let called = ["switcher": "switch apps", "link": "open copied link", "qr": "qr code", "quit": "quit app", "sheet": "cheat sheet", "pdf": "cheat sheet pdf", "ring": "ring", "live": "live view", "practice": "practice", "edit": "nape settings"]
  /// Saving settings.toml is enough. app.json says which settings.toml it was made from; when that isn't the one that is there, the
  /// nape command puts the new one to use, once. If it can't, it says why, and nothing happens until the file changes again.
  func watchSettings() {
    let file = DIR + "/settings.toml"
    guard let made = config.madeFrom, let when = (try? FileManager.default.attributesOfItem(atPath: file))?[.modificationDate] as? Date, Date().timeIntervalSince(when) > 1,       // the editor may not be done yet
      let d = FileManager.default.contents(atPath: file) else { return }
    let now = SHA256.hash(data: d).map { String(format: "%02x", $0) }.joined()
    if now != made && now != tried { tried = now; tell(["saved"]) } }
  /// What `nape sheet`, `nape mode Browser` and so on send.
  func command(_ c: String) {
    let w = c.split(separator: " ").map(String.init)
    switch w.first ?? "" {
    case "sheet", "pdf", "ring", "live", "practice", "qr": act(w[0], "")
    case "reload": loadConfig(force: true)
    case "follow" where w.count > 1: follow = w[1] == "on"; pinned = nil; sync(after: 0)
    case "mode" where w.count > 1 && (Int(w[1]).map { (1..<QUIET).contains($0) && !passing($0) } ?? true): pinned = Int(w[1]); if pinned == nil { follow = true }; sync(after: 0)
    default: break }
    refresh()
  }

  // MARK: trackball
  func startTrackball() {
    IOHIDManagerSetDeviceMatching(hid, [kIOHIDVendorIDKey: 0x3434, kIOHIDProductIDKey: 0x0440, kIOHIDDeviceUsagePageKey: 0xFF60, kIOHIDDeviceUsageKey: 0x61] as CFDictionary)
    IOHIDManagerRegisterDeviceMatchingCallback(hid, { _, _, _, d in nape.device = d; nape.tried = ""; nape.ask([163]); nape.ask([167, 49]); nape.sync(after: 0.5); [0.5, 3].forEach { DispatchQueue.main.asyncAfter(deadline: .now() + $0) { nape.slowRepeat() } } }, nil)
    IOHIDManagerRegisterDeviceRemovalCallback(hid, { _, _, _, d in guard d == nape.device else { return }; nape.device = nil; nape.layer = -1; nape.battery = -1; nape.waiting = []; nape.hint.layerChanged(); nape.refresh() }, nil)
    IOHIDManagerRegisterInputReportCallback(hid, { _, _, _, _, _, p, n in if n == 32 { nape.heard(p) } }, nil)
    IOHIDManagerScheduleWithRunLoop(hid, CFRunLoopGetMain(), CFRunLoopMode.commonModes.rawValue)
    IOHIDManagerOpen(hid, 0)
  }
  /// At its fastest setting the Mac repeats any held key after a quarter of a second and then 30 times a second, so holding Backspace a little
  /// long takes a whole line. The trackball gets slower repeats of its own: your keyboard keeps yours. They are lost when the cable is pulled.
  func slowRepeat() {
    guard device != nil, let all = IOHIDEventSystemClientCopyServices(events) as? [IOHIDServiceClient] else { return }
    let number = { (s: IOHIDServiceClient, key: String) in IOHIDServiceClientCopyProperty(s, key as CFString) as? Int }
    for s in all where IOHIDServiceClientConformsTo(s, 1, 6) != 0 && number(s, "VendorID") == 0x3434 && number(s, "ProductID") == 0x0440 {
      for (key, secs) in [("HIDInitialKeyRepeat", config.repeatAfter), ("HIDKeyRepeat", config.repeatEvery)] {
        if let secs, case let want = Int(secs * 1_000_000_000), number(s, key) != want { _ = IOHIDServiceClientSetProperty(s, key as CFString, want as CFNumber) } } } }
  /// The trackball passes through mode 1 on its way to another, so wait a moment before calling it a change.
  func settle(_ new: Int) {
    DispatchQueue.main.asyncAfter(deadline: .now() + 0.05) { [self] in
      guard layer == new, !practice.panel.isVisible, new != QUIET || new != asked else { return }       // practice's silent mode is nobody's choice, also when the trackball only says so after it was closed
      if new != asked { pinned = new; asked = new }        // not asked for here, so Keychron's launcher did it: keep it until you change app
      guard mode != new else { return }
      mode = new; refresh(); if config.announce ?? true { sayMode(new) } } }
  func ask(_ b: [UInt8]) {
    guard let d = device else { return }
    var p = b + [UInt8](repeating: 0, count: 32 - b.count); IOHIDDeviceSetReport(d, kIOHIDReportTypeOutput, 0, &p, 32) }
  /// Its answers, and what it says by itself. What the bytes mean is in docs/trackball.md.
  func heard(_ p: UnsafeMutablePointer<UInt8>) {
    if p[0] == 163 {
      let new = Int(p[1]), old = layer; if new == old { return }
      layer = new; if old < 0 { asked = new }; hint.layerChanged()
      if !passing(new) { settle(new) }
      if passing(old) { sync(after: 0.05) }
      refresh()
    } else if p[0] == 167 && p[1] == 49 { battery = Int(p[2])
    } else if p[0] == 2 && p[1] == 3 {
      let now = waiting; waiting = []; let bits = Int(p[3]) | (Int(p[2]) | Int(p[4]) | Int(p[5])) << 8; now.forEach { $0(bits) }; onButtons?(Int(p[3])) }
  }
  /// Which trackball buttons are down right now? Is any? (asked of the trackball itself)
  func buttons(_ then: @escaping (Int) -> Void) { waiting.append(then); ask([2, 3]) }
  func buttonsDown(_ then: @escaping (Bool) -> Void) { buttons { then($0 != 0) } }

  // MARK: which buttons suit what you are doing
  func wanted() -> Int? {
    if practice.panel.isVisible { return QUIET }
    if let p = pinned { return p }
    let loud = layer == QUIET ? mode == QUIET ? 1 : mode : nil      // practice is over: its silent mode is the one thing never to leave alone
    guard follow else { return loud ?? (config.follow ? nil : 1) }      // `on = false` in the settings: always [everyday]. Switched off for now: as they are
    guard let a = NSWorkspace.shared.frontmostApplication else { return 1 }
    if let n = config.apps[fileName(a.bundleURL)] ?? config.apps[clean(a.localizedName)] { return n }
    return a.activationPolicy == .regular ? 1 : loud }     // Spotlight, Raycast or a password prompt comes up over the app you are in: leave the buttons alone
  /// Changing the buttons while one is held could leave it stuck, so this waits until none is.
  func sync(after: Double = 0.12, tries: Int = 80) {
    syncToken += 1; let t = syncToken
    DispatchQueue.main.asyncAfter(deadline: .now() + after) { [self] in
      guard t == syncToken, device != nil, layer > 0, !passing(layer), let w = wanted(), w != layer else { return }
      buttonsDown { [self] down in
        guard t == syncToken, !passing(layer) else { return }
        if down { if tries > 0 { sync(after: 0.06, tries: tries - 1) } } else { use(w) } } }
  }
  func use(_ n: Int) { guard inUse, (1...8).contains(n) else { return }; asked = n; ask([167, 45, UInt8(n)]) }
  /// The second set is on and nothing is held: its page was opened in Keychron's launcher, which isn't a place to stay.
  /// The same for the tabs, when macOS didn't say that Control came up (a password field can be the reason).
  func leaveHeld() {
    guard layer == HELD || layer == TABS else { return }      // a scroll lock that somebody set in the launcher stays on
    buttonsDown { [self] down in if !down, passing(layer) { use(wanted() ?? mode) } } }

  // MARK: "switch tabs": keep two buttons down and turn the wheel
  /// All the trackball can do with that hold is keep Control down. So when Control goes down and it is those two buttons, it gets the wheel
  /// that sends ⇥ and ⇧⇥. The list of tabs that ⌃⇥ opens in a browser then stays up, and letting go takes the tab it is on.
  func control(_ down: Bool) {
    controlled = down; controlToken += 1; let t = controlToken
    guard let two = config.tabs, two > 0, device != nil else { return }
    if !down { if asked == TABS { leaveTabs() }; return }
    guard !practice.panel.isVisible, !passing(layer) else { return }
    buttons { [self] bits in
      guard t == controlToken, bits & two == two, !passing(layer) else { return }       // any other Control is the keyboard's
      use(TABS)
      guard let wait = config.hintAfter, wait > 0 else { return }; let start = Date()
      DispatchQueue.main.asyncAfter(deadline: .now() + wait) { [self] in
        if t == controlToken, CGEventSource.secondsSinceLastEventType(.hidSystemState, eventType: .keyDown) > Date().timeIntervalSince(start) { say("Turn the wheel to go through the tabs") } } } }
  func leaveTabs(tries: Int = 60) {
    buttonsDown { [self] down in
      guard !controlled, asked == TABS else { return }
      if !down { use(wanted() ?? mode) } else if tries > 0 { DispatchQueue.main.asyncAfter(deadline: .now() + 0.03) { [self] in leaveTabs(tries: tries - 1) } } } }

  // MARK: what the private keys do
  func key(_ i: Int, down: Bool) {
    if i == Ring.ESC { if down { ring.close(run: nil) }; return }
    guard config.keys.indices.contains(i), !practice.panel.isVisible else { return }
    let k = config.keys[i]
    if k.what == "switcher" { if down { ring.close(run: nil); switcher.open(recent, key: Int(k.key)) } else { switcher.close(go: true) }; return }
    if k.what == "ring" { if down { ring.open(holding: Int(k.key)) } else { ring.letGo() }; return }
    if k.what == "quit" { down ? startQuit() : stopQuit(); return }
    // The trackball calls it a hold 0.39 s after the first of two buttons went down, even if the second came late.
    // So where the press and the hold are both done here, letting go within another 0.2 s still counts as a press.
    pressToken += 1; let t = pressToken
    if let short = k.short {
      if down { early = short; DispatchQueue.main.asyncAfter(deadline: .now() + 0.2) { [self] in if t == pressToken { early = nil; act(k.what, k.name) } } }
      else if let e = early { early = nil; act(e.what, e.name) }
    } else if down { act(k.what, k.name) }
  }
  /// Everything but pressing keys, for a button, a place on the ring, the menu or the nape command. The names are the ones in lib/actions.py.
  func act(_ what: String, _ name: String, _ label: String? = nil) {
    switch what {
    case "app": toggleApp(name)
    case "folder": openFolder(name)
    case "url": openAddress(name)
    case "link": openCopiedLink()
    case "window": moveWindow(name)
    case "run": runInTerminal(name, label ?? name.split(separator: " ").first.map(String.init) ?? name)
    case "shortcut": runShortcut(name, label ?? name)
    case "qr": code.toggle(linkIn(copied))
    case "sheet": sheet.toggle()
    case "pdf": openPDF()
    case "ring": ring.open(holding: nil)
    case "switcher": switcher.open(recent, key: nil); switcher.close(go: true)       // a press that is over at once: to the last app
    case "live": live.toggle()
    case "practice": practice.toggle()
    case "edit": editSettings()
    default: say("Nape doesn't know “\(what)”. In a terminal: nape apply") } }
  /// Quitting takes a second hold on purpose: the trackball reports a hold after 0.4 s, which is easy to do by accident.
  func startQuit() {
    guard let a = NSWorkspace.shared.frontmostApplication, a.activationPolicy == .regular, a.bundleIdentifier != "com.apple.finder" else { say("Nothing to quit here"); return }
    let name = a.localizedName ?? "this app"; quitting = a; say("Keep holding to quit \(name)")
    DispatchQueue.main.asyncAfter(deadline: .now() + 0.5) { [self] in if quitting === a { quitting = nil; say("Quitting \(name)"); a.terminate() } } }
  func stopQuit() { if let a = quitting { quitting = nil; say("\(a.localizedName ?? "It") stays open") } }
  func openPDF() {
    let dark = NSApp.effectiveAppearance.bestMatch(from: [.aqua, .darkAqua]) == .darkAqua, f = "\(DIR)/made/cheat-sheet-\(dark ? "dark" : "light").pdf"
    if FileManager.default.fileExists(atPath: f) { sheet.hide(); NSWorkspace.shared.open(URL(fileURLWithPath: f)) } else { say("There is no PDF yet. In a terminal: nape apply") } }
  func appsFrontToBack() -> [NSRunningApplication] {
    let on = CGWindowListCopyWindowInfo([.optionOnScreenOnly, .excludeDesktopElements], kCGNullWindowID) as? [[String: Any]] ?? []
    var out: [NSRunningApplication] = NSWorkspace.shared.frontmostApplication.map { [$0] } ?? []
    for w in on where w[kCGWindowLayer as String] as? Int == 0 {
      if let p = w[kCGWindowOwnerPID as String] as? pid_t, !out.contains(where: { $0.processIdentifier == p }), let a = NSRunningApplication(processIdentifier: p), a.activationPolicy == .regular { out.append(a) } }
    return out }

  // MARK: menu bar and messages
  func say(_ s: String, _ secs: Double = 1.8) {
    let s = s.count > 400 ? String(s.prefix(400)) + "…" : s                                              // the name of a website can be longer than the screen
    note.show(text(s, .bold, 15, TEXT, .center), for: max(secs, Double(s.count) / 18)) }
  /// The buttons that change with the app, and what they are now.
  func sayMode(_ n: Int) { note.show(modeNote(n), edge: COLORS[n] ?? TEXT, for: 1.4) }
  func modeNote(_ n: Int) -> NSAttributedString {
    (config.tells?["\(n)"] ?? []).filter { $0.count == 2 }.reduce(text(title(n), .bold, 17, COLORS[n] ?? TEXT, .center)) { $0 + text("      \($1[0])  ", .mono, 13.5, DIM, .center) + text($1[1], .text, 15.5, TEXT, .center) } }
  func title(_ n: Int) -> String { config.names["\(n)"] ?? "Layer \(n - 1)" }
  static func inBar(_ s: String, _ c: NSColor) -> NSAttributedString { NSAttributedString(string: "● \(s)", attributes: [.foregroundColor: c, .font: NSFont.systemFont(ofSize: 13, weight: .medium)]) }
  func refresh() {
    let n = layer == HELD ? HELD : mode
    item.button?.attributedTitle = layer < 0 ? Self.inBar("off", .secondaryLabelColor) : Self.inBar(title(n), IN_BAR[n] ?? .labelColor)
    if sheet.panel.isVisible { sheet.draw() } }

  func menuNeedsUpdate(_ m: NSMenu) {
    m.removeAllItems()
    @discardableResult func add(_ t: String, _ a: Selector?, tag: Int = 0, on: Bool = false, _ words: [String]? = nil, in menu: NSMenu? = nil) -> NSMenuItem {
      let i = NSMenuItem(title: t, action: a, keyEquivalent: ""); i.target = self; i.tag = tag; i.state = on ? .on : .off; i.representedObject = words; (menu ?? m).addItem(i); return i }
    func more(_ t: String, in menu: NSMenu? = nil) -> NSMenu { let sub = NSMenu(); add(t, nil, in: menu).submenu = sub; return sub }
    func own(_ t: String, _ what: String) { add(t + (config.where?[what].map { "   (\($0))" } ?? ""), #selector(act(_:)), on: what == "live" && live.panel.isVisible, [what]) }

    add(layer < 0 ? "The trackball isn't plugged in" : "\(title(mode)) buttons" + (battery >= 0 ? "   battery \(battery)%" : ""), nil)
    if !trouble.isEmpty { add(trouble, nil) }
    m.addItem(.separator())
    own("Cheat sheet", "sheet"); own("Cheat sheet as PDF", "pdf"); own("The ring", "ring"); own("Live view", "live"); own("Practice", "practice")
    m.addItem(.separator())
    add("Follow the app in front", #selector(flipFollow), on: follow)
    let modes = config.names.keys.compactMap(Int.init).sorted().filter { $0 != HELD }
    for n in modes { add("   \(title(n))", #selector(pick(_:)), tag: n, on: n == mode) }
    m.addItem(.separator())
    // What is most worth changing in settings.toml, without opening it. bin/nape does the editing: each row is one of its commands.
    if modes.count > 1, let a = NSWorkspace.shared.frontmostApplication, a.activationPolicy == .regular, let file = a.bundleURL?.deletingPathExtension().lastPathComponent {
      let name = config.apps[clean(file)] == nil && config.apps[clean(a.localizedName)] != nil ? a.localizedName! : file, now = config.apps[clean(name)] ?? 1, sub = more("\(a.localizedName ?? file) always gets")
      for n in modes { add(title(n), #selector(change(_:)), on: n == now, ["use", title(n), name], in: sub) } }
    if let opens = config.opens, !opens.isEmpty {
      let sub = more("Buttons that open apps"), running = Set(NSWorkspace.shared.runningApplications.filter { $0.activationPolicy == .regular }.compactMap { $0.bundleURL?.deletingPathExtension().lastPathComponent })
      for (key, app) in opens.sorted(by: { $0.key < $1.key }) {
        let k = key.components(separatedBy: " "), hold = k.count > 1, apps = more("\(hold ? "hold " : "")\(k[0].replacingOccurrences(of: "+", with: " + "))   \(app)", in: sub)
        for a in running.filter({ clean($0) != clean(app) }).union([app]).sorted(by: { clean($0) < clean($1) }) { add(a, #selector(change(_:)), on: a == app, ["open", k[0]] + (hold ? ["hold"] : []) + [a], in: apps) } } }
    if let s = config.speeds {
      let sub = more("Pointer speed"), usual = more("Normally   \(s.pointer)", in: sub)
      for n in Set([800, 1000, 1200, 1400, 1600, 1800, 2000, 2400, 3200, s.pointer]).sorted() { add("\(n)", #selector(change(_:)), on: n == s.pointer, ["speed", "\(n)"], in: usual) }
      if let second = Labels.load()?.roles.second {
        let slow = more("With \(second) held   \(s.second)", in: sub)
        for n in Set([400, 600, 800, 1000, s.pointer, s.second]).sorted() { add("\(n)" + (n == s.pointer ? "   (no slowing down)" : ""), #selector(change(_:)), on: n == s.second, ["speed", "second", "\(n)"], in: slow) } } }
    if FileManager.default.fileExists(atPath: DIR + "/backups/before/settings.toml") { add("Undo the last change", #selector(change(_:)), ["undo"]) }
    add("Edit settings…", #selector(act(_:)), ["edit"])
    m.addItem(.separator()); add("Quit", #selector(NSApplication.terminate(_:))).target = NSApp }
  @objc func flipFollow() { follow.toggle(); pinned = nil; sync(after: 0) }
  @objc func pick(_ i: NSMenuItem) { pinned = i.tag; sync(after: 0) }
  @objc func act(_ i: NSMenuItem) { if let w = i.representedObject as? [String] { act(w[0], "") } }
  @objc func change(_ i: NSMenuItem) { if let words = i.representedObject as? [String] { tell(words) } }
  /// Runs the nape command and shows the last line it says.
  func tell(_ words: [String]) {
    let p = Process(), out = Pipe(); p.executableURL = URL(fileURLWithPath: DIR + "/bin/nape"); p.arguments = words; p.standardOutput = out; p.standardError = out
    p.environment = ProcessInfo.processInfo.environment.merging(["NAPE_PLAIN": "1"]) { $1 }
    out.fileHandleForReading.readabilityHandler = { h in   // it holds on to `out`, or the pipe could be gone before the last line was read
      let d = h.availableData; if d.isEmpty { h.readabilityHandler = nil; try? out.fileHandleForReading.close(); return }
      if let line = String(decoding: d, as: UTF8.self).split(separator: "\n").last { let s = line.trimmingCharacters(in: .whitespaces); DispatchQueue.main.async { nape.say(s, 2.5) } } }
    do { try p.run() } catch { say("The nape command can't be started: \(error.localizedDescription)") } }
}
