// The cheat sheet on the screen, the hint that comes up while the second set is on, and the QR code of a copied link.
import Cocoa
import CoreImage

final class SheetView: NSView {
  var image: NSImage?, dim: NSRect?, onClick: () -> Void = {}, onPlaced: () -> Void = {}
  override func draw(_: NSRect) {
    image?.draw(in: bounds)
    guard let d = dim else { return }                    // the buttons that don't count right now step back. As parts of the card, from its top left corner
    let w = bounds.width, h = bounds.height
    BASE.withAlphaComponent(0.55).setFill(); NSRect(x: w * d.minX, y: h * (1 - d.maxY), width: w * d.width, height: h * d.height).fill(using: .sourceAtop) }
  override func acceptsFirstMouse(for _: NSEvent?) -> Bool { true }
  override func mouseDown(with e: NSEvent) { clickOrDrag(window!, click: onClick, moved: onPlaced) }
  override func scrollWheel(with e: NSEvent) {           // the wheel makes it bigger or smaller, around its middle
    guard let win = window, let full = image?.size.width, e.scrollingDeltaY != 0 else { return }
    let d = (e.isDirectionInvertedFromDevice ? -1 : 1) * e.scrollingDeltaY * (e.hasPreciseScrollingDeltas ? 2 : 40)
    let w = max(full * 0.4, min(full * 1.4, win.screen?.visibleFrame.width ?? full, win.frame.width + d)), h = w * bounds.height / bounds.width
    win.setFrame(NSRect(x: win.frame.midX - w / 2, y: win.frame.midY - h / 2, width: w, height: h), display: true); onPlaced() }
}
final class Sheet {
  let view = SheetView(), panel: FloatingPanel
  init() {
    panel = floating(view, shadow: true); view.onClick = { [self] in hide() }
    view.onPlaced = { [self] in UserDefaults.standard.set(NSStringFromRect(panel.frame), forKey: "sheet") } }
  func hide() { panel.orderOut(nil) }
  func toggle() { if panel.isVisible { hide() } else if draw() { panel.orderFrontRegardless() } }
  /// It may be open when the settings change, and the new card comes a few seconds after them.
  func renew() { if panel.isVisible, age() != shown { draw() } }
  private var shown: Date?
  private func age() -> Date? { (try? FileManager.default.attributesOfItem(atPath: "\(DIR)/made/card-\(nape.mode).pdf"))?[.modificationDate] as? Date }
  /// The card of the mode you are in, where and as big as you left it, if that is still on a screen. lib/sheet.py makes the cards.
  @discardableResult func draw() -> Bool {
    guard let img = NSImage(contentsOfFile: "\(DIR)/made/card-\(nape.mode).pdf") ?? NSImage(contentsOfFile: "\(DIR)/made/card-1.pdf") else { nape.say("There is no cheat sheet yet. In a terminal: nape apply"); return false }
    let full = img.size, s = pointerScreen().visibleFrame.insetBy(dx: 24, dy: 24)
    if !panel.isVisible {
      let k = min(1, s.width / full.width, s.height / full.height), size = NSSize(width: full.width * k, height: full.height * k)
      let old = NSRectFromString(UserDefaults.standard.string(forKey: "sheet") ?? ""), kept = NSRect(x: old.minX, y: old.minY, width: old.width, height: old.width * full.height / full.width)
      let ok = old.width > 200 && NSScreen.screens.contains { $0.frame.insetBy(dx: -60, dy: -60).contains(kept) }
      panel.setFrame(ok ? kept : NSRect(x: s.midX - size.width / 2, y: s.midY - size.height / 2, width: size.width, height: size.height), display: false) }
    let parts = FileManager.default.contents(atPath: "\(DIR)/made/cards.json").flatMap { try? JSONDecoder().decode([String: [CGFloat]].self, from: $0) }?["\(nape.mode)"] ?? []
    view.dim = nape.layer == HELD && parts.count == 4 ? NSRect(x: parts[0], y: parts[1], width: parts[2], height: parts[3]) : nil
    view.image = img; view.needsDisplay = true; panel.invalidateShadow(); shown = age(); return true }
}

/// What the other buttons do while the second set is on, on the drawing of the trackball.
final class HintView: Canvas {
  var labels: Labels?
  static func scale(_ t: Trackball) -> CGFloat { t.upright ? 0.86 : 0.98 }
  static func size(_ t: Trackball) -> NSSize { let s = t.size(scale(t)); return NSSize(width: s.width + 36, height: s.height + 36) }
  override func draw(_: NSRect) {
    guard let l = labels else { return }
    let t = Trackball(l.side), m = l.mode(HELD)
    plate(bounds, 26)
    t.draw(at: NSPoint(x: 18, y: 18), scale: Self.scale(t), words: m.buttons, wheel: m.wheel) { $0 == l.roles.second ? KeyLook(fill: ORANGE, ink: BASE, dim: BASE) : KeyLook() } } }
