import XCTest
#if canImport(FoundationNetworking)
import FoundationNetworking
#endif
@testable import GamifyLearnCore

private final class StubHTTPClient: HTTPClient {
    enum Outcome {
        case response(status: Int, body: Data)
        case failure(Error)
    }

    let outcome: Outcome
    private(set) var lastRequest: URLRequest?

    init(_ outcome: Outcome) { self.outcome = outcome }

    func send(_ request: URLRequest) async throws -> (Data, HTTPURLResponse) {
        lastRequest = request
        switch outcome {
        case .response(let status, let body):
            let response = HTTPURLResponse(url: request.url!, statusCode: status, httpVersion: "HTTP/1.1", headerFields: nil)!
            return (body, response)
        case .failure(let error):
            throw error
        }
    }
}

final class QuizServiceTests: XCTestCase {
    private func body(code: Int, count: Int = 5) -> Data {
        let item = """
        {"category":"Science: Computers","type":"multiple","difficulty":"easy",
         "question":"What does &quot;RAM&quot; stand for?","correct_answer":"Random Access Memory",
         "incorrect_answers":["Read Access Memory","Run Any Module","Random Active Mode"]}
        """
        let results = Array(repeating: item, count: count).joined(separator: ",")
        return Data("{\"response_code\":\(code),\"results\":[\(results)]}".utf8)
    }

    private func expectError(_ expected: QuizServiceError, from client: StubHTTPClient, file: StaticString = #filePath, line: UInt = #line) async {
        do {
            _ = try await QuizService(client: client).fetchQuestions(categoryID: 18)
            XCTFail("Expected \(expected)", file: file, line: line)
        } catch let error as QuizServiceError {
            XCTAssertEqual(error, expected, file: file, line: line)
            XCTAssertFalse((error.errorDescription ?? "").isEmpty, file: file, line: line)
        } catch {
            XCTFail("Unexpected error \(error)", file: file, line: line)
        }
    }

    func testRequestURLAndTimeout() throws {
        let request = try QuizService(client: StubHTTPClient(.failure(URLError(.unknown)))).makeRequest(categoryID: 18)
        let components = URLComponents(url: request.url!, resolvingAgainstBaseURL: false)!
        XCTAssertEqual(components.scheme, "https")
        XCTAssertEqual(components.host, "opentdb.com")
        XCTAssertEqual(components.path, "/api.php")
        let query = Dictionary(uniqueKeysWithValues: (components.queryItems ?? []).map { ($0.name, $0.value ?? "") })
        XCTAssertEqual(query, ["amount": "5", "category": "18", "type": "multiple"])
        XCTAssertEqual(request.timeoutInterval, 15)
    }

    func testResponseCodeZeroReturnsPreparedQuestions() async throws {
        let client = StubHTTPClient(.response(status: 200, body: body(code: 0)))
        let questions = try await QuizService(client: client).fetchQuestions(categoryID: 18)
        XCTAssertEqual(questions.count, 5)
        XCTAssertEqual(questions[0].text, "What does \"RAM\" stand for?")
        XCTAssertEqual(questions[0].correctAnswer, "Random Access Memory")
        XCTAssertNotNil(client.lastRequest)
    }

    func testResponseCodeOneMapsToNoQuestions() async {
        await expectError(.noQuestions, from: StubHTTPClient(.response(status: 200, body: body(code: 1, count: 0))))
    }

    func testEmptyResultsMapToNoQuestions() async {
        await expectError(.noQuestions, from: StubHTTPClient(.response(status: 200, body: body(code: 0, count: 0))))
    }

    func testResponseCodeFiveMapsToRateLimited() async {
        await expectError(.rateLimited, from: StubHTTPClient(.response(status: 200, body: body(code: 5, count: 0))))
    }

    func testOtherResponseCodeMapsToApiError() async {
        await expectError(.apiError(code: 3), from: StubHTTPClient(.response(status: 200, body: body(code: 3, count: 0))))
    }

    func testHTTPErrorStatus() async {
        await expectError(.badStatus(503), from: StubHTTPClient(.response(status: 503, body: Data())))
    }

    func testMalformedJSONMapsToDecodingFailed() async {
        await expectError(.decodingFailed, from: StubHTTPClient(.response(status: 200, body: Data("[not json".utf8))))
        await expectError(.decodingFailed, from: StubHTTPClient(.response(status: 200, body: Data("[]".utf8))))
    }

    func testOfflineMapsToFriendlyError() async {
        await expectError(.offline, from: StubHTTPClient(.failure(URLError(.notConnectedToInternet))))
        await expectError(.offline, from: StubHTTPClient(.failure(URLError(.networkConnectionLost))))
    }

    func testTimeoutMapsToFriendlyError() async {
        await expectError(.timedOut, from: StubHTTPClient(.failure(URLError(.timedOut))))
    }

    func testCancelledRequestThrowsCancellationError() async {
        do {
            _ = try await QuizService(client: StubHTTPClient(.failure(URLError(.cancelled)))).fetchQuestions(categoryID: 9)
            XCTFail("Expected cancellation")
        } catch {
            XCTAssertTrue(error is CancellationError)
        }
    }

    func testFriendlyMessageHelper() {
        XCTAssertEqual(QuizServiceError.from(URLError(.notConnectedToInternet)), .offline)
        XCTAssertEqual(QuizServiceError.from(URLError(.timedOut)), .timedOut)
        XCTAssertEqual(QuizServiceError.from(URLError(.badURL)), .network)
        XCTAssertTrue(QuizServiceError.friendlyMessage(for: URLError(.notConnectedToInternet)).contains("offline"))
        XCTAssertEqual(QuizServiceError.friendlyMessage(for: QuizServiceError.rateLimited), QuizServiceError.rateLimited.errorDescription)
    }
}
