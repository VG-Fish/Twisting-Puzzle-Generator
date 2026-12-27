import WebKit
import AppKit
// Runs the app in WebKit, the engine of every iPhone browser, in a phone-sized window that is never shown.
let args = CommandLine.arguments, address = URL(string: args[1])!, out = args[2]
let app = NSApplication.shared
app.setActivationPolicy(.accessory)
let config = WKWebViewConfiguration()
config.websiteDataStore = .nonPersistent()
config.userContentController.addUserScript(WKUserScript(source: """
window.problems = []; addEventListener('error', e => problems.push('error: ' + (e.message || e.target?.src)), true);
addEventListener('unhandledrejection', e => problems.push('rejection: ' + e.reason));
for (const k of ['error', 'warn']) { const old = console[k]; console[k] = (...a) => { problems.push(k + ': ' + a.join(' ')); old(...a); }; }
""", injectionTime: .atDocumentStart, forMainFrameOnly: false))
let web = WKWebView(frame: NSRect(x: 0, y: 0, width: 390, height: 664), configuration: config)
web.customUserAgent = "Mozilla/5.0 (iPhone; CPU iPhone OS 18_5 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.5 Mobile/15E148 Safari/604.1"
let window = NSWindow(contentRect: web.frame, styleMask: [.borderless], backing: .buffered, defer: false)
window.contentView = web
window.setFrameOrigin(NSPoint(x: 0, y: 0)); window.level = .floating; window.ignoresMouseEvents = true; window.orderFrontRegardless()
@MainActor func js(_ code: String) async -> Any? { do { return try await web.evaluateJavaScript(code) } catch { print("JS failed:", code.prefix(80), error.localizedDescription); return nil } }
@MainActor func until(_ code: String, _ what: String, _ seconds: Double = 40) async -> Bool {
  let end = Date().addingTimeInterval(seconds)
  while Date() < end { if (try? await web.evaluateJavaScript("Boolean(\(code))")) as? Bool == true { return true }; try? await Task.sleep(nanoseconds: 100_000_000) }
  print("GAVE UP:", what, await js("document.getElementById('status')?.textContent") ?? ""); return false }
@MainActor func shot(_ name: String) async { try? await Task.sleep(nanoseconds: 900_000_000)
  if let image = try? await web.takeSnapshot(configuration: nil), let tiff = image.tiffRepresentation, let png = NSBitmapImageRep(data: tiff)?.representation(using: .png, properties: [:]) { try? png.write(to: URL(fileURLWithPath: "\(out)/\(name).png")) }
  print(name, "sideways:", await js("document.documentElement.scrollWidth - innerWidth") ?? "?", "problems:", await js("JSON.stringify(window.problems)") ?? "?") }
Task { @MainActor in
  web.load(URLRequest(url: address))
  _ = await until("document.querySelectorAll('#printer-options button').length && !document.getElementById('example').disabled", "start"); await shot("1-start")
  _ = await js("window.ticks = 0; (function f() { ticks += 1; requestAnimationFrame(f); })()"); try? await Task.sleep(nanoseconds: 1_000_000_000); print("frames in a second:", await js("ticks") ?? "", "visible:", await js("document.visibilityState") ?? "")
  _ = await js("document.getElementById('hero-angle').value = 45; document.getElementById('hero-angle').dispatchEvent(new Event('input'))"); await shot("2-hero")
  _ = await js("document.getElementById('example').click()"); _ = await until("!document.getElementById('make').disabled", "crop"); await shot("3-crop")
  _ = await js("document.getElementById('make').click()"); _ = await until("!document.getElementById('angle').disabled && !document.getElementById('preview').hidden", "preview", 90);
  _ = await js("(() => { const a = document.getElementById('angle'); a.value = 40; a.dispatchEvent(new Event('input')); })()"); await shot("4-preview")
  _ = await js("document.getElementById('print-link').click()"); await shot("5-print")
  _ = await js("document.getElementById('play-link').click()"); _ = await until("document.querySelectorAll('.tray-slot').length === 16 && !document.getElementById('solve').disabled", "play", 60)
  _ = await js("document.querySelectorAll('.tray-slot')[0].click(); document.querySelectorAll('.board-slot')[5].click()"); await shot("6-play")
  print("progress:", await js("document.getElementById('progress').textContent") ?? "")
  _ = await js("document.getElementById('solve').click()"); await shot("7-solved")
  _ = await js("document.getElementById('twist').click()"); await shot("8-picture-b")
  print("status:", await js("document.getElementById('status').textContent") ?? "", "hint:", await js("document.getElementById('hint').textContent.trim()") ?? "")
  exit(0)
}
app.run()
