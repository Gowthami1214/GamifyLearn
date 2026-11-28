import XCTest
@testable import GamifyLearnCore

final class PreparedQuestionTests: XCTestCase {
    private let question = Question(
        category: "Science: Computers",
        type: "multiple",
        difficulty: "easy",
        question: "What does &quot;CPU&quot; stand for?",
        correctAnswer: "Central Processing Unit",
        incorrectAnswers: ["Computer Personal Unit", "Central Process &amp; Unit", "Core Power Unit"]
    )

    func testCorrectAnswerSurvivesShuffleManyTimes() {
        var positions = Set<Int>()
        for _ in 0..<500 {
            let prepared = PreparedQuestion(question: question)
            XCTAssertEqual(prepared.options.count, 4)
            XCTAssertEqual(prepared.options[prepared.correctIndex], "Central Processing Unit")
            XCTAssertEqual(prepared.correctAnswer, "Central Processing Unit")
            positions.insert(prepared.correctIndex)
        }
        XCTAssertGreaterThan(positions.count, 1, "Options should actually be shuffled")
    }

    func testTextAndOptionsAreDecoded() {
        let prepared = PreparedQuestion(question: question)
        XCTAssertEqual(prepared.text, "What does \"CPU\" stand for?")
        XCTAssertTrue(prepared.options.contains("Central Process & Unit"))
        XCTAssertEqual(Set(prepared.options).count, 4)
    }

    func testCorrectAnswerWithEntityIsFoundAfterDecoding() {
        let encoded = Question(category: "", type: "multiple", difficulty: "easy", question: "Q",
                               correctAnswer: "Rock &amp; Roll", incorrectAnswers: ["A", "B", "C"])
        for _ in 0..<100 {
            let prepared = PreparedQuestion(question: encoded)
            XCTAssertEqual(prepared.options[prepared.correctIndex], "Rock & Roll")
        }
    }
}
