// Colours, type and the small pieces every panel is made of. The palette and the fonts are the cheat sheet's (lib/sheet.py).
import Cocoa

/// The folder all of this is in, wherever it was cloned to: the app is in its build folder.
let DIR = ProcessInfo.processInfo.environment["NAPE_DIR"] ?? Bundle.main.bundleURL.resolvingSymlinksInPath().deletingLastPathComponent().deletingLastPathComponent().path

func rgb(_ hex: Int, _ a: CGFloat = 1) -> NSColor {
  NSColor(srgbRed: CGFloat(hex >> 16 & 255) / 255, green: CGFloat(hex >> 8 & 255) / 255, blue: CGFloat(hex & 255) / 255, alpha: a) }
let BASE = rgb(0x25232b), BODY = rgb(0x2e2b35), KEY = rgb(0x3b3743), LINE = rgb(0x575060), TEXT = rgb(0xe9dcc5), DIM = rgb(0xb8abb3)
let GOLD = rgb(0xe9b86b), GREEN = rgb(0xa7b879), BLUE = rgb(0x8fbfc7), PURPLE = rgb(0xc4a7e7), ORANGE = rgb(0xe09f70)
var SHADE = rgb(0x000000, 0.22)                            // the rest of the screen, behind the ring and the app switcher
let COLORS: [Int: NSColor] = [1: GOLD, 2: GREEN, 3: BLUE, 4: PURPLE, 7: ORANGE]          // by mode
/// The same for the menu bar, which can be light as well: there they are the ones of the light cheat sheet.
let IN_BAR = COLORS.merging([1: 0x8a560a, 2: 0x5f5b0b, 3: 0x2a6571, 4: 0x69538a, 7: 0x9c4513].mapValues { rgb($0) }) { dark, light in NSColor(name: nil) { $0.bestMatch(from: [.aqua, .darkAqua]) == .darkAqua ? dark : light } }
extension NSColor { func mixed(_ part: CGFloat, _ other: NSColor) -> NSColor { blended(withFraction: part, of: other) ?? self } }

enum Face: String { case text = "Archivo-Regular", bold = "Archivo-SemiBold", title = "Archivo-ExtraBoldCond", mono = "DMMono-Regular" }
private var faces: [Face: CTFontDescriptor] = [:]
/// Straight from the fonts folder, so nothing has to be installed. A sign they don't have (⌘, ⌫) comes from the system font by itself.
func font(_ f: Face, _ size: CGFloat) -> NSFont {
  if faces[f] == nil { faces[f] = (CTFontManagerCreateFontDescriptorsFromURL(URL(fileURLWithPath: "\(DIR)/fonts/\(f.rawValue).ttf") as CFURL) as? [CTFontDescriptor])?.first }
  guard let d = faces[f] else { return .systemFont(ofSize: size, weight: f == .bold ? .semibold : f == .title ? .heavy : .regular) }
  return CTFontCreateWithFontDescriptor(d, size, nil) as NSFont }

/// A piece of text. `+` puts two together, and it is drawn by its top left corner, its middle or inside a box.
func text(_ s: String, _ f: Face, _ size: CGFloat, _ c: NSColor = TEXT, _ align: NSTextAlignment = .left, lines: CGFloat = 1.18) -> NSAttributedString {
  let p = NSMutableParagraphStyle(); p.alignment = align; p.minimumLineHeight = size * lines; p.maximumLineHeight = size * lines
  return NSAttributedString(string: s, attributes: [.font: font(f, size), .foregroundColor: c, .paragraphStyle: p]) }
func + (a: NSAttributedString, b: NSAttributedString) -> NSAttributedString { let m = NSMutableAttributedString(attributedString: a); m.append(b); return m }
extension NSAttributedString {
  func size(width: CGFloat) -> NSSize { let r = boundingRect(with: NSSize(width: width, height: 10_000), options: [.usesLineFragmentOrigin, .usesFontLeading]); return NSSize(width: ceil(r.width), height: ceil(r.height)) }
  func draw(box: NSRect) { draw(with: box, options: [.usesLineFragmentOrigin, .usesFontLeading, .truncatesLastVisibleLine]) }
  func draw(middle p: NSPoint) { let s = size(); draw(at: NSPoint(x: p.x - s.width / 2, y: p.y - s.height / 2)) }
}
func plate(_ r: NSRect, _ radius: CGFloat, _ fill: NSColor = BASE, edge: NSColor = LINE, width: CGFloat = 1) {
  let p = NSBezierPath(roundedRect: r.insetBy(dx: width / 2, dy: width / 2), xRadius: radius, yRadius: radius)
  fill.setFill(); p.fill(); edge.setStroke(); p.lineWidth = width; p.stroke() }
/// A button's name the way the sheet writes it: 04 in a little key. Gives back where the next thing can start.
@discardableResult func chip(_ name: String, at p: NSPoint, _ size: CGFloat = 13, _ fill: NSColor = KEY, _ ink: NSColor = TEXT, edge: NSColor = LINE) -> CGFloat {
  let t = text(name, .mono, size, ink), w = ceil(t.size().width) + size * 0.85, h = size * 1.62
  plate(NSRect(x: p.x, y: p.y, width: w, height: h), size * 0.38, fill, edge: edge); t.draw(at: NSPoint(x: p.x + size * 0.425, y: p.y + (h - t.size().height) / 2)); return p.x + w }

