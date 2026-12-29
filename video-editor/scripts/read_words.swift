// Reads the text in small pictures with macOS Vision:  swift read_words.swift a.png b.png ...   → one line of text per picture
import Foundation; import Vision; import AppKit
for p in CommandLine.arguments.dropFirst() {
  guard let i = NSImage(contentsOfFile: p)?.cgImage(forProposedRect: nil, context: nil, hints: nil) else { print(""); continue }
  let r = VNRecognizeTextRequest(); r.recognitionLevel = .accurate; r.usesLanguageCorrection = false
  try? VNImageRequestHandler(cgImage: i).perform([r])
  print((r.results ?? []).compactMap { $0.topCandidates(1).first?.string }.joined(separator: " ").replacingOccurrences(of: "\n", with: " "))
}
