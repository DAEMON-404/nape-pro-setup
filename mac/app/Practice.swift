// Practice (nape practice): it names something, you press the buttons for it. What you miss comes back sooner.
// Meanwhile only the click does anything on a single button, this window takes the shortcuts that two buttons still send, and the app
// leaves its own keys alone, so a wrong press does no harm. What the Mac or another app may listen for everywhere is never asked for.
import Cocoa

struct Card {
  struct Way { let buttons: [String], hold: Bool, second: Bool }      // second: with the button for the second set held first
  let words: String, mode: Int, special: Bool, ways: [Way]            // special: these buttons only do it in this mode
  var key: String { special ? "\(mode) \(words)" : words }

  /// What nobody has to practise: the two clicks, and whatever a hold turns on instead of doing it.
  static func dull(_ l: Labels) -> Set<String> {
    var out: Set<String> = ["", "held"]
    for b in [l.roles.click, l.roles.right].compactMap({ $0 }) { out.insert(l.modes[0].buttons[b]!.tap) }
    for m in l.modes { for w in m.buttons.values where w.layer != nil { out.insert(w.hold) } }
    for p in l.pairs where p.hold.hasPrefix("+ ") { out.insert(p.hold) }
    return out }

  static func all(_ l: Labels) -> [Card] {
    let dull = dull(l), everyday = l.modes[0].n, shown = l.modes.filter { $0.n != HELD }, loud = Set(l.quick.filter { $0.loud == true }.map { Set($0.buttons) })
    func ways(_ mode: Int) -> [(words: String, way: Way)] {            // the shortest first: one button, two together, then the second set
      var out: [(String, Way)] = []
      func add(_ w: Words, _ b: [String], second: Bool = false) { out += [(w.tap, Way(buttons: b, hold: false, second: second)), (w.hold, Way(buttons: b, hold: true, second: second))] }
      for b in BUTTONS where b != l.roles.click { if let w = l.mode(mode).buttons[b] { add(w, [b]) } }
      for p in l.pairs where p.loud != true { add(p.words, p.buttons) }
      if let second = l.roles.second { for b in BUTTONS where b != second && b != l.roles.click && !loud.contains([second, b]) { if let w = l.mode(HELD).buttons[b] { add(w, [b], second: true) } } }
      return out.filter { !dull.contains($0.0) } }
    func card(_ words: String, _ mode: Int, special: Bool) -> Card { Card(words: words, mode: mode, special: special, ways: ways(mode).filter { $0.words == words }.map(\.way)) }

    var out: [Card] = [], changing: Set<String> = []                   // changing: "03 false", the press of 03 is another one in another mode
    for b in l.follows { for (hold, what) in [(false, \Words.tap), (true, \Words.hold)] where Set(shown.map { $0.buttons[b]![keyPath: what] }).count > 1 {
      changing.insert("\(b) \(hold)")
      for m in shown { let s = m.buttons[b]![keyPath: what]; if !dull.contains(s), !out.contains(where: { $0.words == s && $0.mode == m.n }) { out.append(card(s, m.n, special: true)) } } } }
    for (s, w) in ways(everyday) where w.second || w.buttons.count > 1 || !changing.contains("\(w.buttons[0]) \(w.hold)") {
      if !out.contains(where: { $0.words == s && $0.mode == everyday }) { out.append(card(s, everyday, special: false)) } }
    return out } }

/// The drawing with what is asked above it, or beside it when it stands upright.
final class PracticeView: Canvas {
  var side = "bottom", second: String?, card: Card?, name = "", colour = GOLD, count = "", message = NSAttributedString(), report: NSAttributedString?
  var lit: [String: NSColor] = [:], presses: Presses?, now = 0.0, buttons: [(String, () -> Void)] = []
  private var ball: Trackball { Trackball(side) }
  var align: NSTextAlignment { ball.upright ? .left : .center }
  static func scale(_ t: Trackball) -> CGFloat { t.upright ? 0.94 : 1.05 }
  static func size(_ t: Trackball) -> NSSize { let s = t.size(scale(t)); return t.upright ? NSSize(width: s.width + 456, height: s.height + 56) : NSSize(width: s.width + 84, height: s.height + 304) }
  private func place(_ i: Int) -> NSRect { NSRect(x: bounds.width - 42 - CGFloat(buttons.count - i) * 142 + 12, y: bounds.height - 66, width: 130, height: 36) }

