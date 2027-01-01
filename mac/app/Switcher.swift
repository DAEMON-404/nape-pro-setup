// The app switcher (what "switch apps" opens): the last app is already under the pointer. Roll, or turn the wheel, to pick; let go to open it.
// Unread messages show as on the Dock.
import Cocoa

struct Entry { let name: String, icon: NSImage?, pid: pid_t; var app: NSRunningApplication? = nil }

final class SwitcherView: NSView {
  var apps: [Entry] = [], picked = 1, grid = NSRect.zero, badges: [pid_t: String] = [:]
  var onWheel: (Int) -> Void = { _ in }, onClick: () -> Void = {}
  static let cell = NSSize(width: 104, height: 122), perRow = 8, pad: CGFloat = 14
  private var wheel = WheelSteps()
  static func size(_ n: Int) -> NSSize { NSSize(width: CGFloat(min(n, perRow)) * cell.width + pad * 2, height: CGFloat((n + perRow - 1) / perRow) * cell.height + pad * 2) }
  func rect(_ i: Int) -> NSRect {
    let c = Self.cell, row = i / Self.perRow, col = i % Self.perRow
    return NSRect(x: grid.minX + Self.pad + CGFloat(col) * c.width, y: grid.maxY - Self.pad - CGFloat(row + 1) * c.height, width: c.width, height: c.height) }
  func index(at p: NSPoint) -> Int? { apps.indices.first { rect($0).contains(p) } }

  override func draw(_: NSRect) {
    SHADE.setFill(); bounds.fill(); plate(grid, 20)
    let style = NSMutableParagraphStyle(); style.alignment = .center; style.lineBreakMode = .byWordWrapping
    for (i, a) in apps.enumerated() {
      let r = rect(i), on = i == picked
      if on { plate(r.insetBy(dx: 3, dy: 3), 13, KEY, edge: GOLD, width: 2) }
      a.icon?.draw(in: NSRect(x: r.midX - 32, y: r.maxY - 75, width: 64, height: 64), from: .zero, operation: .sourceOver, fraction: picked < 0 ? 0.4 : 1)
      a.name.draw(with: NSRect(x: r.minX + 7, y: r.minY + 7, width: r.width - 14, height: 34), options: [.usesLineFragmentOrigin, .truncatesLastVisibleLine], attributes: [
        .font: NSFont.systemFont(ofSize: on ? 13 : 12, weight: on ? .semibold : .regular), .foregroundColor: on ? TEXT : picked < 0 ? DIM.withAlphaComponent(0.4) : DIM, .paragraphStyle: style])
      if let b = badges[a.pid], !b.isEmpty {
        let t = NSAttributedString(string: b, attributes: [.font: NSFont.systemFont(ofSize: 12, weight: .bold), .foregroundColor: BASE]), w = max(20, t.size().width + 11)
        let pill = NSRect(x: min(r.midX + 32 - w / 2, r.maxX - w - 4), y: r.maxY - 30, width: w, height: 20)
        ORANGE.setFill(); NSBezierPath(roundedRect: pill, xRadius: 10, yRadius: 10).fill(); t.draw(at: NSPoint(x: pill.midX - t.size().width / 2, y: pill.minY + 2.5)) } } }
  override func scrollWheel(with e: NSEvent) { if let d = wheel.step(e) { onWheel(d) } }
  override func acceptsFirstMouse(for _: NSEvent?) -> Bool { true }
  override func mouseDown(with e: NSEvent) { onClick() }
}

final class Switcher {
  let view = SwitcherView(), panel: FloatingPanel
  private var timer: Timer?, start = NSPoint.zero, lastDown = Date(), moved = false, key: Int?
  init() { panel = floating(view); view.onWheel = { [self] in step($0) }; view.onClick = { [self] in close(go: true) } }

