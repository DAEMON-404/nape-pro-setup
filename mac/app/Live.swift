// The live view (nape live): the trackball on the screen, lighting up as you press and saying what each press does.
import Cocoa

/// Keeps asking the trackball which buttons are down, about 150 times a second, and only while something on the screen needs it.
/// (Keychron's launcher can't connect in that time.)
final class Reader {
  let presses: Presses; private var timer: Timer?, asked = 0.0, going = false; let onTick: () -> Void
  static var now: Double { ProcessInfo.processInfo.systemUptime }
  init(_ l: Labels, onTick t: @escaping () -> Void, onDone: @escaping (Done) -> Void) { presses = Presses(l); onTick = t; presses.onDone = onDone }
  func start() {
    going = true; presses.forget(); nape.onButtons = { [weak self] in self?.heard($0) }; ask()
    timer = Timer.scheduledTimer(withTimeInterval: 1 / 60, repeats: true) { [weak self] _ in
      guard let self else { return }
      presses.tick(Self.now); if Self.now - asked > 0.2 { ask() }; onTick() } }
  func stop() { going = false; timer?.invalidate(); timer = nil; nape.onButtons = nil; presses.forget() }
  private func ask() { asked = Self.now; nape.ask([2, 3]) }
  private func heard(_ bits: Int) {
    presses.set(names(bits), at: Self.now)
    DispatchQueue.main.asyncAfter(deadline: .now() + 0.005) { [weak self] in if let self, going, Self.now - asked > 0.004 { ask() } } }
}

/// The way a button looks while it is being pressed: it fills up over the 0.39 s a hold takes, and glows for a moment afterwards.
func look(_ b: String, _ p: Presses?, _ last: Done?, _ colour: NSColor, idle: KeyLook, now: Double) -> KeyLook {
  if let q = p?.pending, q.buttons.contains(b) { var l = idle; l.rise = CGFloat((now - q.since) / Presses.hold); l.rising = colour; return l }
  if p?.down.contains(b) ?? false { return KeyLook(fill: colour, ink: BASE, dim: BASE) }
  if let d = last, d.buttons.contains(b), now - d.at < 0.5 { var l = idle; l.fill = colour.mixed(CGFloat((now - d.at) / 0.5), idle.fill); if now - d.at < 0.2 { l.ink = BASE; l.dim = BASE }; return l }
  return idle }

/// The drawing, with what happens under it, or beside it when it stands upright.
final class LiveView: Canvas {
  var labels: Labels?, presses: Presses?, mode = 1, held = false, done: [Done] = [], now = 0.0, onClick: () -> Void = {}, onMoved: () -> Void = {}
  static func scale(_ t: Trackball) -> CGFloat { t.upright ? 0.94 : 1.06 }
  static func size(_ t: Trackball) -> NSSize { let s = t.size(scale(t)); return t.upright ? NSSize(width: s.width + 320, height: s.height + 52) : NSSize(width: s.width + 52, height: s.height + 136) }
  override func draw(_: NSRect) {
    guard let l = labels else { return }
    let t = Trackball(l.side), k = Self.scale(t), m = l.mode(held ? HELD : mode), colour = COLORS[m.n] ?? GOLD, x = t.upright ? t.size(k).width + 54 : 28
    plate(bounds, 28)
    text(m.name, .title, 30, colour, lines: 1).draw(at: NSPoint(x: x, y: t.upright ? 30 : 20))
    let tip = text("click to close, drag to move", .text, 12.5, DIM)
    tip.draw(at: t.upright ? NSPoint(x: x, y: bounds.height - 44) : NSPoint(x: bounds.width - 28 - tip.size().width, y: 28))
    t.draw(at: NSPoint(x: 26, y: t.upright ? 26 : 64), scale: k, words: m.buttons, wheel: m.wheel) { b in
      let own = !held && l.follows.contains(b) ? KeyLook(fill: KEY.mixed(0.24, colour), dim: colour.mixed(0.6, TEXT)) : KeyLook()
      return look(b, presses, done.first, held && b == l.roles.second ? ORANGE : colour == ORANGE ? GOLD : colour, idle: own, now: now) }
    t.upright ? column(NSRect(x: x, y: 84, width: bounds.width - x - 24, height: bounds.height - 140)) : line(NSRect(x: 28, y: 64 + t.size(k).height + 20, width: bounds.width - 56, height: 44)) }

