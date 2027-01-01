// The trackball from above, drawn the way lib/sheet.py draws it, and what is on its buttons (made/sheet.json, written by lib/build.py).
import Cocoa

let HELD = 7, TABS = 5, SHORTCUTS = 9, SCROLLING = 10    // only on while a button is held: the second set, the wheel goes through the tabs, the ball's four shortcuts, the ball scrolls
let QUIET = 8                                            // a spare one on which only the click works, for practice
func passing(_ layer: Int) -> Bool { [HELD, TABS, SHORTCUTS, SCROLLING].contains(layer) }
let BUTTONS = ["03", "04", "01", "02", "M1", "M2"]       // by bit, as the trackball counts them
func names(_ bits: Int) -> [String] { BUTTONS.indices.filter { bits >> $0 & 1 == 1 }.map { BUTTONS[$0] } }

/// What a press and what a hold does. `layer`: what holding turns on. `same`: holding does the same. `plain`: the click, which has no hold.
struct Words: Decodable { let tap: String, hold: String, tapKeys: String, holdKeys: String; var layer: Int? = nil, same: Bool? = nil, plain: Bool? = nil }
struct Labels: Decodable {
  struct Mode: Decodable { let n: Int, name: String, wheel: String, buttons: [String: Words] }
  struct Pair: Decodable { let buttons: [String], tap: String, hold: String, tapKeys: String, holdKeys: String, wait: Double; var loud: Bool? = nil, same: Bool? = nil
    var words: Words { Words(tap: tap, hold: hold, tapKeys: tapKeys, holdKeys: holdKeys, same: same) } }
  struct Roles: Decodable { let click: String; var second: String? = nil, right: String? = nil }
  let side: String, roles: Roles, follows: [String], modes: [Mode], pairs: [Pair], quick: [Pair]
  func mode(_ n: Int) -> Mode { modes.first { $0.n == n } ?? modes[0] }
  static func load() -> Labels? { FileManager.default.contents(atPath: DIR + "/made/sheet.json").flatMap { try? JSONDecoder().decode(Labels.self, from: $0) } }
}

/// How one button looks right now. `rise` fills it from the bottom up, for a hold that is on its way.
struct KeyLook { var fill = KEY, ink = TEXT, dim = DIM, rise: CGFloat = 0, rising = ORANGE }

/// The drawing, lying the way yours does. The ball is at 0,0. Every size is in the drawing's own units, the same numbers as in lib/sheet.py.
struct Trackball {
  let turn: CGFloat, body: CGRect                        // it is made with M1 and M2 on the right, then turned this many degrees clockwise
  init(_ side: String) {
    switch side {
    case "bottom": turn = 90; body = CGRect(x: -116, y: -202, width: 232, height: 530)
    case "left": turn = 180; body = CGRect(x: -328, y: -116, width: 530, height: 232)
    case "top": turn = 270; body = CGRect(x: -116, y: -328, width: 232, height: 530)
    default: turn = 0; body = CGRect(x: -202, y: -116, width: 530, height: 232) } }
  var upright: Bool { body.height > body.width }
  func size(_ k: CGFloat) -> NSSize { NSSize(width: body.width * k, height: body.height * k) }

