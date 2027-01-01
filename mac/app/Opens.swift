// Opening things: apps, folders, addresses, the copied link, commands, shortcuts, and moving windows.
// All of it is done the way a click would do it, through macOS or through links that other apps take, so it needs no permission.
import Cocoa
import UniformTypeIdentifiers

extension Nape {
  // ---- apps and folders ----
  func isApp(_ a: NSRunningApplication?, _ name: String) -> Bool { a != nil && (clean(a!.localizedName) == clean(name) || fileName(a!.bundleURL) == clean(name)) }
  func find(_ name: String) -> URL? {
    if name == "Finder" { return URL(fileURLWithPath: "/System/Library/CoreServices/Finder.app") }
    if let r = NSWorkspace.shared.runningApplications.first(where: { isApp($0, name) && $0.activationPolicy == .regular })?.bundleURL { return r }
    let yours = ["/Applications", NSHomeDirectory() + "/Applications"]
    let deeper = yours.flatMap { place in ((try? FileManager.default.contentsOfDirectory(atPath: place)) ?? []).filter { !$0.hasSuffix(".app") && !$0.hasPrefix(".") }.sorted().map { place + "/" + $0 } }       // such as Setapp, or the apps that Chrome makes
    return (yours + ["/System/Applications", "/System/Applications/Utilities", "/System/Cryptexes/App/System/Applications"] + deeper)
      .map { URL(fileURLWithPath: "\($0)/\(name).app") }.first { FileManager.default.fileExists(atPath: $0.path) } }
  func open(_ app: URL) {
    NSWorkspace.shared.openApplication(at: app, configuration: NSWorkspace.OpenConfiguration()) { _, e in if let e { DispatchQueue.main.async { nape.say("Couldn't open it: \(e.localizedDescription)") } } } }
  /// Opens an app; if it is already in front, goes back to the one before it. In front but without a window, it gets one.
  func toggleApp(_ name: String) {
    let front = NSWorkspace.shared.frontmostApplication
    if let front, isApp(front, name), !windows(of: front, plain: true).isEmpty { if let back = recent.first(where: { $0.processIdentifier != front.processIdentifier && !$0.isTerminated })?.bundleURL { open(back) }
    } else if let u = find(name) { open(u) } else { say("\(name) isn't in Applications") } }
  func openFolder(_ path: String) {
    if !NSWorkspace.shared.open(URL(fileURLWithPath: (path as NSString).expandingTildeInPath)) { say("\(path) isn't there") } }
  func editSettings() {
    let editor = NSWorkspace.shared.urlForApplication(toOpen: UTType.plainText) ?? URL(fileURLWithPath: "/System/Applications/TextEdit.app")
    NSWorkspace.shared.open([URL(fileURLWithPath: DIR + "/settings.toml")], withApplicationAt: editor, configuration: NSWorkspace.OpenConfiguration()) { _, e in if e != nil { DispatchQueue.main.async { nape.say("There are no settings yet. In a terminal: nape setup") } } } }
  /// An app's windows on the screen right now, by number. The list needs no permission. `plain` leaves out panels and menus.
  func windows(of a: NSRunningApplication, plain: Bool = false) -> Set<Int> {
    let on = CGWindowListCopyWindowInfo([.optionOnScreenOnly, .excludeDesktopElements], kCGNullWindowID) as? [[String: Any]] ?? []
    return Set(on.filter { $0[kCGWindowOwnerPID as String] as? pid_t == a.processIdentifier && (!plain || $0[kCGWindowLayer as String] as? Int == 0) }.compactMap { $0[kCGWindowNumber as String] as? Int }) }