  /// key: the one that is held for it, to notice when letting go of it was missed.
  func open(_ recent: [NSRunningApplication], key k: Int?) {
    let running = NSWorkspace.shared.runningApplications.filter { $0.activationPolicy == .regular && !$0.isTerminated }
    let known = recent.filter { r in running.contains { $0.processIdentifier == r.processIdentifier } }
    var seen = Set<URL>()                                  // macOS opens an app, not one of its copies, so two of them are one icon
    let apps = Array((known + running.filter { a in !known.contains { $0.processIdentifier == a.processIdentifier } }).filter { $0.bundleURL.map { seen.insert($0).inserted } ?? true }.prefix(24))
    guard apps.count > 1 else { nape.say("No other app is open"); return }
    let s = pointerScreen(), p = NSEvent.mouseLocation, c = SwitcherView.cell, pad = SwitcherView.pad, size = SwitcherView.size(apps.count)
    // Put the last app's icon right under the pointer, as far as the screen's edges allow.
    let x = p.x - s.frame.minX - pad - c.width * 1.5, y = p.y - s.frame.minY + pad + c.height / 2 - size.height
    view.apps = apps.map { Entry(name: $0.localizedName ?? "", icon: $0.icon, pid: $0.processIdentifier, app: $0) }; view.picked = 1; view.badges = [:]
    view.grid = NSRect(x: max(12, min(x, s.frame.width - size.width - 12)), y: max(12, min(y, s.frame.height - size.height - 36)), width: size.width, height: size.height)
    panel.setFrame(s.frame, display: false); view.frame = NSRect(origin: .zero, size: s.frame.size); view.needsDisplay = true
    panel.orderFrontRegardless(); start = p; lastDown = Date(); moved = false; key = k
    // What each icon on the Dock shows. It comes a moment later.
    output("/usr/bin/lsappinfo", ["-all"] + apps.flatMap { ["info", "-only", "pid", "-only", "StatusLabel", "\($0.processIdentifier)"] }) { [self] _, said in view.badges = badges(in: said); view.needsDisplay = true }
    timer?.invalidate(); timer = Timer.scheduledTimer(withTimeInterval: 1 / 60, repeats: true) { [self] _ in follow() } }

  private func follow() {
    if let key, missed(key, &lastDown) { close(go: false); return }
    // Turning the wheel can knock the ball. While the pick isn't the icon the pointer is on, only a real move counts.
    let p = NSEvent.mouseLocation, under = view.index(at: NSPoint(x: start.x - panel.frame.minX, y: start.y - panel.frame.minY))
    if !moved && hypot(p.x - start.x, p.y - start.y) < (under == view.picked ? 10 : 60) { return }
    moved = true
    let v = NSPoint(x: p.x - panel.frame.minX, y: p.y - panel.frame.minY), now = view.index(at: v) ?? (view.grid.insetBy(dx: -200, dy: -200).contains(v) ? view.picked : -1)
    if now != view.picked { view.picked = now; view.needsDisplay = true } }
  private func step(_ d: Int) {
    let n = view.apps.count; view.picked = (max(view.picked, 0) + d + n) % n; view.needsDisplay = true
    start = NSEvent.mouseLocation; moved = false }
  func close(go: Bool) {
    guard panel.isVisible else { return }
    timer?.invalidate(); timer = nil; panel.orderOut(nil)
    if go, view.apps.indices.contains(view.picked), let u = view.apps[view.picked].app?.bundleURL { nape.open(u) } }
}

/// lsappinfo's answer: which app shows what on its Dock icon.
func badges(in text: String) -> [pid_t: String] {
  var out: [pid_t: String] = [:]
  for line in text.split(separator: "\n") {
    guard let p = line.firstMatch(of: #/"pid"=(\d+)/#), let b = line.firstMatch(of: #/"StatusLabel"=\{ "label"="([^"]*)"/#), let pid = pid_t(p.1) else { continue }
    out[pid] = String(b.1.prefix(4)) }
  return out }
