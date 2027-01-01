// Works out what a press does, from the moments the buttons go down and up. The trackball only says which are down, so the
// live view and practice need this. The rules are the trackball's own, as measured on one with firmware 1.3.3 (docs/trackball.md).
//   - A press counts when the button comes up. After 0.39 s it is a hold instead. The click has no hold: it only waits for a second button.
//   - A second button within the pair's own wait makes it a pair, with a press and a hold of its own (also 0.39 s from the first).
//   - Later than that, the first button's hold starts at once, except when it opens the second set: then the second one waits until
//     the first has made up its mind.
import Foundation

struct Done { let buttons: [String], hold: Bool, words: String, at: Double }

final class Presses {
  static let hold = 0.39
  let labels: Labels, pairs: [Set<String>: Labels.Pair]
  var mode = 1, onDone: (Done) -> Void = { _ in }
  private(set) var pending: (buttons: [String], since: Double, mode: Int)?, held: (layer: Int, by: String)?          // held: what a button that is down has turned on
  private(set) var down: [String] = []
  private var queue: [(at: Double, down: Bool, button: String)] = []
  init(_ l: Labels) { labels = l; pairs = Dictionary((l.pairs + l.quick).map { (Set($0.buttons), $0) }, uniquingKeysWith: { a, _ in a }) }

  /// What letting go now gives, and what keeping it down gives.
  func choice(_ buttons: [String], _ mode: Int) -> Words {
    if buttons.count == 2, let p = pairs[Set(buttons)] { return p.words }
    return labels.mode(mode).buttons[buttons[0]] ?? Words(tap: "", hold: "", tapKeys: "", holdKeys: "") }
  private var now: Int { held?.layer == HELD ? HELD : mode }
  private func opensSecond(_ b: String, _ mode: Int) -> Bool { mode != HELD && choice([b], mode).layer == HELD }
  private func finish(_ p: (buttons: [String], since: Double, mode: Int), hold: Bool, _ t: Double) {
    let w = choice(p.buttons, p.mode), h = hold && w.plain != true
    if h, let l = w.layer { held = (l, p.buttons[0]) }
    let what = h && w.same != true ? w.hold : w.tap; if !what.isEmpty { onDone(Done(buttons: p.buttons, hold: h, words: what, at: t)) } }

  func tick(_ t: Double) {
    while let p = pending {
      let plain = p.buttons.count == 1 && choice(p.buttons, p.mode).plain == true
      let due = p.since + (plain ? (pairs.filter { $0.key.contains(p.buttons[0]) }.map(\.value.wait).max() ?? 0) / 1000 : Self.hold)
      if due > t { return }
      pending = nil; finish(p, hold: true, due)
      let q = queue; queue = []; for e in q { step(e.down ? due : max(e.at, due), e.down, e.button) } } }
  func set(_ now: [String], at t: Double) {
    tick(t)
    for b in down where !now.contains(b) { down.removeAll { $0 == b }; step(t, false, b) }
    for b in now where !down.contains(b) { down.append(b); step(t, true, b) } }
  func forget() { pending = nil; held = nil; down = []; queue = [] }
  private func step(_ t: Double, _ isDown: Bool, _ b: String) {
    if isDown {
      guard let p = pending else { pending = ([b], t, now); return }
      guard p.buttons.count == 1 else { queue.append((t, true, b)); return }
      if let two = pairs[[p.buttons[0], b]], t - p.since <= two.wait / 1000 + 1e-6 { pending!.buttons.append(b); return }
      if opensSecond(p.buttons[0], p.mode) { queue.append((t, true, b)); return }
      pending = nil; finish(p, hold: true, t); pending = ([b], t, now); return }
    if queue.contains(where: { $0.down && $0.button == b }) { queue.append((t, false, b)); return }
    if let p = pending, p.buttons.contains(b) {
      pending = nil; finish(p, hold: false, t)
      let q = queue; queue = []; for e in q { step(t, e.down, e.button) }; return }
    if b == held?.by { held = nil } }
}
