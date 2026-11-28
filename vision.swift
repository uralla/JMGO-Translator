import Foundation
import Vision
import AppKit

struct Item: Codable {
    let x: Double
    let y: Double
    let w: Double
    let h: Double
    let text: String
    let confidence: Float
}
let request = VNRecognizeTextRequest()
request.recognitionLevel = .accurate
request.recognitionLanguages = ["zh-Hans", "en-US"]
request.usesLanguageCorrection = false
let handler = VNImageRequestHandler(url: URL(fileURLWithPath: CommandLine.arguments[1]))
try handler.perform([request])
let result = (request.results ?? []).compactMap { observation -> Item? in
    guard let candidate = observation.topCandidates(1).first else { return nil }
    let b = observation.boundingBox
    return Item(x: b.minX, y: 1-b.maxY, w: b.width, h: b.height, text: candidate.string, confidence: candidate.confidence)
}
FileHandle.standardOutput.write(try JSONEncoder().encode(result))