  // ---- links ----
  var copied: String { NSPasteboard.general.string(forType: .string) ?? "" }
  /// In the browser you are in, else in the usual one. Only ever an http(s) address: anything else on the clipboard stays there.
  func openCopiedLink() {
    guard let link = linkIn(copied) else { say("No link copied"); return }
    let how = NSWorkspace.OpenConfiguration()
    if let front = NSWorkspace.shared.frontmostApplication, let app = front.bundleURL, isBrowser(front) { NSWorkspace.shared.open([link], withApplicationAt: app, configuration: how) } else { NSWorkspace.shared.open(link, configuration: how) }
    say("Opening \(link.host ?? "")") }
  /// Browsers open web addresses and web pages, and no programs. (Many an editor opens the pages, and iTerm and kitty say they do all three.)
  func isBrowser(_ a: NSRunningApplication) -> Bool {
    let ws = NSWorkspace.shared, among = { (apps: [URL]) in a.bundleIdentifier != nil && apps.contains { Bundle(url: $0)?.bundleIdentifier == a.bundleIdentifier } }
    return among(ws.urlsForApplications(toOpen: URL(string: "https://example.com")!)) && among(ws.urlsForApplications(toOpen: UTType.html)) && !among(ws.urlsForApplications(toOpen: UTType.unixExecutable)) }
  /// An address from settings.toml, of a page or of another app.
  func openAddress(_ address: String) {
    var a = address
    if a.contains("$LINK") { guard let link = linkIn(copied) else { say("No link copied"); return }; a = fill(a, with: link) }
    guard let u = URL(string: a), let scheme = u.scheme?.lowercased() else { say("\(address) isn't an address"); return }
    // These do something to the window you are in, so that one has to stay in front.
    let quiet = ["rectangle", "rectangle-pro", "cleanshot", "shottr", "loop", "alfred", "btt"].contains(scheme) || a.hasPrefix("raycast://extensions/raycast/window-management/")
    if scheme == "raycast", !quiet { comeBack() }
    let how = NSWorkspace.OpenConfiguration(); how.activates = !quiet
    NSWorkspace.shared.open(u, configuration: how) { _, e in if e != nil { DispatchQueue.main.async { nape.say("Nothing on this Mac opens \(scheme) links") } } } }
  /// A list of Raycast's, such as the clipboard history, needs the keyboard, so Raycast comes to the front, and there it stays when the list
  /// is gone: what you type goes nowhere until you click. So the app you were in comes back by itself.
  private func comeBack() {
    guard let a = recent.first, let r = NSWorkspace.shared.runningApplications.first(where: { isApp($0, "Raycast") }) else { return }
    let before = windows(of: r); var list = Shown()
    Timer.scheduledTimer(withTimeInterval: 0.25, repeats: true) { [self] t in
      let next = list.step(there: !windows(of: r).subtracting(before).isEmpty, front: NSWorkspace.shared.frontmostApplication == r)
      if next != .wait { t.invalidate() }; if next == .back, !a.isTerminated, let u = a.bundleURL { open(u) } } }

  /// The window in front. Only another app can move it: whichever of these is running gets the order, or else the first that is installed.
  /// what: the place as Raycast calls it, a stroke, the place as Rectangle does. Raycast 2 has new names for two of them: "version 1|version 2".
  func moveWindow(_ what: String) {
    let by = what.components(separatedBy: "/"), ray = by[0].components(separatedBy: "|"), ws = NSWorkspace.shared
    let movers = [("com.knollsoft.Rectangle", "rectangle://execute-action?name=\(by[1])"), ("com.knollsoft.Hookshot", "rectangle-pro://execute-action?name=\(by[1])"), ("com.raycast.macos", "raycast://extensions/raycast/window-management/")]
      .compactMap { id, link in ws.urlForApplication(withBundleIdentifier: id).map { (id: id, app: $0, link: link) } }
    guard let m = movers.first(where: { m in ws.runningApplications.contains { $0.bundleIdentifier == m.id } }) ?? movers.first else { say("Moving windows takes Rectangle or Raycast, and neither is installed"); return }
    let version = Int((Bundle(url: m.app)?.infoDictionary?["CFBundleShortVersionString"] as? String ?? "").prefix { $0.isNumber }) ?? 2
    openAddress(m.link.hasSuffix("/") ? m.link + (version < 2 ? ray[0] : ray.last!) : m.link) }

  // ---- commands and shortcuts ----
  /// In a new window of the terminal that settings.toml names. The link you copied travels beside the command as $LINK, never as part of it,
  /// so nothing you copied can turn into something that is run.
  func runInTerminal(_ command: String, _ label: String) {
    let needs = command.contains("$LINK") || command.contains("${LINK"), link = needs ? linkIn(copied) : nil, terminal = config.terminal ?? "Terminal"
    if needs, link == nil { say("No link copied"); return }
    if twice(command) { return }
    if clean(terminal) == "alacritty" { say("Alacritty can't be given a command from outside. Put another terminal at [run] in settings.toml"); return }
    guard let app = find(terminal) else { say("\(terminal) isn't in Applications. [run] in settings.toml says which terminal to use"); return }
    let folder = URL(fileURLWithPath: NSTemporaryDirectory() + "nape-" + UUID().uuidString), file = folder.appendingPathComponent(label.replacingOccurrences(of: "/", with: " ") + ".command")
    do {
      try FileManager.default.createDirectory(at: folder, withIntermediateDirectories: true, attributes: [.posixPermissions: 0o700])
      try Data(script(command, link).utf8).write(to: file); try FileManager.default.setAttributes([.posixPermissions: 0o700], ofItemAtPath: file.path)
    } catch { say("\(label) didn't start: \(error.localizedDescription)"); return }
    NSWorkspace.shared.open([file], withApplicationAt: app, configuration: NSWorkspace.OpenConfiguration()) { _, e in if let e { DispatchQueue.main.async { nape.say("\(label) didn't start: \(e.localizedDescription)") } } }
    say(needs ? "\(label): \(link?.host ?? "")" : label) }
  /// One of yours from Apple's Shortcuts app. It gets the link you copied, if there is one.
  func runShortcut(_ name: String, _ label: String) {
    if twice(name) { return }
    let file = NSTemporaryDirectory() + "nape-" + UUID().uuidString + ".txt", link = linkIn(copied)
    if let link { FileManager.default.createFile(atPath: file, contents: Data(link.absoluteString.utf8), attributes: [.posixPermissions: 0o600]) }
    say(label)
    output("/usr/bin/shortcuts", ["run", name] + (link == nil ? [] : ["--input-path", file])) { worked, said in
      try? FileManager.default.removeItem(atPath: file)
      if !worked { nape.say("\(label) didn't run. " + (said.split(separator: "\n").last.map(String.init) ?? "")) } } }
  /// The same one again within two seconds is a slip.
  private func twice(_ what: String) -> Bool { let again = what == ran.what && Date().timeIntervalSince(ran.at) < 2; if !again { ran = (what, Date()) }; return again }
}

