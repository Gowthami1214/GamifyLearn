import Foundation

/// A question ready for display: decoded text, options shuffled once, and the index of the correct option.
public struct PreparedQuestion: Equatable {
    public let text: String
    public let options: [String]
    public let correctIndex: Int

    public init(text: String, options: [String], correctIndex: Int) {
        self.text = text
        self.options = options
        self.correctIndex = correctIndex
    }

    public init(question: Question) {
        var generator = SystemRandomNumberGenerator()
        self.init(question: question, using: &generator)
    }

    public init<G: RandomNumberGenerator>(question: Question, using generator: inout G) {
        let correct = HTMLEntityDecoder.decode(question.correctAnswer)
        let options = ([correct] + question.incorrectAnswers.map(HTMLEntityDecoder.decode))
            .shuffled(using: &generator)
        self.text = HTMLEntityDecoder.decode(question.question)
        self.options = options
        self.correctIndex = options.firstIndex(of: correct) ?? 0
    }

    public var correctAnswer: String { options[correctIndex] }
}
