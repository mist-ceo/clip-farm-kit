// Print the person's bounding box for each image, using Apple Vision person segmentation on-device.
// Usage: swift person_box.swift <img> [img ...]
// Output per line: <path> <x0> <y0> <x1> <y1> <coverage>, normalised 0-1, top-left origin.
// Prints "<path> none" when no person is found.
import Foundation
import Vision
import CoreImage

let ctx = CIContext()
for path in CommandLine.arguments.dropFirst() {
    guard let src = CIImage(contentsOf: URL(fileURLWithPath: path)),
          let cg = ctx.createCGImage(src, from: src.extent) else { print("\(path) none"); continue }
    let req = VNGeneratePersonSegmentationRequest()
    req.qualityLevel = .balanced
    req.outputPixelFormat = kCVPixelFormatType_OneComponent8
    try? VNImageRequestHandler(cgImage: cg, options: [:]).perform([req])
    guard let buf = req.results?.first?.pixelBuffer else { print("\(path) none"); continue }
    CVPixelBufferLockBaseAddress(buf, .readOnly)
    let w = CVPixelBufferGetWidth(buf), h = CVPixelBufferGetHeight(buf), row = CVPixelBufferGetBytesPerRow(buf)
    let p = CVPixelBufferGetBaseAddress(buf)!.assumingMemoryBound(to: UInt8.self)
    var x0 = w, y0 = h, x1 = -1, y1 = -1, n = 0
    // A row or column only counts if enough of it is person, so stray mask specks don't stretch the box.
    var rows = [Int](repeating: 0, count: h), cols = [Int](repeating: 0, count: w)
    for y in 0..<h { for x in 0..<w where p[y * row + x] > 127 { rows[y] += 1; cols[x] += 1; n += 1 } }
    CVPixelBufferUnlockBaseAddress(buf, .readOnly)
    let minRow = max(2, w / 100), minCol = max(2, h / 100)
    for y in 0..<h where rows[y] >= minRow { y0 = min(y0, y); y1 = max(y1, y) }
    for x in 0..<w where cols[x] >= minCol { x0 = min(x0, x); x1 = max(x1, x) }
    if x1 < 0 || y1 < 0 { print("\(path) none"); continue }
    print(String(format: "%@ %.3f %.3f %.3f %.3f %.3f", path, Double(x0) / Double(w), Double(y0) / Double(h),
                 Double(x1 + 1) / Double(w), Double(y1 + 1) / Double(h), Double(n) / Double(w * h)))
}
