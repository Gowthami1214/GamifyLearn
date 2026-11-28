import Foundation

public struct QuizResult: Codable, Equatable {
    public let categoryID: Int
    public let correct: Int
    public let total: Int

    public init(categoryID: Int, correct: Int, total: Int) {
        self.categoryID = categoryID
        self.correct = correct
        self.total = total
    }

    public var isPerfect: Bool { total > 0 && correct == total }
}
