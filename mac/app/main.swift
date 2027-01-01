// Nape.app: the Mac half of this setup. Lives in the menu bar and needs no special permission.
//   Nape.swift       changes the trackball's buttons to suit the app in front, does what its private keys ask for, the menu
//   Opens.swift      apps, links, folders, commands, shortcuts and windows
//   Switcher.swift   the app switcher                           Ring.swift       the ring
//   Sheet.swift      the cheat sheet, the hint, the QR code     Live.swift       the live view
//   Practice.swift   practice                                   Presses.swift    what a press does, worked out from ups and downs
//   Trackball.swift  the drawing of the trackball               Look.swift       colours, type, panels, the note
//   Pictures.swift   the pictures in the README, and the self-test
// What it listens for and which app gets which mode comes from made/app.json, every word on a button from made/sheet.json. lib/build.py writes both.
//   Nape --send "mode 3" | "mode auto" | "follow on" | "sheet" | "pdf" | "ring" | "live" | "practice" | "qr" | "reload"     talk to the running app
//   Nape --self-test | --replay | --draw DIR                                                           for mac/build.sh, the tests and the pictures
// Build: mac/build.sh
import Cocoa

let words = CommandLine.arguments
if let i = words.firstIndex(of: "--send"), i + 1 < words.count {
  DistributedNotificationCenter.default().postNotificationName(COMMAND, object: words[i + 1], userInfo: nil, deliverImmediately: true); exit(0) }
if words.contains("--replay") { replay() }
let application = NSApplication.shared
application.setActivationPolicy(.accessory)
if words.contains("--self-test") { selfTest() }
if let i = words.firstIndex(of: "--draw"), i + 1 < words.count { drawPictures(into: words[i + 1]) }
if let odd = words.dropFirst().first(where: { $0.hasPrefix("--") }) { print("Nape doesn't know \(odd)"); exit(2) }       // or a slip would start a second Nape beside the one in use
// One that was opened by hand beside this one: two would do everything twice.
for a in NSRunningApplication.runningApplications(withBundleIdentifier: Bundle.main.bundleIdentifier ?? "") where a != .current { a.terminate() }
// This is how launchctl stops it, and there is something to do before that.
signal(SIGTERM, SIG_IGN); let told = DispatchSource.makeSignalSource(signal: SIGTERM, queue: .main); told.setEventHandler { NSApp.terminate(nil) }; told.resume()
application.delegate = nape; application.run()
