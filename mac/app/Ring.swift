// The ring: eight places round the pointer. Keep its buttons down, roll the ball towards one and let go, and it is done. Let go without
// rolling and it stays open for a click. The wheel turns to the next page. What is on it comes from settings.toml.
import Cocoa
import Carbon.HIToolbox

struct Place: Decodable { let label: String, what: String, name: String; var symbol: String? = nil, place: String? = nil; enum CodingKeys: String, CodingKey { case label, what = "do", name, symbol, place } }
struct Page: Decodable { let name: String, places: [String: Place] }
let WAYS = ["up", "up right", "right", "down right", "down", "down left", "left", "up left"]          // clockwise, an eighth of a turn each

final class RingView: Canvas {
  var pages: [Page] = [], page = 0, centre = NSPoint.zero, picked: String?, lean = NSPoint.zero, listsPages = true
  var onWheel: (Int) -> Void = { _ in }, onClick: () -> Void = {}
  static let ball: CGFloat = 44, inner: CGFloat = 74, outer: CGFloat = 194, reach: CGFloat = 24, colours = [GOLD, GREEN, BLUE, PURPLE, ORANGE]
  private var wheel = WheelSteps(), pictures: [String: NSImage] = [:]
  static func angle(_ way: String) -> CGFloat { CGFloat(WAYS.firstIndex(of: way)!) * .pi / 4 - .pi / 2 }
  private static let segment: [String: CGPath] = Dictionary(uniqueKeysWithValues: WAYS.map { way in
    let r: CGFloat = 9, gap: CGFloat = 6, a = angle(way), r1 = inner + r, r2 = outer - r, p = CGMutablePath()
    let h1 = .pi / 8 - asin((gap / 2 + r) / r1), h2 = .pi / 8 - asin((gap / 2 + r) / r2)
    p.addArc(center: .zero, radius: r1, startAngle: a - h1, endAngle: a + h1, clockwise: false); p.addArc(center: .zero, radius: r2, startAngle: a + h2, endAngle: a - h2, clockwise: true); p.closeSubpath()
    return (way, p.union(p.copy(strokingWithWidth: 2 * r, lineCap: .round, lineJoin: .round, miterLimit: 1))) })
  var area: NSRect { NSRect(origin: centre, size: .zero).insetBy(dx: -Self.outer - 60, dy: -Self.outer - 60) }
  /// The place in the direction of v (from the middle, y down). Where a page has gaps, the nearest one within an eighth of a turn counts.
  func way(_ v: NSPoint) -> String? {
    guard pages.indices.contains(page) else { return nil }
    let to = atan2(v.y, v.x), off = { (w: String) in abs(remainder(to - Self.angle(w), 2 * .pi)) }
    return pages[page].places.keys.filter { off($0) < .pi / 4 }.min { off($0) < off($1) } }

  override func draw(_ dirty: NSRect) {
    guard pages.indices.contains(page), let c = NSGraphicsContext.current?.cgContext else { return }
    SHADE.setFill(); dirty.fill(using: .copy)
    let now = pages[page], colour = Self.colours[page % Self.colours.count]
    c.saveGState(); c.translateBy(x: centre.x, y: centre.y)
    plate(NSRect.zero.insetBy(dx: -Self.outer - 10, dy: -Self.outer - 10), Self.outer + 10)
    for way in WAYS {
      let p = now.places[way], on = way == picked && p != nil, a = Self.angle(way)
      c.addPath(Self.segment[way]!); c.setFillColor((p == nil ? BODY : on ? colour : KEY).cgColor); c.fillPath()
      guard let p else { continue }
      let ink = on ? BASE : TEXT, mid = NSPoint(x: 136 * cos(a), y: 136 * sin(a)), w: CGFloat = way.contains(" ") ? 80 : 88, t = text(p.label, .bold, 12.5, ink, .center, lines: 1.12), h = min(28, t.size(width: w).height)
      picture(p, ink, on)?.draw(in: NSRect(x: mid.x - 17, y: mid.y - (39 + h) / 2, width: 34, height: 34), from: .zero, operation: .sourceOver, fraction: 1, respectFlipped: true, hints: nil)
      t.draw(box: NSRect(x: mid.x - w / 2, y: mid.y - (39 + h) / 2 + 39, width: w, height: h + 1)) }
    Trackball.wheel(c)
    if pages.count > 1 {                                   // the part of the wheel that is this page's
      let turn = 2 * CGFloat.pi / CGFloat(pages.count), from = turn * CGFloat(page) - .pi / 2
      c.setStrokeColor(colour.cgColor); c.setLineWidth(12); c.setLineDash(phase: 0, lengths: [2, 3.426]); c.addArc(center: .zero, radius: 57, startAngle: from, endAngle: from + turn, clockwise: false); c.strokePath(); c.setLineDash(phase: 0, lengths: []) }
    Trackball.ball(c, lean, Self.ball); title(now.name, at: lean); c.restoreGState()
    guard pages.count > 1, listsPages else { return }
    var near = Array(pages.indices), parts: [NSAttributedString] = [], w: CGFloat = 0
    while true {                                           // when there isn't room for all, those furthest from this one go
      parts = [text("wheel", .text, 12.5, DIM)] + near.map { text(pages[$0].name, $0 == page ? .bold : .text, 13.5, $0 == page ? colour : DIM) }
      w = parts.map { $0.size().width + 18 }.reduce(14, +)
      if w <= area.width - 20 || near.count == 1 { break }
      if page - near.first! > near.last! - page { near.removeFirst() } else { near.removeLast() } }
    var x = centre.x - w / 2; let y = centre.y + Self.outer + 20
    plate(NSRect(x: x, y: y, width: w, height: 32), 16); x += 16
    for t in parts { t.draw(at: NSPoint(x: x, y: y + (32 - t.size().height) / 2)); x += t.size().width + 18 } }
  /// The page's name, on the ball. One that is too long goes over two lines, and gets smaller until it fits.
  private func title(_ name: String, at p: NSPoint) {
    let room = Self.ball * 1.75, words = name.split(separator: " ").map(String.init)
    for size in stride(from: CGFloat(13.5), through: 6, by: -0.5) {
      let t = text(name, .bold, size, TEXT, .center, lines: 1.05), widest = words.map { text($0, .bold, size).size().width }.max() ?? 0, high = t.size(width: room).height
      guard size == 6 || (widest <= room && high < size * 2.6) else { continue }
      return t.draw(box: NSRect(x: p.x - room / 2, y: p.y - high / 2, width: room, height: high + 1)) } }

