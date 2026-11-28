import Foundation
import Translation

let lang = CommandLine.arguments[1]
let source = Locale.Language(identifier: "zh-Hans")
let target = Locale.Language(identifier: lang)
let input = try JSONDecoder().decode([String].self, from: FileHandle.standardInput.readDataToEndOfFile())
let session = TranslationSession(installedSource: source, target: target)
var output: [String: String] = [:]
for line in input {
    do {
        let response = try await session.translate(line)
        output[line] = response.targetText
    } catch {
        FileHandle.standardError.write(Data("\(error)\n".utf8))
    }
}
FileHandle.standardOutput.write(try JSONEncoder().encode(output))
