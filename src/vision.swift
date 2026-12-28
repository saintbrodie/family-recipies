import Foundation
import Vision
import ImageIO
let arguments = CommandLine.arguments.dropFirst()
let findRegions = arguments.first == "--find-regions"
for path in arguments.dropFirst(findRegions ? 1 : 0) {
    autoreleasepool {
        let url = URL(fileURLWithPath:path)
        let start=Date()
        let request=VNRecognizeTextRequest()
        request.recognitionLevel = .accurate
        request.usesLanguageCorrection = findRegions
        if findRegions {
            request.recognitionLanguages = ["en-US"]
            request.automaticallyDetectsLanguage = false
        }
        do {
            try VNImageRequestHandler(url:url,options:[:]).perform([request])
            var lines=[[String:Any]]()
            for item in request.results ?? [] {
                guard let text=item.topCandidates(1).first else {continue}
                let r=item.boundingBox
                lines.append(["text":text.string,"score":text.confidence,"box":[r.minX,1-r.maxY,r.width,r.height]])
            }
            let obj:[String:Any]=["id":url.deletingPathExtension().lastPathComponent,"revision":request.revision,"os":ProcessInfo.processInfo.operatingSystemVersionString,"seconds":Date().timeIntervalSince(start),"lines":lines]
            let data=try JSONSerialization.data(withJSONObject:obj)
            print(String(decoding:data,as:UTF8.self))
        } catch { fputs("\(path): \(error)\n",stderr) }
    }
}
