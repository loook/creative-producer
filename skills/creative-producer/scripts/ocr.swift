// macOS Vision OCR. Usage: ocr <image> [<image> ...]
// Output per image: "##<path>", then one "minY|maxY|width|text" line per recognized line (normalized, bottom-up).
import AppKit
import Foundation
import Vision

for p in CommandLine.arguments.dropFirst() {
  print("##" + p)
  guard let img = NSImage(contentsOfFile: p),
    let cg = img.cgImage(forProposedRect: nil, context: nil, hints: nil)
  else { continue }
  let req = VNRecognizeTextRequest()
  req.recognitionLevel = .accurate
  if #available(macOS 13.0, *) { req.automaticallyDetectsLanguage = true }
  try? VNImageRequestHandler(cgImage: cg).perform([req])
  for o in req.results ?? [] {
    guard let t = o.topCandidates(1).first else { continue }
    let b = o.boundingBox
    let s = t.string.replacingOccurrences(of: "\n", with: " ")
    print(String(format: "%.2f|%.2f|%.2f|", b.minY, b.maxY, b.width) + s)
  }
}