/// What the terminal opens. It deletes itself, runs the command, and leaves you in a shell of your own.
func script(_ command: String, _ link: URL?) -> String {
  let quoted = { (s: String) in "'" + s.replacingOccurrences(of: "'", with: "'\\''") + "'" }
  return ["#!/bin/zsh -l", "rm -f -- \"$0\"; rmdir -- \"${0:h}\" 2>/dev/null", "export LINK=\(quoted(link?.absoluteString ?? ""))", "cd ~", "eval \(quoted(command))", "exec \"${SHELL:-/bin/zsh}\" -l", ""].joined(separator: "\n") }

/// Runs a program and hands over whether it worked and what it said.
func output(_ program: String, _ words: [String], _ then: @escaping (Bool, String) -> Void) {
  DispatchQueue.global(qos: .userInteractive).async {
    let p = Process(), out = Pipe(); p.executableURL = URL(fileURLWithPath: program); p.arguments = words
    p.standardOutput = out; p.standardError = out; p.standardInput = FileHandle.nullDevice
    do { try p.run() } catch { DispatchQueue.main.async { then(false, error.localizedDescription) }; return }
    let said = String(decoding: out.fileHandleForReading.readDataToEndOfFile(), as: UTF8.self); p.waitUntilExit(); let worked = p.terminationStatus == 0
    DispatchQueue.main.async { then(worked, said) } } }

/// The web address in what you copied, or nil: the first http(s):// one, also out of the middle of a text. Without that in front of it,
/// example.com/page or localhost:3000 only counts when it is all there is, and an email address never does.
func linkIn(_ text: String) -> URL? {
  let all = text.trimmingCharacters(in: .whitespacesAndNewlines), whole = NSRange(all.startIndex..., in: all)
  if let at = all.range(of: "https?://[^\\s<>\"`|\\\\^{}]+", options: [.regularExpression, .caseInsensitive]) {
    let alone = at.lowerBound == all.startIndex && !all.contains(where: \.isWhitespace); var s = alone ? all[...] : all[at]               // as copied from a browser: it may really end in a dot
    let extra = { (open: Character, close: Character) in s.reduce(0) { $0 + ($1 == close ? 1 : $1 == open ? -1 : 0) } }; var round = extra("(", ")"), square = extra("[", "]")
    while let c = s.last, !alone && ".,;:!?'*…”’»".contains(c) || c == ")" && round > 0 || c == "]" && square > 0 {                        // the end of a sentence, a quote or a bracket isn't part of it
      if c == ")" { round -= 1 } else if c == "]" { square -= 1 }; s.removeLast() }
    return URL(string: String(s)).flatMap { ($0.host ?? "").isEmpty ? nil : $0 } }
  // The way a terminal prints one: 192.168.1.20:8080/x or localhost:3000. Those are never https.
  if all.range(of: #"^(localhost|\d{1,3}(\.\d{1,3}){3})(:\d{1,5})?(/\S*)?$"#, options: [.regularExpression, .caseInsensitive]) != nil { return URL(string: "http://" + all) }
  guard !all.isEmpty, all.utf16.count < 4000, let finder = try? NSDataDetector(types: NSTextCheckingResult.CheckingType.link.rawValue), let m = finder.firstMatch(in: all, range: whole), NSEqualRanges(m.range, whole),
    let u = m.url, u.scheme?.lowercased() == "http" || u.scheme?.lowercased() == "https", u.host != nil, var c = URLComponents(url: u, resolvingAgainstBaseURL: false) else { return nil }
  c.scheme = "https"; return c.url }

/// $LINK in an address from settings.toml. After a ? or # it is part of a question, so its own signs are written as %3F and so on. Before that it goes in as it is.
func fill(_ address: String, with link: URL) -> String {
  let plain = link.absoluteString, safe = CharacterSet(charactersIn: "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-._~")
  var out = "", question = false
  for (i, part) in address.components(separatedBy: "$LINK").enumerated() {
    if i > 0 { out += question ? plain.addingPercentEncoding(withAllowedCharacters: safe) ?? "" : plain }
    out += part; question = question || part.contains("?") || part.contains("#") }
  return out }

/// After a list was opened over the app you were in: wait, go back to that app, or leave things as they are? Asked four times a second.
struct Shown {
  enum Next { case wait, back, stop }
  private var seen = false, gone = 0, asked = 0
  mutating func step(there: Bool, front: Bool) -> Next {
    asked += 1; if there { seen = true; gone = 0; return asked < 2400 ? .wait : .stop }
    if !seen { return asked < 16 ? .wait : .stop }         // it never came up
    gone += 1; return !front ? .stop : gone > 1 ? .back : .wait } }