  private func keys(_ names: [String], _ p: NSPoint, _ fill: NSColor, _ ink: NSColor) -> CGFloat { var x = p.x; for n in names { x = chip(n, at: NSPoint(x: x, y: p.y), 15, fill, ink, edge: fill == KEY ? LINE : fill) + 6 }; return x }
  /// While something is down: what letting go gives, and what keeping it down gives.
  private var choices: [NSAttributedString] {
    guard let p = presses?.pending else { return [] }
    let w = presses!.choice(p.buttons, p.mode); if w.same == true { return [text(w.tap, .bold, 16)] }
    return [("let go  ", w.tap), ("keep it down  ", w.hold)].filter { !$0.1.isEmpty }.map { text($0.0, .text, 14, DIM) + text($0.1, .bold, 16) } }
  private func said(_ i: Int) -> NSAttributedString { text(done[i].hold ? "held  " : "", .text, 13, DIM) + text(done[i].words, .bold, i == 0 ? 17 : 14, i == 0 ? TEXT : DIM) }
  private static let fade: [CGFloat] = [1, 0.62, 0.42, 0.3]
  private static let start = text("Press something on the trackball", .text, 15, DIM)
  private func line(_ r: NSRect) {
    func put(_ t: NSAttributedString, _ x: CGFloat) -> CGFloat { t.draw(at: NSPoint(x: x, y: r.minY + (24 - t.size().height) / 2)); return x + t.size().width }
    if let p = presses?.pending { var x = keys(p.buttons, r.origin, ORANGE, BASE) + 8; for c in choices { x = put(c, x) + 22 }; return }
    if done.isEmpty { _ = put(Self.start, r.minX); return }
    var x = r.minX
    for (i, d) in done.enumerated() {
      let t = said(i); if x + CGFloat(d.buttons.count) * 38 + t.size().width + 30 > r.maxX { break }
      NSGraphicsContext.current?.cgContext.setAlpha(Self.fade[min(i, 3)]); x = put(t, keys(d.buttons, NSPoint(x: x, y: r.minY), KEY, TEXT) + 4) + 26 }
    NSGraphicsContext.current?.cgContext.setAlpha(1) }
  private func column(_ r: NSRect) {
    func put(_ t: NSAttributedString, _ y: CGFloat) -> CGFloat { let s = t.size(width: r.width); t.draw(box: NSRect(x: r.minX, y: y, width: r.width, height: s.height)); return y + s.height }
    if let p = presses?.pending { _ = keys(p.buttons, r.origin, ORANGE, BASE); var y = r.minY + 36; for c in choices { y = put(c, y) + 6 }; return }
    if done.isEmpty { _ = put(Self.start, r.minY); return }
    var y = r.minY
    for (i, d) in done.enumerated() { NSGraphicsContext.current?.cgContext.setAlpha(Self.fade[min(i, 3)]); _ = keys(d.buttons, NSPoint(x: r.minX, y: y), KEY, TEXT); y = put(said(i), y + 32) + 18 }
    NSGraphicsContext.current?.cgContext.setAlpha(1) }
  override func mouseDown(with e: NSEvent) { clickOrDrag(window!, click: onClick, moved: onMoved) }
}

final class Live {
  let view = LiveView(), panel: FloatingPanel; private var reader: Reader?, shown = ""
  init() {
    panel = floating(view, shadow: true); view.onClick = { [self] in close() }
    view.onMoved = { [self] in UserDefaults.standard.set(NSStringFromPoint(panel.frame.origin), forKey: "live") } }
  func toggle() { if panel.isVisible { close() } else { open() } }
  func close() { reader?.stop(); reader = nil; panel.orderOut(nil) }
  private func open() {
    guard nape.layer >= 0 else { nape.say("The trackball isn't plugged in"); return }
    guard let l = Labels.load() else { nape.say("Nothing is in use yet. In a terminal: nape apply"); return }
    nape.practice.close()
    view.labels = l; view.done = []; view.mode = nape.mode; shown = ""
    reader = Reader(l, onTick: { [self] in tick() }, onDone: { [self] d in view.done.insert(d, at: 0); view.done = Array(view.done.prefix(4)) }); view.presses = reader!.presses
    let f = pointerScreen().visibleFrame, s = LiveView.size(Trackball(l.side)), old = NSPointFromString(UserDefaults.standard.string(forKey: "live") ?? ""), kept = NSRect(origin: old, size: s)
    let ok = old != .zero && NSScreen.screens.contains { $0.frame.contains(kept) }                        // beside the Dock is a place too
    panel.setFrame(ok ? kept : NSRect(x: f.maxX - s.width - 24, y: f.minY + 24, width: s.width, height: s.height), display: true); panel.orderFrontRegardless(); reader!.start() }
  private func tick() {
    if nape.layer < 0 { close(); nape.say("The trackball isn't plugged in any more"); return }
    reader?.presses.mode = nape.mode; view.mode = nape.mode; view.held = nape.layer == HELD; view.now = Reader.now
    // It may stay open all day, so it is only drawn again when something on it moves.
    let p = view.presses!, last = view.done.first?.at ?? 0, now = "\(nape.mode) \(nape.layer) \(p.down) \(p.pending == nil) \(last)"
    if now != shown || p.pending != nil || view.now - last < 0.6 { shown = now; view.needsDisplay = true } }
}