/// A panel that floats over everything, on every space, and never takes the keyboard from the app you are in.
final class FloatingPanel: NSPanel { var takesKeys = false; override var canBecomeKey: Bool { takesKeys } }
func floating(_ view: NSView, _ size: NSSize = NSSize(width: 100, height: 100), shadow: Bool = false) -> FloatingPanel {
  let p = FloatingPanel(contentRect: NSRect(origin: .zero, size: size), styleMask: [.borderless, .nonactivatingPanel], backing: .buffered, defer: false)
  p.level = .popUpMenu; p.isOpaque = false; p.backgroundColor = .clear; p.hidesOnDeactivate = false; p.isReleasedWhenClosed = false
  p.collectionBehavior = [.canJoinAllSpaces, .fullScreenAuxiliary, .stationary]; p.hasShadow = shadow; p.contentView = view; return p }
/// What the panels show: y goes down, as in the cheat sheet's own drawing, and the first click counts.
class Canvas: NSView {
  override var isFlipped: Bool { true }
  override func acceptsFirstMouse(for _: NSEvent?) -> Bool { true } }
func pointerScreen() -> NSScreen { NSScreen.screens.first { NSMouseInRect(NSEvent.mouseLocation, $0.frame, false) } ?? NSScreen.main ?? NSScreen.screens[0] }
/// Moves the pointer. macOS takes no permission for that, but it ignores the ball for a quarter of a second unless told not to.
func putPointer(at p: NSPoint) { CGWarpMouseCursorPosition(CGPoint(x: p.x, y: NSScreen.screens[0].frame.maxY - p.y)); CGAssociateMouseAndMouseCursorPosition(1) }

/// A click on a panel, or a drag that moves it? The system's own way of dragging a window can't tell: it comes back at once.
func clickOrDrag(_ w: NSWindow, pointer: () -> NSPoint = { NSEvent.mouseLocation }, click: () -> Void, moved: () -> Void) {
  let from = pointer(), was = w.frame.origin; var far = false
  while let e = w.nextEvent(matching: [.leftMouseDragged, .leftMouseUp]) {
    let p = pointer(), d = NSPoint(x: p.x - from.x, y: p.y - from.y); far = far || hypot(d.x, d.y) > 4
    if far { w.setFrameOrigin(NSPoint(x: was.x + d.x, y: was.y + d.y)) }
    if e.type == .leftMouseUp { far ? moved() : click(); return } } }

/// Was letting go of a held key missed (the cable was pulled)? Then what it opened mustn't stay on the screen. The key reads as up
/// a little before its own message gets here, and that message is what counts, so this only says so when it has been up for a second.
func missed(_ key: Int, _ lastDown: inout Date) -> Bool {
  if CGEventSource.keyState(.hidSystemState, key: CGKeyCode(key)) { lastDown = Date() }
  return Date().timeIntervalSince(lastDown) > 1 }

/// One turn of the wheel is one step, also on a Mac where some tool makes scrolling glide, unless you really spin it.
struct WheelSteps {
  private var travel: CGFloat = 0, last = Date.distantPast, up = false
  mutating func step(_ e: NSEvent) -> Int? {
    guard e.momentumPhase == [], e.scrollingDeltaY != 0 else { return nil }
    let d = (e.isDirectionInvertedFromDevice ? -1 : 1) * e.scrollingDeltaY * (e.hasPreciseScrollingDeltas ? 1 : 30)
    let fresh = Date().timeIntervalSince(last) > 0.12; last = Date()
    travel = travel * d < 0 ? d : travel + d
    guard fresh || abs(travel) > ((d > 0) == up ? 110 : 15) else { return nil }      // turning back while it still glides counts sooner; a tremble doesn't
    travel = 0; up = d > 0; return up ? 1 : -1 } }

/// A line of text near the bottom of the screen that goes away by itself.
final class NoteView: Canvas {
  var words = NSAttributedString(), edge = LINE
  override func draw(_: NSRect) { plate(bounds, 13, BODY, edge: edge, width: 1.5); let s = words.size(width: bounds.width - 44); words.draw(box: NSRect(x: 22, y: (bounds.height - s.height) / 2, width: bounds.width - 44, height: s.height)) } }
final class Note {
  let view = NoteView(), panel: FloatingPanel; private var token = 0
  init() { panel = floating(view); panel.ignoresMouseEvents = true }
  static func size(_ t: NSAttributedString) -> NSSize { let s = t.size(width: 640); return NSSize(width: max(180, s.width + 46), height: s.height + 24) }
  func show(_ t: NSAttributedString, edge: NSColor = LINE, for secs: Double) {
    let f = pointerScreen().visibleFrame, s = Self.size(t)
    view.words = t; view.edge = edge; view.needsDisplay = true
    panel.setFrame(NSRect(x: f.midX - s.width / 2, y: f.minY + 90, width: s.width, height: s.height), display: true); panel.orderFrontRegardless()
    token += 1; let mine = token; DispatchQueue.main.asyncAfter(deadline: .now() + secs) { [self] in if mine == token { panel.orderOut(nil) } } } }
