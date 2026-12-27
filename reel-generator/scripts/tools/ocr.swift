// ocr: print recognized text lines (with normalized y) for each image path given. Apple Vision, accurate mode.
import Foundation
import Vision
import ImageIO
for path in CommandLine.arguments.dropFirst() {
    guard let src = CGImageSourceCreateWithURL(URL(fileURLWithPath: path) as CFURL, nil),
          let cg = CGImageSourceCreateImageAtIndex(src, 0, nil) else { continue }
    let req = VNRecognizeTextRequest()
    req.recognitionLevel = .accurate
    req.usesLanguageCorrection = true
    try? VNImageRequestHandler(cgImage: cg, options: [:]).perform([req])
    var lines: [String] = []
    for o in req.results ?? [] {
        if let t = o.topCandidates(1).first, t.confidence > 0.4 {
            let b = o.boundingBox
            lines.append(String(format: "%.2f|%.2f|%@", 1 - b.midY, b.height, t.string))
        }
    }
    print("@@ \(path)")
    for l in lines { print(l) }
}
