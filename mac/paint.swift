// paint: a web page as a PNG or a PDF, drawn by the WebKit that every Mac has. No window, no Dock icon, nothing kept.
//   paint IN.html OUT.png WIDTH HEIGHT SCALE        one picture
//   paint IN.html OUT.pdf WIDTH HEIGHT PAGES        that many pages, one below the other in IN.html, on A4. 0: one page, as big as it is
// The page itself can say three things: window.complaint (stop, with this message), window.box ([width, height] to cut out,
// from the top left) and window.note (printed when all went well).
import Cocoa
import WebKit

func stop(_ s: String) -> Never { FileHandle.standardError.write(Data(("paint: " + s + "\n").utf8)); exit(1) }
let a = CommandLine.arguments
let sizes = a.dropFirst(3).compactMap(Double.init)
if a.count != 6 || sizes.count != 3 { stop("paint IN.html OUT.png WIDTH HEIGHT SCALE, or paint IN.html OUT.pdf WIDTH HEIGHT PAGES") }
var w = sizes[0], h = sizes[1]
let last = sizes[2], source = URL(fileURLWithPath: a[1]), out = a[2], book = out.hasSuffix(".pdf"), pages = book ? max(1, Int(last)) : 1

final class Painter: NSObject, WKNavigationDelegate {
  let view: WKWebView, window: NSWindow; var got: [Data] = [], note = ""
  override init() {
    let c = WKWebViewConfiguration(); c.websiteDataStore = .nonPersistent()
    let size = NSRect(x: 0, y: 0, width: w, height: h * Double(pages))
    view = WKWebView(frame: size, configuration: c); view.setValue(false, forKey: "drawsBackground")
    window = NSWindow(contentRect: size, styleMask: .borderless, backing: .buffered, defer: false); window.contentView = view
    super.init(); view.navigationDelegate = self
    view.loadFileURL(source, allowingReadAccessTo: URL(fileURLWithPath: "/")) }
  func webView(_: WKWebView, didFail _: WKNavigation!, withError e: Error) { stop(e.localizedDescription) }
  func webView(_: WKWebView, didFailProvisionalNavigation _: WKNavigation!, withError e: Error) { stop(e.localizedDescription) }
  func webViewWebContentProcessDidTerminate(_: WKWebView) { stop("WebKit stopped") }
  func webView(_: WKWebView, didFinish _: WKNavigation!) {
    let ask = "await document.fonts.ready; await new Promise(r => setTimeout(r, 50)); return { complaint: window.complaint || '', box: window.box || [], note: window.note || '' }"
    view.callAsyncJavaScript(ask, arguments: [:], in: nil, in: .page) { r in
      switch r {
      case .failure(let e): stop(e.localizedDescription)
      case .success(let v):
        let said = v as? [String: Any] ?? [:]
        if let s = said["complaint"] as? String, !s.isEmpty { stop(s) }
        if let b = said["box"] as? [Double], b.count == 2 { (w, h) = (b[0], b[1]) }
        self.note = said["note"] as? String ?? ""; self.next() } } }
  func next() {
    if got.count == pages { finish() }
    let c = WKPDFConfiguration(); c.rect = CGRect(x: 0, y: h * Double(got.count), width: w, height: h)
    view.createPDF(configuration: c) { r in switch r { case .failure(let e): stop(e.localizedDescription); case .success(let d): self.got.append(d); self.next() } } }
  func page(_ d: Data) -> CGPDFPage { guard let p = CGDataProvider(data: d as CFData).flatMap({ CGPDFDocument($0) })?.page(at: 1) else { stop("no page came out") }; return p }
  func done() -> Never { if !note.isEmpty { print(note) }; exit(0) }
  func finish() -> Never {
    if book {
      let k = last == 0 ? 1 : 0.75                         // on A4 the page is laid out in CSS pixels, 96 to the inch
      var box = CGRect(x: 0, y: 0, width: w * k, height: h * k)
      guard let c = CGContext(URL(fileURLWithPath: out) as CFURL, mediaBox: &box, [kCGPDFContextTitle: "Nape Pro cheat sheet"] as CFDictionary) else { stop("can't write \(out)") }
      for d in got { c.beginPDFPage(nil); c.scaleBy(x: k, y: k); c.drawPDFPage(page(d)); c.endPDFPage() }
      c.closePDF(); done() }
    let W = Int((w * last).rounded()), H = Int((h * last).rounded())
    guard let c = CGContext(data: nil, width: W, height: H, bitsPerComponent: 8, bytesPerRow: 0, space: CGColorSpace(name: CGColorSpace.sRGB)!, bitmapInfo: CGImageAlphaInfo.premultipliedLast.rawValue) else { stop("no room for a picture of \(W) by \(H)") }
    c.scaleBy(x: last, y: last); c.drawPDFPage(page(got[0]))
    guard let i = c.makeImage(), let d = CGImageDestinationCreateWithURL(URL(fileURLWithPath: out) as CFURL, "public.png" as CFString, 1, nil) else { stop("can't write \(out)") }
    CGImageDestinationAddImage(d, i, nil); if !CGImageDestinationFinalize(d) { stop("can't write \(out)") }; done() }
}
let app = NSApplication.shared; app.setActivationPolicy(.prohibited)
let p = Painter()
DispatchQueue.main.asyncAfter(deadline: .now() + 30) { stop("nothing came out within 30 seconds") }
app.run()
