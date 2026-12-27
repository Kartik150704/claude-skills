// subject_mask: writes a grayscale PNG mask of the foreground subject(s) of an image (white = subject).
// Uses Apple Vision (macOS 14+): VNGenerateForegroundInstanceMaskRequest, falls back to person segmentation.
// usage: subject_mask <in.jpg|png> <out_mask.png> [--person]
import Foundation
import Vision
import CoreImage
import ImageIO
import UniformTypeIdentifiers

let args = CommandLine.arguments
guard args.count >= 3 else { FileHandle.standardError.write("usage: subject_mask in out.png [--person]\n".data(using: .utf8)!); exit(2) }
let inURL = URL(fileURLWithPath: args[1]), outURL = URL(fileURLWithPath: args[2])
let personOnly = args.contains("--person")
guard let src = CGImageSourceCreateWithURL(inURL as CFURL, nil),
      let cg = CGImageSourceCreateImageAtIndex(src, 0, nil) else { print("cannot read image"); exit(1) }
let handler = VNImageRequestHandler(cgImage: cg, options: [:])
var maskCI: CIImage? = nil
do {
    if !personOnly {
        let req = VNGenerateForegroundInstanceMaskRequest()
        try handler.perform([req])
        if let obs = req.results?.first {
            let buf = try obs.generateScaledMaskForImage(forInstances: obs.allInstances, from: handler)
            maskCI = CIImage(cvPixelBuffer: buf)
            if args.contains("--instances") {   // also write one mask per detected instance: out_1.png, out_2.png ...
                let ctx0 = CIContext()
                for inst in obs.allInstances {
                    let b = try obs.generateScaledMaskForImage(forInstances: IndexSet(integer: inst), from: handler)
                    let ci = CIImage(cvPixelBuffer: b)
                    let u = outURL.deletingPathExtension().path + "_\(inst).png"
                    if let cgm = ctx0.createCGImage(ci, from: CGRect(x: 0, y: 0, width: cg.width, height: cg.height), format: .L8, colorSpace: CGColorSpaceCreateDeviceGray()),
                       let d = CGImageDestinationCreateWithURL(URL(fileURLWithPath: u) as CFURL, UTType.png.identifier as CFString, 1, nil) {
                        CGImageDestinationAddImage(d, cgm, nil); CGImageDestinationFinalize(d)
                    }
                }
                print("instances \(obs.allInstances.count)")
            }
        }
    }
    if maskCI == nil {
        let req = VNGeneratePersonSegmentationRequest()
        req.qualityLevel = .accurate
        req.outputPixelFormat = kCVPixelFormatType_OneComponent8
        try handler.perform([req])
        if let obs = req.results?.first {
            var m = CIImage(cvPixelBuffer: obs.pixelBuffer)
            let sx = CGFloat(cg.width) / m.extent.width, sy = CGFloat(cg.height) / m.extent.height
            m = m.transformed(by: CGAffineTransform(scaleX: sx, y: sy))
            maskCI = m
        }
    }
} catch { print("vision error: \(error)"); exit(1) }
guard let mask = maskCI else { print("no subject found"); exit(3) }
let ctx = CIContext()
let gray = CGColorSpaceCreateDeviceGray()
guard let out = ctx.createCGImage(mask, from: CGRect(x: 0, y: 0, width: cg.width, height: cg.height), format: .L8, colorSpace: gray),
      let dest = CGImageDestinationCreateWithURL(outURL as CFURL, UTType.png.identifier as CFString, 1, nil) else { print("write failed"); exit(1) }
CGImageDestinationAddImage(dest, out, nil)
CGImageDestinationFinalize(dest)
print("ok \(cg.width)x\(cg.height)")
