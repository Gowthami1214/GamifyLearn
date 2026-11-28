import Foundation

/// A raw question as returned by the Open Trivia Database (text is HTML-entity encoded).
public struct Question: Codable, Equatable {
    public let category: String
    public let type: String
    public let difficulty: String
    public let question: String
    public let correctAnswer: String
    public let incorrectAnswers: [String]

    enum CodingKeys: String, CodingKey {
        case category, type, difficulty, question
        case correctAnswer = "correct_answer"
        case incorrectAnswers = "incorrect_answers"
    }

    public init(
        category: String,
        type: String,
        difficulty: String,
        question: String,
        correctAnswer: String,
        incorrectAnswers: [String]
    ) {
        self.category = category
        self.type = type
        self.difficulty = difficulty
        self.question = question
        self.correctAnswer = correctAnswer
        self.incorrectAnswers = incorrectAnswers
    }
}