  static let shape: [String: CGPath] = ["04": besideBall(-1, -1, 24), "03": besideBall(-1, 1, 24), "02": besideBall(1, -1, 7), "01": besideBall(1, 1, 7), "M2": atTheEnd(-1), "M1": atTheEnd(1)]
  private static func besideBall(_ sx: CGFloat, _ sy: CGFloat, _ outer: CGFloat) -> CGPath {       // one of the four the wheel cuts into
    let p = CGMutablePath(), ring: CGFloat = 71, xin: CGFloat = 38, yin: CGFloat = 6, xout: CGFloat = 188, yout: CGFloat = 102, a = asin(yin / ring), b = acos(xin / ring)
    p.move(to: CGPoint(x: ring * cos(a), y: yin))
    p.addArc(tangent1End: CGPoint(x: xout, y: yin), tangent2End: CGPoint(x: xout, y: yout), radius: 7)
    p.addArc(tangent1End: CGPoint(x: xout, y: yout), tangent2End: CGPoint(x: xin, y: yout), radius: outer)
    p.addArc(tangent1End: CGPoint(x: xin, y: yout), tangent2End: CGPoint(x: xin, y: 0), radius: 7)
    p.addLine(to: CGPoint(x: xin, y: ring * sin(b))); p.addArc(center: .zero, radius: ring, startAngle: b, endAngle: a, clockwise: true); p.closeSubpath()
    var t = CGAffineTransform(scaleX: sx, y: sy); return p.copy(using: &t)! }
  private static func atTheEnd(_ sy: CGFloat) -> CGPath {                                          // M1 and M2
    let p = CGMutablePath(), x0: CGFloat = 200, x1: CGFloat = 314, yin: CGFloat = 6, yout: CGFloat = 102
    p.move(to: CGPoint(x: x0 + 20, y: yin))
    p.addArc(tangent1End: CGPoint(x: x1, y: yin), tangent2End: CGPoint(x: x1, y: yout), radius: 7)
    p.addArc(tangent1End: CGPoint(x: x1, y: yout), tangent2End: CGPoint(x: x0, y: yout), radius: 24)
    p.addArc(tangent1End: CGPoint(x: x0, y: yout), tangent2End: CGPoint(x: x0, y: yin), radius: 7)
    p.addArc(tangent1End: CGPoint(x: x0, y: yin), tangent2End: CGPoint(x: x1, y: yin), radius: 7); p.closeSubpath()
    var t = CGAffineTransform(scaleX: 1, y: sy); return p.copy(using: &t)! }
  func key(_ name: String) -> CGPath { var t = CGAffineTransform(rotationAngle: turn * .pi / 180); return Self.shape[name]!.copy(using: &t)! }

  /// Where a button's words go. They are never turned, so each button has a box of its own shape for them.
  private static let spot: [String: (Int, Int)] = ["04": (-1, -1), "03": (-1, 1), "02": (1, -1), "01": (1, 1), "M2": (2, -1), "M1": (2, 1)]      // along it (2 is the end), across it
  func box(_ name: String) -> CGRect {
    let (x, y) = Self.spot[name]!, (column, row) = turn == 0 ? (x, y) : turn == 90 ? (-y, x) : turn == 180 ? (-x, -y) : (y, -x)
    return upright ? CGRect(x: [-1: -93, 1: 15][column]!, y: [-2: -304, -1: -179, 1: 79, 2: 208][row]!, width: 84, height: 102)
      : CGRect(x: [-2: -302, -1: -176, 1: 84, 2: 212][column]!, y: [-1: -96, 1: 13][row]!, width: 97, height: 84) }