/// The second set is on and nothing was used yet: after a moment it shows what is under the other fingers. A key, a click, the wheel, the
/// ball or letting go takes it away, and it doesn't come back until the next time. The trackball itself says when the second set comes on.
/// macOS says how long ago something was used, never what, and needs no permission for that.
final class Hint {
  let view = HintView(), panel: FloatingPanel; private var token = 0
  init() { panel = floating(view, shadow: true); panel.ignoresMouseEvents = true }
  func layerChanged() {
    token += 1; let t = token, start = Date(), from = NSEvent.mouseLocation; panel.orderOut(nil)
    guard nape.layer == HELD, let wait = nape.config.hintAfter, wait > 0 else { return }
    Timer.scheduledTimer(withTimeInterval: 0.1, repeats: true) { [self] timer in
      let since = Date().timeIntervalSince(start), at = NSEvent.mouseLocation
      let used = hypot(at.x - from.x, at.y - from.y) > 12 || [CGEventType.keyDown, .leftMouseDown, .rightMouseDown, .otherMouseDown, .scrollWheel].contains { CGEventSource.secondsSinceLastEventType(.hidSystemState, eventType: $0) < since }
      if t != token || used { timer.invalidate(); if t == token { panel.orderOut(nil) }; return }
      guard since >= wait, !panel.isVisible, !nape.sheet.panel.isVisible, !nape.live.panel.isVisible, let l = Labels.load() else { return }
      let f = pointerScreen().visibleFrame, s = HintView.size(Trackball(l.side))
      view.labels = l; view.needsDisplay = true
      panel.setFrame(NSRect(x: f.midX - s.width / 2, y: f.minY + 60, width: s.width, height: s.height), display: true); panel.orderFrontRegardless() } }
}

/// The copied link as a QR code, for the phone. Made on this Mac, sent nowhere.
final class CodeView: Canvas {
  var code: CGImage?, link = "", onClick: () -> Void = {}
  static let size = NSSize(width: 320, height: 388)
  static func make(_ s: String) -> CGImage? {
    guard let f = CIFilter(name: "CIQRCodeGenerator") else { return nil }
    f.setValue(Data(s.utf8), forKey: "inputMessage"); f.setValue("M", forKey: "inputCorrectionLevel")
    return f.outputImage.flatMap { CIContext().createCGImage($0, from: $0.extent) } }
  override func draw(_: NSRect) {
    plate(bounds, 26); guard let code else { return }
    let paper = NSRect(x: 26, y: 26, width: 268, height: 268); plate(paper, 14, .white, edge: .white)
    NSImage(cgImage: code, size: .zero).draw(in: paper.insetBy(dx: 14, dy: 14), from: .zero, operation: .sourceOver, fraction: 1, respectFlipped: true, hints: [.interpolation: NSImageInterpolation.none.rawValue])
    text("Point the phone’s camera at it", .bold, 14, TEXT, .center).draw(box: NSRect(x: 20, y: 308, width: 280, height: 20))
    let one = NSMutableAttributedString(attributedString: text(link, .mono, 11.5, DIM, .center)), p = NSMutableParagraphStyle(); p.alignment = .center; p.lineBreakMode = .byTruncatingMiddle
    one.addAttribute(.paragraphStyle, value: p, range: NSRange(location: 0, length: one.length)); one.draw(in: NSRect(x: 26, y: 334, width: 268, height: 18)) }
  override func mouseDown(with e: NSEvent) { onClick() }
}
final class Code {
  let view = CodeView(), panel: FloatingPanel
  init() { panel = floating(view, CodeView.size, shadow: true); view.onClick = { [self] in panel.orderOut(nil) } }
  func toggle(_ link: URL?) {
    if panel.isVisible { panel.orderOut(nil); return }
    guard let link else { nape.say("No link copied"); return }
    guard let code = CodeView.make(link.absoluteString) else { nape.say("That link is too long for a QR code"); return }
    let f = pointerScreen().visibleFrame, s = CodeView.size
    view.code = code; view.link = link.absoluteString.replacingOccurrences(of: "https://", with: ""); view.needsDisplay = true
    panel.setFrame(NSRect(x: f.midX - s.width / 2, y: f.midY - s.height / 2, width: s.width, height: s.height), display: true); panel.orderFrontRegardless() }
}
