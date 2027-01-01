// Every panel drawn into a file, for the README and the tests; and the self-test that mac/build.sh runs before it puts a new app in place.
import Cocoa

/// A view as a PNG, twice as many pixels as points, without a window.
func picture(_ v: NSView, _ size: NSSize, _ file: String, scale: CGFloat = 2) {
  v.frame = NSRect(origin: .zero, size: size)
  let rep = NSBitmapImageRep(bitmapDataPlanes: nil, pixelsWide: Int(size.width * scale), pixelsHigh: Int(size.height * scale), bitsPerSample: 8, samplesPerPixel: 4, hasAlpha: true, isPlanar: false, colorSpaceName: .deviceRGB, bytesPerRow: 0, bitsPerPixel: 0)!
  let made = NSGraphicsContext(bitmapImageRep: rep)!, c = made.cgContext
  c.scaleBy(x: scale, y: scale); if v.isFlipped { c.translateBy(x: 0, y: size.height); c.scaleBy(x: 1, y: -1) }
  NSGraphicsContext.saveGraphicsState(); NSGraphicsContext.current = NSGraphicsContext(cgContext: c, flipped: v.isFlipped); v.draw(v.bounds); NSGraphicsContext.restoreGraphicsState()
  try! rep.representation(using: .png, properties: [:])!.write(to: URL(fileURLWithPath: file)) }

/// The pages of the ring side by side, two in a row. Something is picked on each, so every colour shows.
final class RingsView: Canvas {
  let ring: RingView; init(_ r: RingView) { ring = r; super.init(frame: .zero) }; required init?(coder: NSCoder) { nil }
  static let step: CGFloat = 428
  static func size(_ n: Int) -> NSSize { NSSize(width: step * CGFloat(min(n, 2)), height: step * CGFloat((n + 1) / 2)) }
  override func draw(_: NSRect) { for (i, p) in ring.pages.enumerated() {
    let want = ["up right", "down", "right", "left"][i % 4], way = p.places[want] == nil ? p.places.keys.sorted()[0] : want
    ring.page = i; pick(ring, way); ring.centre = NSPoint(x: Self.step * (CGFloat(i % 2) + 0.5), y: Self.step * (CGFloat(i / 2) + 0.5)); ring.draw(.zero) } } }
private func pick(_ r: RingView, _ way: String?) { r.picked = way; r.lean = way.map { NSPoint(x: 7 * cos(RingView.angle($0)), y: 7 * sin(RingView.angle($0))) } ?? .zero }

