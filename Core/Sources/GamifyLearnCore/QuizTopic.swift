import Foundation

/// A quiz topic backed by an Open Trivia Database category.
public struct QuizTopic: Codable, Equatable, Hashable {
    public let title: String
    public let categoryID: Int
    public let symbolName: String
    /// Name of the colour asset used for the topic tile in the app.
    public let colorName: String

    public init(title: String, categoryID: Int, symbolName: String, colorName: String) {
        self.title = title
        self.categoryID = categoryID
        self.symbolName = symbolName
        self.colorName = colorName
    }

    public static let all: [QuizTopic] = [
        QuizTopic(title: "General Knowledge", categoryID: 9, symbolName: "globe", colorName: "TopicBlue"),
        QuizTopic(title: "Computers", categoryID: 18, symbolName: "laptopcomputer", colorName: "TopicPurple"),
        QuizTopic(title: "Science & Nature", categoryID: 17, symbolName: "atom", colorName: "TopicGreen"),
        QuizTopic(title: "History", categoryID: 23, symbolName: "clock", colorName: "TopicOrange"),
        QuizTopic(title: "Sports", categoryID: 21, symbolName: "sportscourt", colorName: "TopicRed")
    ]

    public static var allCategoryIDs: Set<Int> { Set(all.map(\.categoryID)) }
}