  // ---- the pictures: an app's own icon, a small drawing of where the window goes, or one of Apple's symbols ----
  private static let spots: [String: [CGFloat]] = [          // x, y, width and height as parts of the screen
    "maximize": [0, 0, 1, 1], "almost maximize": [0.06, 0.08, 0.88, 0.84], "center": [0.2, 0.18, 0.6, 0.64],
    "left half": [0, 0, 0.5, 1], "right half": [0.5, 0, 0.5, 1], "top half": [0, 0, 1, 0.5], "bottom half": [0, 0.5, 1, 0.5],
    "top left": [0, 0, 0.5, 0.5], "top right": [0.5, 0, 0.5, 0.5], "bottom left": [0, 0.5, 0.5, 0.5], "bottom right": [0.5, 0.5, 0.5, 0.5],
    "first third": [0, 0, 1/3, 1], "center third": [1/3, 0, 1/3, 1], "last third": [2/3, 0, 1/3, 1], "first two thirds": [0, 0, 2/3, 1], "last two thirds": [1/3, 0, 2/3, 1]]
  private static let symbols = [
    "restore": "arrow.uturn.backward", "smaller": "arrow.down.right.and.arrow.up.left", "larger": "arrow.up.left.and.arrow.down.right", "next display": "display", "previous display": "display",
    "run": "terminal", "url": "globe", "shortcut": "square.2.layers.3d", "link": "arrow.up.right.square", "qr": "qrcode", "sheet": "rectangle.on.rectangle", "pdf": "doc.richtext", "live": "computermouse", "practice": "graduationcap", "edit": "gearshape"]
  func forget() { pictures = [:] }
  private func picture(_ p: Place, _ ink: NSColor, _ on: Bool) -> NSImage? {
    let key = "\(p.what) \(p.name) \(p.symbol ?? "") \(on)"; if let done = pictures[key] { return done }
    let size = NSSize(width: 34, height: 34); var out: NSImage?
    if p.symbol == nil, p.what == "app", let u = nape.find(p.name) { out = NSWorkspace.shared.icon(forFile: u.resolvingSymlinksInPath().path) }
    else if p.symbol == nil, p.what == "folder" { out = NSWorkspace.shared.icon(forFile: (p.name as NSString).expandingTildeInPath) }
    else if p.symbol == nil, let s = Self.spots[p.place ?? ""] {
      out = NSImage(size: size, flipped: true) { _ in
        let screen = NSRect(x: 0.5, y: 5.5, width: 33, height: 23), b = NSBezierPath(roundedRect: screen, xRadius: 4.5, yRadius: 4.5); ink.withAlphaComponent(0.6).setStroke(); b.lineWidth = 1.5; b.stroke()
        let i = screen.insetBy(dx: 3, dy: 3), r = NSRect(x: i.minX + i.width * s[0], y: i.minY + i.height * s[1], width: i.width * s[2], height: i.height * s[3]).insetBy(dx: 0.5, dy: 0.5)
        ink.setFill(); NSBezierPath(roundedRect: r, xRadius: 2, yRadius: 2).fill(); return true } }
    else {
      let name = p.symbol ?? Self.symbols[p.place ?? p.what] ?? "questionmark.app"
      let how = NSImage.SymbolConfiguration(pointSize: 21, weight: .medium).applying(.init(paletteColors: [ink]))
      if let s = (NSImage(systemSymbolName: name, accessibilityDescription: nil) ?? NSImage(systemSymbolName: "circle.dashed", accessibilityDescription: nil))?.withSymbolConfiguration(how) {
        out = NSImage(size: size, flipped: false) { _ in s.draw(in: NSRect(x: (34 - s.size.width) / 2, y: (34 - s.size.height) / 2, width: s.size.width, height: s.size.height)); return true } } }
    pictures[key] = out; return out }

