import XCTest
import UIKit
import GamifyLearnCore
@testable import GamifyLearn

private struct StubHTTPClient: HTTPClient {
    let body: Data

    func send(_ request: URLRequest) async throws -> (Data, HTTPURLResponse) {
        (body, HTTPURLResponse(url: request.url!, statusCode: 200, httpVersion: nil, headerFields: nil)!)
    }
}

@MainActor
final class StoryboardSceneTests: XCTestCase {
    private var storyboard: UIStoryboard {
        UIStoryboard(name: "Main", bundle: Bundle(for: DashboardViewController.self))
    }

    private func isolatedStore() -> GameStore {
        GameStore(defaults: UserDefaults(suiteName: "GamifyLearnTests.\(UUID().uuidString)")!)
    }

    private let triviaJSON = Data("""
    {"response_code":0,"results":[
    {"category":"Computers","type":"multiple","difficulty":"easy","question":"What does &quot;CPU&quot; stand for?",
     "correct_answer":"Central Processing Unit","incorrect_answers":["Computer Personal Unit","Central Process Unit","Core Power Unit"]}
    ]}
    """.utf8)

    func testInitialControllerIsNavigationControllerWithDashboardRoot() {
        let navigation = storyboard.instantiateInitialViewController() as? UINavigationController
        XCTAssertNotNil(navigation)
        XCTAssertTrue(navigation?.viewControllers.first is DashboardViewController)
    }

    func testDashboardOutletsAndPrototypeCellComeFromStoryboard() throws {
        let dashboard = try XCTUnwrap(storyboard.instantiateViewController(withIdentifier: "DashboardViewController") as? DashboardViewController)
        dashboard.gameStore = isolatedStore()
        dashboard.loadViewIfNeeded()

        XCTAssertEqual(dashboard.statsLabel.text, "Points: 0   Streak: 0")
        XCTAssertEqual(dashboard.levelLabel.text, "Level 1  |  0/100 XP")
        XCTAssertEqual(dashboard.badgesLabel.text, "Badges: 0/5")
        XCTAssertEqual(dashboard.xpProgressView.progress, 0)
        XCTAssertEqual(dashboard.topicsTableView.numberOfRows(inSection: 0), QuizTopic.all.count)

        let cell = try XCTUnwrap(dashboard.tableView(dashboard.topicsTableView, cellForRowAt: IndexPath(row: 1, section: 0)) as? TopicCell)
        XCTAssertEqual(cell.titleLabel.text, "Computers")
        XCTAssertEqual(cell.detailLabel.text, "Not attempted yet")
        XCTAssertNotNil(cell.iconView.image)
    }

    func testDashboardShowsSavedProgress() throws {
        let store = isolatedStore()
        store.save(GameState(points: 135, streak: 2, roundsCompleted: 3, topicsCompleted: [18], bestScores: [18: 4], badges: [.firstSteps, .century]))
        let dashboard = try XCTUnwrap(storyboard.instantiateViewController(withIdentifier: "DashboardViewController") as? DashboardViewController)
        dashboard.gameStore = store
        dashboard.loadViewIfNeeded()

        XCTAssertEqual(dashboard.statsLabel.text, "Points: 135   Streak: 2")
        XCTAssertEqual(dashboard.levelLabel.text, "Level 2  |  35/100 XP")
        XCTAssertEqual(dashboard.badgesLabel.text, "Badges: 2/5")
        let cell = try XCTUnwrap(dashboard.tableView(dashboard.topicsTableView, cellForRowAt: IndexPath(row: 1, section: 0)) as? TopicCell)
        XCTAssertEqual(cell.detailLabel.text, "Best: 4/5")
    }

    func testQuizSceneLoadsQuestionAndLocksAfterAnswer() async throws {
        let quiz = try XCTUnwrap(storyboard.instantiateViewController(withIdentifier: "QuizViewController") as? QuizViewController)
        quiz.quizService = QuizService(client: StubHTTPClient(body: triviaJSON))
        quiz.gameStore = isolatedStore()
        quiz.advanceDelayNanoseconds = 60_000_000_000
        quiz.loadViewIfNeeded()

        XCTAssertEqual(quiz.answerButtons.count, 4)
        XCTAssertEqual(quiz.answerButtons.map(\.tag), [0, 1, 2, 3])
        XCTAssertTrue(quiz.loadingIndicator.isAnimating)
        XCTAssertTrue(quiz.answersStackView.isHidden)

        for _ in 0..<50 where quiz.questions.isEmpty {
            try await Task.sleep(nanoseconds: 20_000_000)
        }
        let question = try XCTUnwrap(quiz.questions.first)
        XCTAssertFalse(quiz.loadingIndicator.isAnimating)
        XCTAssertFalse(quiz.answersStackView.isHidden)
        XCTAssertEqual(quiz.questionLabel.text, "What does \"CPU\" stand for?")
        XCTAssertEqual(quiz.questionNumberLabel.text, "Question 1 of 1")
        XCTAssertEqual(quiz.answersStackView.arrangedSubviews.count, 4, "Answers are never added or removed")

        let correctButton = quiz.answerButtons[question.correctIndex]
        quiz.answerTapped(correctButton)
        XCTAssertTrue(quiz.answerLocked)
        XCTAssertEqual(quiz.correctCount, 1)
        XCTAssertNotNil(correctButton.configuration?.image)
        XCTAssertTrue(correctButton.isEnabled, "Feedback must not disable (and dim) the button")

        quiz.answerTapped(correctButton)
        XCTAssertEqual(quiz.correctCount, 1, "A second tap is ignored while locked")
        XCTAssertFalse(quiz.hasSavedResult)
    }
}
