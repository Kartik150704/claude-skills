import AVFoundation
import AppKit
let a=AVURLAsset(url:URL(fileURLWithPath:CommandLine.arguments[1])); let g=AVAssetImageGenerator(asset:a)
g.requestedTimeToleranceBefore = .zero; g.requestedTimeToleranceAfter = .zero; g.maximumSize=CGSize(width:640,height:360)
for f in CommandLine.arguments[3...]{ let i=try! g.copyCGImage(at:CMTime(value:Int64(f)!,timescale:30),actualTime:nil); try! NSBitmapImageRep(cgImage:i).representation(using:.png,properties:[:])!.write(to:URL(fileURLWithPath:CommandLine.arguments[2]+"/v"+f+".png")) }
print(CMTimeGetSeconds(a.duration),"s, audio tracks",a.tracks(withMediaType:.audio).count)