  /// `words` nil leaves the buttons empty but for their names.
  func draw(at o: NSPoint, scale k: CGFloat, words: [String: Words]?, wheel: String = "", look: (String) -> KeyLook) {
    guard let c = NSGraphicsContext.current?.cgContext else { return }
    c.saveGState(); c.translateBy(x: o.x - body.minX * k, y: o.y - body.minY * k); c.scaleBy(x: k, y: k)
    let b = CGPath(roundedRect: body.insetBy(dx: 1, dy: 1), cornerWidth: 36, cornerHeight: 36, transform: nil)
    c.addPath(b); c.setFillColor(BODY.cgColor); c.fillPath(); c.addPath(b); c.setStrokeColor(LINE.cgColor); c.setLineWidth(1.5); c.strokePath()
    for name in BUTTONS {
      let l = look(name), path = key(name), all = path.boundingBox
      c.addPath(path); c.setFillColor(l.fill.cgColor); c.fillPath()
      if l.rise > 0 { c.saveGState(); c.addPath(path); c.clip(); c.setFillColor(l.rising.cgColor); c.fill(CGRect(x: all.minX, y: all.maxY - all.height * min(1, l.rise), width: all.width, height: all.height)); c.restoreGState() } }
    Self.wheel(c); Self.ball(c, .zero, 46); c.restoreGState()
    for name in BUTTONS {
      let l = look(name), r = self.box(name), box = NSRect(x: o.x + (r.minX - body.minX) * k, y: o.y + (r.minY - body.minY) * k, width: r.width * k, height: r.height * k)
      guard l.rise > 0 else { fit(name, words?[name], l, box, 15 * k); continue }
      // Half filled: dark words on the filled part, light ones above it.
      let all = key(name).boundingBox, edge = o.y + (all.maxY - all.height * min(1, l.rise) - body.minY) * k
      for (part, look) in [(NSRect(x: box.minX, y: box.minY - 20, width: box.width + 20, height: max(0, edge - box.minY + 20)), l), (NSRect(x: box.minX, y: edge, width: box.width + 20, height: 400), KeyLook(ink: BASE, dim: BASE))] {
        c.saveGState(); c.clip(to: part); fit(name, words?[name], look, box, 15 * k); c.restoreGState() } }
    if !wheel.isEmpty {
      let t = text("wheel\n", .text, 12 * k, DIM, .center, lines: 1.12) + text(wheel, .text, 12 * k, TEXT, .center, lines: 1.12), w = 84 * k, s = t.size(width: w)
      t.draw(box: NSRect(x: o.x - body.minX * k - w / 2, y: o.y - body.minY * k - s.height / 2, width: w, height: s.height)) } }
  static func wheel(_ c: CGContext) {
    let circle = CGRect(x: -57, y: -57, width: 114, height: 114)
    c.setStrokeColor(KEY.cgColor); c.setLineWidth(14); c.strokeEllipse(in: circle)
    c.saveGState(); c.setStrokeColor(LINE.cgColor); c.setLineWidth(12); c.setLineDash(phase: 0, lengths: [2, 3.426]); c.strokeEllipse(in: circle); c.restoreGState() }
  static func ball(_ c: CGContext, _ p: CGPoint, _ r: CGFloat) {
    let g = CGGradient(colorsSpace: CGColorSpace(name: CGColorSpace.sRGB), colors: [rgb(0x5b5464).cgColor, rgb(0x322e39).cgColor] as CFArray, locations: [0, 1])!
    c.saveGState(); c.addEllipse(in: CGRect(x: p.x - r, y: p.y - r, width: 2 * r, height: 2 * r)); c.clip()
    c.drawRadialGradient(g, startCenter: CGPoint(x: p.x - r * 0.28, y: p.y - r * 0.4), startRadius: 0, endCenter: CGPoint(x: p.x - r * 0.28, y: p.y - r * 0.4), endRadius: r * 1.6, options: [.drawsAfterEndLocation]); c.restoreGState() }

  /// The button's name, what a press does and what holding does, made smaller until it fits.
  private func fit(_ name: String, _ w: Words?, _ l: KeyLook, _ box: NSRect, _ em: CGFloat) {
    let tap = w?.tap ?? "", hold = (w?.hold ?? "").replacingOccurrences(of: "+ ball", with: "+\u{a0}ball")
    var f: CGFloat = 1, t = NSAttributedString()
    repeat {
      let s = em * f; t = text(name, .mono, s * 0.8, l.dim, lines: 1.5)
      if !tap.isEmpty { t = t + text("\n" + tap, .bold, s * 1.04, l.ink, lines: 1.14) }
      if !hold.isEmpty { t = t + text("\nhold ", .text, s * 0.86, l.dim, lines: 1.3) + text(hold, .text, s * 0.86, l.ink, lines: 1.3) }
      let wide = tap.split(separator: " ").map { text(String($0), .bold, s * 1.04).size().width } + hold.split(separator: " ").map { text(String($0), .text, s * 0.86).size().width }
      if t.size(width: box.width).height <= box.height + 1 && wide.max() ?? 0 <= box.width { break }
      f -= 0.04
    } while f > 0.62
    t.draw(box: box) }
}