  override func draw(_: NSRect) {
    let t = ball, k = Self.scale(t), drawn = t.size(k), x = t.upright && report == nil ? drawn.width + 68 : 42, column = NSRect(x: x, y: 0, width: bounds.width - x - 42, height: bounds.height)
    plate(bounds, 28)
    text(count, .text, 13.5, DIM).draw(at: NSPoint(x: x, y: 26))
    let esc = text("esc closes", .text, 13.5, DIM); esc.draw(at: NSPoint(x: column.maxX - esc.size().width, y: 26))
    if let r = report { r.draw(box: NSRect(x: x, y: 84, width: column.width, height: bounds.height - 168)) }
    else if let c = card {
      t.draw(at: t.upright ? NSPoint(x: 28, y: 28) : NSPoint(x: (bounds.width - drawn.width) / 2, y: 156), scale: k, words: nil) { b in lit[b].map { KeyLook(fill: $0, ink: BASE, dim: BASE) } ?? look(b, presses, nil, colour, idle: KeyLook(), now: now) }
      let title = fitting(c.words, in: NSSize(width: column.width, height: t.upright ? 150 : 48)), high = title.size(width: column.width).height, top: CGFloat = t.upright ? 118 : 64
      text(name, .bold, 16, colour, align).draw(box: NSRect(x: x, y: top, width: column.width, height: 20))
      title.draw(box: NSRect(x: x, y: t.upright ? top + 30 : top + 48 - high / 2, width: column.width, height: high))
      message.draw(box: NSRect(x: x, y: t.upright ? top + 30 + high + 26 : 160 + drawn.height + 16, width: column.width, height: t.upright ? 110 : 62)) }
    for (i, b) in buttons.enumerated() { plate(place(i), 10, KEY); text(b.0, .bold, 14, TEXT, .center).draw(middle: NSPoint(x: place(i).midX, y: place(i).midY)) } }
  /// As big as it goes: one line above the drawing, a few beside it.
  private func fitting(_ s: String, in room: NSSize) -> NSAttributedString {
    for size in stride(from: CGFloat(44), to: 18, by: -2) {
      let t = text(s, .title, size, TEXT, align, lines: 1.04), widest = s.split(separator: " ").map { text(String($0), .title, size).size().width }.max() ?? 0
      if t.size(width: room.width).height <= max(room.height, size * 1.1), widest <= room.width { return t } }
    return text(s, .title, 18, TEXT, align, lines: 1.04) }

  override func mouseDown(with e: NSEvent) {
    let p = convert(e.locationInWindow, from: nil)
    if let i = buttons.indices.first(where: { place($0).contains(p) }) { buttons[i].1() } else if p.y < 56 { window!.performDrag(with: e) } }
  // Whatever the trackball sends stops here.
  override var acceptsFirstResponder: Bool { true }
  override func performKeyEquivalent(with e: NSEvent) -> Bool { true }
  override func keyDown(with e: NSEvent) { if e.keyCode == 53 { nape.practice.close() } else if e.charactersIgnoringModifiers == " ", !e.isARepeat { buttons.first?.1() } }

  /// "02 held, then hold 03"
  func say(_ w: Card.Way, _ size: CGFloat) -> NSAttributedString {
    let start = w.second ? "\(second ?? "") held, then \(w.hold ? "hold " : "")" : w.hold ? "Hold " : "Press "
    return text(start, .text, size, TEXT, align) + text(w.buttons.sorted().joined(separator: " + "), .bold, size, TEXT, align) + text(w.buttons.count > 1 ? " together" : " ", .text, size, TEXT, align) }
}

final class Practice: NSObject, NSWindowDelegate {
  let view = PracticeView(), panel: FloatingPanel
  private var reader: Reader?, cards: [Card] = [], dull: Set<String> = [], deck: [Card] = [], total = 0, right = 0, missed: [String] = [], tries = 0, shown = false, turn = 0, resting = false
  private var known: [String: Int] { get { UserDefaults.standard.dictionary(forKey: "practice") as? [String: Int] ?? [:] } set { UserDefaults.standard.set(newValue, forKey: "practice") } }
  override init() { panel = floating(view, shadow: true); super.init(); panel.takesKeys = true; panel.level = .floating; panel.delegate = self }
  func toggle() { if panel.isVisible { close() } else { open() } }
  func windowDidResignKey(_: Notification) { close() }     // another app is in front now, and what you press would land there
  func close() {
    guard panel.isVisible else { return }
    reader?.stop(); reader = nil; turn += 1; panel.orderOut(nil); nape.sync(after: 0) }

