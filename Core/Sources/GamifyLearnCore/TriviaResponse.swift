import Foundation

/// Root JSON object of `api.php` responses: `{ "response_code": 0, "results": [...] }`.
public struct TriviaResponse: Codable, Equatable {
    public let responseCode: Int
    public let results: [Question]

    enum CodingKeys: String, CodingKey {
        case responseCode = "response_code"
        case results
    }

    public init(responseCode: Int, results: [Question]) {
        self.responseCode = responseCode
        self.results = results
    }
}
