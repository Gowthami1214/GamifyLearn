import Foundation
#if canImport(FoundationNetworking)
import FoundationNetworking
#endif

public enum QuizServiceError: LocalizedError, Equatable {
    case invalidRequest
    case badStatus(Int)
    case decodingFailed
    case noQuestions
    case rateLimited
    case apiError(code: Int)
    case offline
    case timedOut
    case network

    public var errorDescription: String? {
        switch self {
        case .invalidRequest:
            return "The quiz request could not be created. Please try another topic."
        case .badStatus(let status):
            return "The quiz server is having trouble right now (status \(status)). Please try again shortly."
        case .decodingFailed:
            return "The questions we received were not in the expected format. Please try again."
        case .noQuestions:
            return "There are no questions available for this topic right now. Please try another topic."
        case .rateLimited:
            return "You're going a little fast! Please wait a few seconds and try again."
        case .apiError(let code):
            return "The quiz server returned an unexpected response (code \(code)). Please try again."
        case .offline:
            return "You appear to be offline. Check your internet connection and try again."
        case .timedOut:
            return "The quiz server took too long to respond. Please try again."
        case .network:
            return "We couldn't reach the quiz server. Please try again."
        }
    }

    /// Maps transport errors to friendly service errors.
    public static func from(_ urlError: URLError) -> QuizServiceError {
        switch urlError.code {
        case .notConnectedToInternet, .networkConnectionLost:
            return .offline
        case .timedOut:
            return .timedOut
        default:
            return .network
        }
    }

    /// Friendly, user-facing text for any error thrown while loading a quiz.
    public static func friendlyMessage(for error: Error) -> String {
        if let serviceError = error as? QuizServiceError {
            return serviceError.errorDescription ?? QuizServiceError.network.errorDescription!
        }
        if let urlError = error as? URLError {
            return from(urlError).errorDescription!
        }
        return QuizServiceError.network.errorDescription!
    }
}

/// Loads and prepares questions from the Open Trivia Database.
public final class QuizService {
    public static let defaultBaseURL = URL(string: "https://opentdb.com/api.php")!
    public static let requestTimeout: TimeInterval = 15

    private let client: HTTPClient
    private let baseURL: URL
    private let amount: Int

    public init(client: HTTPClient = URLSessionHTTPClient(), baseURL: URL = QuizService.defaultBaseURL, amount: Int = 5) {
        self.client = client
        self.baseURL = baseURL
        self.amount = amount
    }

    public func makeRequest(categoryID: Int) throws -> URLRequest {
        guard var components = URLComponents(url: baseURL, resolvingAgainstBaseURL: false) else {
            throw QuizServiceError.invalidRequest
        }
        components.queryItems = [
            URLQueryItem(name: "amount", value: String(amount)),
            URLQueryItem(name: "category", value: String(categoryID)),
            URLQueryItem(name: "type", value: "multiple")
        ]
        guard let url = components.url else { throw QuizServiceError.invalidRequest }
        var request = URLRequest(url: url, cachePolicy: .reloadIgnoringLocalCacheData, timeoutInterval: Self.requestTimeout)
        request.httpMethod = "GET"
        request.setValue("application/json", forHTTPHeaderField: "Accept")
        return request
    }

    /// Fetches questions. Throws `CancellationError` when the calling task is cancelled.
    public func fetchQuestions(categoryID: Int) async throws -> [PreparedQuestion] {
        let request = try makeRequest(categoryID: categoryID)
        let data: Data
        let response: HTTPURLResponse
        do {
            (data, response) = try await client.send(request)
        } catch let error as URLError where error.code == .cancelled {
            throw CancellationError()
        } catch let error as URLError {
            throw QuizServiceError.from(error)
        }
        try Task.checkCancellation()

        guard (200...299).contains(response.statusCode) else {
            throw QuizServiceError.badStatus(response.statusCode)
        }
        let decoded: TriviaResponse
        do {
            decoded = try JSONDecoder().decode(TriviaResponse.self, from: data)
        } catch {
            throw QuizServiceError.decodingFailed
        }
        switch decoded.responseCode {
        case 0: break
        case 1: throw QuizServiceError.noQuestions
        case 5: throw QuizServiceError.rateLimited
        default: throw QuizServiceError.apiError(code: decoded.responseCode)
        }
        guard !decoded.results.isEmpty else { throw QuizServiceError.noQuestions }
        return decoded.results.map(PreparedQuestion.init(question:))
    }
}