  private func open() {
    guard nape.layer >= 0 else { nape.say("The trackball isn't plugged in"); return }
    guard let l = Labels.load() else { nape.say("Nothing is in use yet. In a terminal: nape apply"); return }
    cards = Card.all(l); dull = Card.dull(l)
    guard !cards.isEmpty else { nape.say("There is nothing to practise: the buttons only click"); return }
    nape.live.close(); nape.sheet.hide(); view.side = l.side; view.second = l.roles.second
    reader = Reader(l, onTick: { [self] in view.now = Reader.now; view.needsDisplay = true; if nape.layer < 0 { close(); nape.say("The trackball isn't plugged in any more") } }, onDone: { [self] in pressed($0) })
    view.presses = reader!.presses
    let f = pointerScreen().visibleFrame, s = PracticeView.size(Trackball(l.side))
    panel.setFrame(NSRect(x: f.midX - s.width / 2, y: f.midY - s.height / 2, width: s.width, height: s.height), display: false); panel.makeKeyAndOrderFront(nil); panel.makeFirstResponder(view)
    putPointer(at: NSPoint(x: f.midX, y: f.midY))          // the click still clicks, and here it hits nothing
    nape.sync(after: 0); reader!.start(); round() }
  /// Ten at a time, the ones you know least first.
  private func round() {
    let k = known; deck = cards.shuffled().sorted { (k[$0.key] ?? 0) < (k[$1.key] ?? 0) }.prefix(10).shuffled()
    total = deck.count; right = 0; missed = []; view.report = nil; next() }
  private func next() {
    turn += 1; tries = 0; shown = false; resting = false; view.lit = [:]
    guard let c = deck.first else { finish(); return }
    reader?.presses.mode = c.mode; view.card = c; view.name = c.special ? nape.title(c.mode) : "In any app"; view.colour = c.special ? COLORS[c.mode] ?? GOLD : GOLD
    view.count = "\(right + 1) of \(total)"; view.message = NSAttributedString(); view.buttons = [("Show me", { [self] in show() })] }
  private func pressed(_ d: Done) {
    guard let c = deck.first, !resting, !dull.contains(d.words) else { return }
    if d.words == c.words {
      let clean = tries == 0 && !shown; known[c.key] = clean ? max(0, known[c.key] ?? 0) + 1 : -1
      deck.removeFirst(); right += 1; resting = true
      view.lit = Dictionary(uniqueKeysWithValues: d.buttons.map { ($0, GREEN) })
      view.message = Self.well(clean, also: c.ways.first { Set($0.buttons) != Set(d.buttons) || $0.hold != d.hold }, view)
      let t = turn; DispatchQueue.main.asyncAfter(deadline: .now() + (clean ? 1.1 : 1.6)) { [self] in if t == turn { next() } }
    } else {
      tries += 1; if !missed.contains(c.words) { missed.append(c.words) }
      if tries > 1 { show() } else { view.message = text("That was ", .text, 16, DIM, view.align) + text(d.words, .bold, 16, TEXT, view.align) + text(". Try once more.", .text, 16, DIM, view.align) } } }
  static func well(_ clean: Bool, also: Card.Way?, _ view: PracticeView) -> NSAttributedString {
    let t = text(clean ? "Right." : "There it is.", .bold, 17, GREEN, view.align); guard let also else { return t }
    return t + text("\nAlso: ", .text, 14, DIM, view.align, lines: 1.5) + view.say(also, 14) }
  private func show() {
    guard let c = deck.first, let w = c.ways.first, !resting else { return }
    shown = true; if !missed.contains(c.words) { missed.append(c.words) }
    view.lit = Dictionary(uniqueKeysWithValues: w.buttons.map { ($0, ORANGE) }); if w.second, let s = view.second { view.lit[s] = GOLD }
    view.message = view.say(w, 18) + text("\nDo it once to go on.", .text, 14, DIM, view.align, lines: 1.5)
    let t = turn; DispatchQueue.main.asyncAfter(deadline: .now() + 2.2) { [self] in if t == turn, !resting { view.lit = [:] } } }
  private func finish() {
    view.report = Self.report(total, missed); view.card = nil; view.count = ""; view.lit = [:]
    view.buttons = [("Next round", { [self] in round() }), ("Close", { [self] in close() })] }
  static func report(_ total: Int, _ missed: [String]) -> NSAttributedString {
    if missed.isEmpty { return text("All \(total), first time", .title, 44, GREEN, lines: 1.1) + text("\nThe next round brings the ones you have seen least.", .text, 16, DIM, lines: 1.6) }
    return text("\(total - missed.count) of \(total) first time", .title, 44, GOLD, lines: 1.1) + text("\nThese come back in the next round:\n", .text, 16, DIM, lines: 1.7) + text(missed.joined(separator: "\n"), .bold, 18, TEXT, lines: 1.45) }
}