func drawPictures(into dir: String) -> Never {
  try? FileManager.default.createDirectory(atPath: dir, withIntermediateDirectories: true)
  guard let l = Labels.load(), let d = FileManager.default.contents(atPath: DIR + "/made/app.json"), let c = try? JSONDecoder().decode(Config.self, from: d) else { print("made/sheet.json or made/app.json can't be read"); exit(1) }
  nape.config = c; let ball = Trackball(l.side)

  let ring = RingView(); ring.pages = c.ring ?? []; ring.centre = NSPoint(x: 230, y: 214)
  for (i, p) in ring.pages.enumerated() { ring.page = i; pick(ring, nil); picture(ring, NSSize(width: 460, height: 490), "\(dir)/ring-\(i + 1).png"); pick(ring, p.places["right"] == nil ? p.places.keys.sorted()[0] : "right"); picture(ring, NSSize(width: 460, height: 490), "\(dir)/ring-\(i + 1)-picked.png") }

  let sw = SwitcherView(), some = ["Finder", "Safari", "Mail", "Notes", "Messages", "Calendar", "Music", "Preview", "System Settings"].compactMap { n in nape.find(n).map { (n, NSWorkspace.shared.icon(forFile: $0.resolvingSymlinksInPath().path)) } }
  func switcher(_ n: Int, _ picked: Int, _ file: String, edge: CGFloat = 20) {
    sw.apps = some.prefix(n).enumerated().map { Entry(name: $1.0, icon: $1.1, pid: pid_t($0 + 1)) }; sw.badges = [3: "2", 5: "3"]; sw.picked = picked
    let s = SwitcherView.size(sw.apps.count); sw.grid = NSRect(x: edge, y: edge, width: s.width, height: s.height); picture(sw, NSSize(width: s.width + 2 * edge, height: s.height + 2 * edge), "\(dir)/\(file).png") }
  switcher(9, 1, "switcher"); switcher(9, -1, "switcher-none")
  SHADE = .clear; ring.listsPages = false                  // these two are for the README, where there is no screen to darken behind them
  switcher(8, 1, "switcher-plain", edge: 4); if !ring.pages.isEmpty { picture(RingsView(ring), RingsView.size(ring.pages.count), "\(dir)/rings.png") }

  let live = LiveView(), p = Presses(l), size = LiveView.size(ball); live.labels = l; live.presses = p; live.now = 10
  picture(live, size, "\(dir)/live.png")
  let one = l.follows.first ?? BUTTONS.first { $0 != l.roles.click && $0 != l.roles.second }!, mode = l.modes.count > 1 ? l.modes[1].n : 1
  p.mode = mode; live.mode = mode; p.set([one], at: 9.76); picture(live, size, "\(dir)/live-hold.png")
  p.forget(); live.mode = 1; p.mode = 1
  if let two = l.pairs.first(where: { $0.wait > 200 && !$0.hold.isEmpty }) { p.set([two.buttons[0]], at: 9.8); p.set(two.buttons, at: 9.82); picture(live, size, "\(dir)/live-pair.png"); p.forget() }
  if let second = l.roles.second {
    let held = l.mode(HELD).buttons.filter { !$0.value.hold.isEmpty }.keys.sorted()
    live.held = true; live.done = held.prefix(3).enumerated().map { let w = l.mode(HELD).buttons[$1]!; return Done(buttons: [$1], hold: $0 == 0, words: $0 == 0 ? w.hold : w.tap, at: 9.9 - Double($0)) }
    p.set([second], at: 8); p.tick(9); picture(live, size, "\(dir)/live-second.png"); p.forget(); live.held = false
    let hint = HintView(); hint.labels = l; picture(hint, HintView.size(ball), "\(dir)/hint.png") }

  let cards = Card.all(l), pr = PracticeView(), room = PracticeView.size(ball); pr.side = l.side; pr.second = l.roles.second; pr.count = "4 of 10"; pr.buttons = [("Show me", {})]
  func ask(_ q: Card) { pr.card = q; pr.name = q.special ? nape.title(q.mode) : "In any app"; pr.colour = q.special ? COLORS[q.mode] ?? GOLD : GOLD; pr.lit = [:]; pr.message = NSAttributedString() }
  if let q = cards.first(where: { $0.special && $0.mode != 1 }) ?? cards.first { ask(q); picture(pr, room, "\(dir)/practice-ask.png") }
  if let q = cards.first(where: { !$0.special && $0.ways.count > 1 }) ?? cards.first { ask(q); pr.lit = Dictionary(uniqueKeysWithValues: q.ways[0].buttons.map { ($0, GREEN) }); pr.message = Practice.well(true, also: q.ways.dropFirst().first, pr); picture(pr, room, "\(dir)/practice.png") }
  if let q = cards.first(where: { $0.ways[0].second && $0.ways[0].hold }) { ask(q); pr.lit = [q.ways[0].buttons[0]: ORANGE, l.roles.second!: GOLD]; pr.message = pr.say(q.ways[0], 18) + text("\nDo it once to go on.", .text, 14, DIM, pr.align, lines: 1.5); picture(pr, room, "\(dir)/practice-shown.png") }
  pr.card = nil; pr.count = ""; pr.buttons = [("Next round", {}), ("Close", {})]; pr.report = Practice.report(10, cards.prefix(4).map(\.words)); picture(pr, room, "\(dir)/practice-end.png")

  let code = CodeView(); code.link = "github.com/DAEMON-404/nape-pro-setup"; code.code = CodeView.make("https://" + code.link); picture(code, CodeView.size, "\(dir)/qr.png")
  let note = NoteView(); note.edge = COLORS[mode] ?? LINE; note.words = nape.modeNote(mode); picture(note, Note.size(note.words), "\(dir)/note.png")
  note.edge = LINE; note.words = text("settings.toml: [speed] pointer has to be a whole number from 400 to 4000, in steps of 50, and this line is long on purpose", .bold, 15, TEXT, .center); picture(note, Note.size(note.words), "\(dir)/note-long.png")

  // What practice can ask for: the press engine has to agree with every way of doing it.
  var bad = 0; for c in cards { for w in c.ways {
    let q = Presses(l), first = w.second ? [l.roles.second!] : [], dull = Card.dull(l); var got: [String] = []; q.mode = c.mode; q.onDone = { if !dull.contains($0.words) { got.append($0.words) } }
    var t = 1.0; if w.second { q.set(first, at: t); t = 2 }; q.set(first + w.buttons, at: t); q.tick(t + (w.hold ? 0.5 : 0.1)); q.set(first, at: t + (w.hold ? 0.6 : 0.12)); q.set([], at: t + 1); q.tick(9)
    if got != [c.words] { bad += 1; print("WRONG \(c.words), mode \(c.mode), \(w): \(got)") } }; if c.ways.isEmpty { bad += 1; print("NO WAY \(c.words)") } }
  print("\(cards.count) cards for practice, \(bad) wrong"); exit(bad == 0 ? 0 : 1) }