  override func scrollWheel(with e: NSEvent) { if let d = wheel.step(e) { onWheel(d) } }
  override func mouseDown(with e: NSEvent) { onClick() }
}

final class Ring {
  static let ESC = 1000                                    // the number of its Esc key among the private keys
  let view = RingView(), panel: FloatingPanel
  private var timer: Timer?, was = NSPoint.zero, middle = NSPoint.zero, opened = Date(), lastDown = Date(), key: Int?, left = false, good = NSPoint.zero, esc: EventHotKeyRef?
  private var holding: Bool { key != nil }
  init() { panel = floating(view); view.onWheel = { [self] in turn($0) }; view.onClick = { [self] in close(run: view.picked) } }

  /// holding: the key that stays down for it. Without one it was opened from the menu or by a command, and waits for a click.
  func open(holding k: Int?) {
    if panel.isVisible { close(run: nil); return }
    guard let pages = nape.config.ring, !pages.isEmpty else { nape.say("The ring is empty. Put a page like [ring.Apps] into settings.toml"); return }
    // It opens round the pointer. Too close to an edge it moves inwards and takes the pointer along; afterwards the pointer goes back.
    let f = pointerScreen().frame, m = RingView.outer + 24; was = NSEvent.mouseLocation
    middle = NSPoint(x: max(f.minX + m, min(was.x, f.maxX - m)), y: max(f.minY + m + 40, min(was.y, f.maxY - m)))
    view.forget(); view.pages = pages; view.page = 0; view.picked = nil; view.lean = .zero; view.centre = NSPoint(x: middle.x - f.minX, y: f.maxY - middle.y)
    key = k; left = false; good = .zero; opened = Date(); lastDown = Date()
    panel.setFrame(f, display: false); view.needsDisplay = true; panel.orderFrontRegardless()
    if hypot(middle.x - was.x, middle.y - was.y) > 1 { putPointer(at: middle) }
    RegisterEventHotKey(UInt32(kVK_Escape), 0, EventHotKeyID(signature: SIGNATURE, id: UInt32(Self.ESC)), GetEventDispatcherTarget(), 0, &esc)
    timer?.invalidate(); timer = Timer.scheduledTimer(withTimeInterval: 1 / 60, repeats: true) { [self] _ in follow() } }
  private func follow() {
    if Date().timeIntervalSince(opened) < 0.05 { return }
    if let key, missed(key, &lastDown) { close(run: nil); return }
    let p = NSEvent.mouseLocation, v = NSPoint(x: p.x - middle.x, y: middle.y - p.y), d = hypot(v.x, v.y), k = min(d * 0.2, 7) / max(d, 1)
    if d > RingView.reach { left = true }
    // The edge of the screen stops the pointer one way and lets it slide on the other, so the angle turns. The direction from just before counts.
    if holding, pointerScreen().frame.insetBy(dx: 2, dy: 2).contains(p) { good = d > RingView.reach ? v : .zero }
    else if holding { let g = good == .zero ? v : good, r = 136 / max(hypot(g.x, g.y), 1); putPointer(at: NSPoint(x: middle.x + g.x * r, y: middle.y - g.y * r)); if good != .zero { return } }
    let way = d > RingView.reach && (holding || d < RingView.outer + 12) ? view.way(v) : nil, lean = NSPoint(x: v.x * k, y: v.y * k)
    if way != view.picked || lean != view.lean { view.picked = way; view.lean = lean; view.setNeedsDisplay(view.area) } }
  private func turn(_ d: Int) {
    let n = view.pages.count; view.page = (view.page + d + n) % n; if let w = view.picked, view.pages[view.page].places[w] == nil { view.picked = nil }
    view.setNeedsDisplay(view.area) }
  /// The buttons came up. Rolled somewhere: do it. Rolled back to the middle: nothing. Never rolled: stay open for a click.
  func letGo() {
    guard panel.isVisible, holding else { return }
    key = nil; if let w = view.picked { close(run: w) } else if left { close(run: nil) } }
  func close(run way: String?) {
    guard panel.isVisible else { return }
    timer?.invalidate(); timer = nil; panel.orderOut(nil); if let e = esc { UnregisterEventHotKey(e); esc = nil }
    let now = NSEvent.mouseLocation; if hypot(now.x - was.x, now.y - was.y) > 2 { putPointer(at: was) }
    guard let way, let p = view.pages[view.page].places[way] else { return }
    DispatchQueue.main.asyncAfter(deadline: .now() + 0.08) { nape.act(p.what, p.name, p.label) } }                       // so that it isn't in a screenshot itself
}
