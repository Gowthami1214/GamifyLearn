import UIKit

/// Named asset keys plus helpers that restyle views that already exist in the storyboard.
enum Theme {
    enum ColorName {
        static let accent = "AccentColor"
        static let answerCorrect = "AnswerCorrect"
        static let answerIncorrect = "AnswerIncorrect"
        static let surfaceCard = "SurfaceCard"
        static let screenBackground = "ScreenBackground"
    }

    enum SymbolName {
        static let correct = "checkmark.circle.fill"
        static let incorrect = "xmark.circle.fill"
    }

    enum Feedback {
        case neutral
        case correct
        case incorrect
    }

    static let feedbackAnimationDuration: TimeInterval = 0.25

    /// Recolours an existing answer button. `.neutral` restores the storyboard appearance.
    static func applyFeedback(_ feedback: Feedback, to button: UIButton) {
        guard var configuration = button.configuration else { return }
        switch feedback {
        case .neutral:
            configuration.background.backgroundColor = UIColor(named: ColorName.surfaceCard)
            configuration.baseForegroundColor = .label
            configuration.image = nil
        case .correct:
            configuration.background.backgroundColor = UIColor(named: ColorName.answerCorrect)
            configuration.baseForegroundColor = .white
            configuration.image = UIImage(systemName: SymbolName.correct)
        case .incorrect:
            configuration.background.backgroundColor = UIColor(named: ColorName.answerIncorrect)
            configuration.baseForegroundColor = .white
            configuration.image = UIImage(systemName: SymbolName.incorrect)
        }
        configuration.imagePadding = 8
        button.configuration = configuration
    }

    /// Replaces the title text while keeping the font and attributes chosen in the storyboard.
    static func setTitle(_ title: String, on button: UIButton) {
        guard var configuration = button.configuration else { return }
        let attributes = configuration.attributedTitle?.runs.first?.attributes ?? AttributeContainer()
        configuration.attributedTitle = AttributedString(title, attributes: attributes)
        button.configuration = configuration
    }
}