/// Lines of "seconds down 03", "seconds up 03" and "seconds mode 3" in, what the presses did out.
func replay() -> Never {
  guard let l = Labels.load() else { print("made/sheet.json can't be read"); exit(1) }
  let p = Presses(l); var down: [String] = []
  p.onDone = { print(String(format: "%.3f", $0.at), $0.hold ? "hold" : "press", $0.buttons.joined(separator: "+"), $0.words, separator: "\t") }
  while let line = readLine() {
    let w = line.split(separator: " ").map(String.init); guard w.count == 3, let t = Double(w[0]) else { continue }
    if w[1] == "mode" { p.tick(t); p.mode = Int(w[2]) ?? 1; continue }
    if w[1] == "down" { down.append(w[2]) } else { down.removeAll { $0 == w[2] } }
    p.set(down, at: t) }
  p.tick(.greatestFiniteMagnitude); exit(0) }

func selfTest() -> Never {
  var wrong = 0
  func check<T: Equatable>(_ what: String, _ cases: [(T, String?)], _ does: (T) -> String?) {
    let bad = cases.filter { does($0.0) != $0.1 }; wrong += bad.count
    for (given, want) in bad { print("WRONG", given, "gave", does(given) ?? "nothing", "and not", want ?? "nothing") }
    print("\(what): \(cases.count - bad.count) of \(cases.count) right") }

  let same = ["https://example.com/a?b=c#d", "http://192.0.2.7:8080/?x='a'b'='c", "HTTPS://A.COM/X", "https://a.com/Schr's_cat", "https://youtu.be/abc_-", "https://en.wikipedia.org/wiki/Apple_Inc.", "https://a.com/Python_(language)"]
  check("a copied link", same.map { ($0, $0) } + [("  example.com/page \n", "https://example.com/page"), ("see https://example.com/x for more", "https://example.com/x"), ("https://a.com/?f=A|B", "https://a.com/?f=A%7CB"), ("https://a.com/x)", "https://a.com/x"),
    ("A title\nhttps://a.com/x\nhttps://b.com", "https://a.com/x"), ("<https://a.com/x>", "https://a.com/x"), ("[a note](https://a.com/x)", "https://a.com/x"), ("See https://a.com/x. Then", "https://a.com/x"), ("https://a.com/x, and more", "https://a.com/x"),
    ("curl 'https://a.com/x?y=1' -s", "https://a.com/x?y=1"), ("(https://a.com/Python_(language))", "https://a.com/Python_(language)"), ("(see https://a.com/x).", "https://a.com/x"), ("`https://a.com/x`", "https://a.com/x"), ("<a href='https://a.com/x'>", "https://a.com/x"),
    ("[[https://a.com/x|name]]", "https://a.com/x"), ("**https://a.com/x**", "https://a.com/x"), ("“https://a.com/x”", "https://a.com/x"), ("localhost:3000", "http://localhost:3000"), ("192.168.1.20", "http://192.168.1.20"), ("10.0.0.5:8080/admin?x=1", "http://10.0.0.5:8080/admin?x=1"),
    ("me@example.com", nil), ("rm -rf /", nil), ("just words", nil), ("javascript:alert(1)", nil), ("file:///etc/passwd", nil), ("ftp://example.com/x", nil), ("", nil), ("notes about example.com today", nil), ("10.0.0.5 and more", nil), ("localhost; rm -rf /", nil), ("version 1.2.3.4", nil), ("https://", nil)]) { linkIn($0)?.absoluteString }

  let link = URL(string: "https://a.com/x?y=1&z=ä b".addingPercentEncoding(withAllowedCharacters: .urlFragmentAllowed)!)!
  check("$LINK in an address", [("https://web.archive.org/web/*/$LINK", "https://web.archive.org/web/*/https://a.com/x?y=1&z=%C3%A4%20b"), ("things:///add?title=Read&notes=$LINK", "things:///add?title=Read&notes=https%3A%2F%2Fa.com%2Fx%3Fy%3D1%26z%3D%25C3%25A4%2520b"),
    ("https://a.com/#q=$LINK&r=$LINK", "https://a.com/#q=https%3A%2F%2Fa.com%2Fx%3Fy%3D1%26z%3D%25C3%25A4%2520b&r=https%3A%2F%2Fa.com%2Fx%3Fy%3D1%26z%3D%25C3%25A4%2520b"), ("https://a.com", "https://a.com")]) { fill($0, with: link) }
  check("a command for the terminal", [("echo 'hi' \"$LINK\"", "eval 'echo '\\''hi'\\'' \"$LINK\"'")]) { c in script(c, link).components(separatedBy: "\n").first { $0.hasPrefix("eval") } }
  check("the link beside it", [("https://a.com/?x='a'b", "export LINK='https://a.com/?x='\\''a'\\''b'")]) { l in script("true", URL(string: l)).components(separatedBy: "\n").first { $0.hasPrefix("export") } }

  // Going back after one of Raycast's lists: t is there, f is Raycast in front, two letters for each quarter of a second.
  check("going back to the app before", [("-- -- tf tf tf -f -f", "back"), ("-- tf -f tf tf -f -f", "back"), ("tf tf --", "stop"), ("t- t- --", "stop"), (Array(repeating: "-f", count: 16).joined(separator: " "), "stop"), ("-- tf tf", "wait")]) { s in
    var list = Shown(), next = Shown.Next.wait; for w in s.split(separator: " ") where next == .wait { next = list.step(there: w.hasPrefix("t"), front: w.hasSuffix("f")) }; return "\(next)" }

  // A click on a panel, or a drag? The panel is never on the screen, and the pointer's way is made up: steps to the right and up.
  let p = floating(NSView(), NSSize(width: 300, height: 200))
  check("a click or a drag", [([[CGFloat]](), "click 0 0"), ([[1, 1], [2, 1]], "click 0 0"), ([[3, 0], [20, 10], [60, -30]], "drag 60 -30"), ([[40, 0], [0, 0]], "drag 0 0")]) { way in
    p.setFrameOrigin(NSPoint(x: 100, y: 100)); var at = NSPoint(x: 500, y: 500), steps = way, got = "", first = true
    for k in way.map({ _ in NSEvent.EventType.leftMouseDragged }) + [.leftMouseUp] { NSApp.postEvent(NSEvent.mouseEvent(with: k, location: .zero, modifierFlags: [], timestamp: 0, windowNumber: p.windowNumber, context: nil, eventNumber: 0, clickCount: 1, pressure: 1)!, atStart: false) }
    clickOrDrag(p, pointer: { if first { first = false } else if !steps.isEmpty { let s = steps.removeFirst(); at = NSPoint(x: 500 + s[0], y: 500 + s[1]) }; return at }, click: { got += "click" }, moved: { got += "drag" })
    return "\(got) \(Int(p.frame.origin.x - 100)) \(Int(p.frame.origin.y - 100))" }
  exit(wrong == 0 ? 0 : 1) }
