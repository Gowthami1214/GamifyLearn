import UIKit
import GamifyLearnCore

@MainActor
final class QuizViewController: UIViewController {
    @IBOutlet weak var questionNumberLabel: UILabel!
    @IBOutlet weak var questionProgressView: UIProgressView!
    @IBOutlet weak var questionLabel: UILabel!
    @IBOutlet weak var answersStackView: UIStackView!
    @IBOutlet weak var loadingIndicator: UIActivityIndicatorView!
    @IBOutlet var answerButtons: [UIButton]!

    var categoryID = QuizTopic.all[0].categoryID
    var topicTitle = ""
    var quizService = QuizService()
    var gameStore = GameStore()
    var advanceDelayNanoseconds: UInt64 = 1_000_000_000

    private(set) var questions: [PreparedQuestion] = []
    private(set) var currentIndex = 0
    private(set) var correctCount = 0
    private(set) var answerLocked = true
    private(set) var hasSavedResult = false
    private var loadTask: Task<Void, Never>?
    private var advanceTask: Task<Void, Never>?
    private let feedbackGenerator = UINotificationFeedbackGenerator()

    override func viewDidLoad() {
        super.viewDidLoad()
        if !topicTitle.isEmpty { title = topicTitle }
        answerButtons = answerButtons.sorted { $0.tag < $1.tag }
        loadQuestions()
    }

    override func viewWillDisappear(_ animated: Bool) {
        super.viewWillDisappear(animated)
        if isMovingFromParent { cancelPendingWork() }
    }

    // MARK: Loading

    func loadQuestions() {
        cancelPendingWork()
        setLoading(true)
        let service = quizService
        let categoryID = categoryID
        loadTask = Task { [weak self] in
            do {
                let questions = try await service.fetchQuestions(categoryID: categoryID)
                guard !Task.isCancelled else { return }
                self?.startRound(with: questions)
            } catch is CancellationError {
                return
            } catch {
                guard !Task.isCancelled else { return }
                self?.showLoadingError(error)
            }
        }
    }

    private func cancelPendingWork() {
        loadTask?.cancel()
        advanceTask?.cancel()
        loadTask = nil
        advanceTask = nil
    }

    private func setLoading(_ loading: Bool) {
        answerLocked = true
        setRoundContentHidden(true)
        if loading {
            questionNumberLabel.text = "Loading questions…"
            loadingIndicator.startAnimating()
            UIAccessibility.post(notification: .announcement, argument: "Loading questions")
        } else {
            loadingIndicator.stopAnimating()
        }
    }

    private func setRoundContentHidden(_ hidden: Bool) {
        answersStackView.isHidden = hidden
        questionLabel.isHidden = hidden
        questionProgressView.isHidden = hidden
    }

    private func showLoadingError(_ error: Error) {
        setLoading(false)
        questionNumberLabel.text = "Couldn't load questions"
        let alert = UIAlertController(
            title: "Couldn't Load Quiz",
            message: QuizServiceError.friendlyMessage(for: error),
            preferredStyle: .alert
        )
        alert.addAction(UIAlertAction(title: "Back", style: .cancel) { [weak self] _ in
            self?.navigationController?.popViewController(animated: true)
        })
        alert.addAction(UIAlertAction(title: "Try Again", style: .default) { [weak self] _ in
            self?.loadQuestions()
        })
        present(alert, animated: true)
    }

    // MARK: Round

    private func startRound(with questions: [PreparedQuestion]) {
        self.questions = questions
        currentIndex = 0
        correctCount = 0
        hasSavedResult = false
        setLoading(false)
        setRoundContentHidden(false)
        showQuestion(at: 0)
    }

    private func showQuestion(at index: Int) {
        let question = questions[index]
        questionNumberLabel.text = "Question \(index + 1) of \(questions.count)"
        questionProgressView.setProgress(
            Float(index + 1) / Float(questions.count),
            animated: index > 0 && !UIAccessibility.isReduceMotionEnabled
        )
        questionLabel.text = question.text

        for (position, button) in answerButtons.enumerated() {
            let option = position < question.options.count ? question.options[position] : ""
            button.isHidden = option.isEmpty
            Theme.setTitle(option, on: button)
            Theme.applyFeedback(.neutral, to: button)
            button.accessibilityLabel = "Answer \(position + 1) of \(answerButtons.count): \(option)"
        }
        answerLocked = false
        feedbackGenerator.prepare()
        UIAccessibility.post(notification: .screenChanged, argument: questionLabel)
    }

    @IBAction func answerTapped(_ sender: UIButton) {
        guard !answerLocked, questions.indices.contains(currentIndex) else { return }
        let question = questions[currentIndex]
        let selectedIndex = sender.tag
        guard question.options.indices.contains(selectedIndex) else { return }
        answerLocked = true

        let isCorrect = selectedIndex == question.correctIndex
        if isCorrect { correctCount += 1 }

        let correctButton = answerButtons[question.correctIndex]
        animateFeedback {
            Theme.applyFeedback(.correct, to: correctButton)
            if !isCorrect { Theme.applyFeedback(.incorrect, to: sender) }
        }
        correctButton.accessibilityLabel = "Answer \(question.correctIndex + 1) of \(answerButtons.count): \(question.correctAnswer), correct answer"

        feedbackGenerator.notificationOccurred(isCorrect ? .success : .error)
        UIAccessibility.post(notification: .announcement, argument: isCorrect ? "Correct" : "Incorrect")
        scheduleAdvance()
    }

    private func animateFeedback(_ changes: @escaping () -> Void) {
        guard !UIAccessibility.isReduceMotionEnabled else { return changes() }
        UIView.transition(
            with: answersStackView,
            duration: Theme.feedbackAnimationDuration,
            options: [.transitionCrossDissolve, .allowUserInteraction],
            animations: changes
        )
    }

    private func scheduleAdvance() {
        advanceTask?.cancel()
        let delay = advanceDelayNanoseconds
        advanceTask = Task { [weak self] in
            try? await Task.sleep(nanoseconds: delay)
            guard !Task.isCancelled else { return }
            self?.advance()
        }
    }

    private func advance() {
        currentIndex += 1
        if currentIndex < questions.count {
            showQuestion(at: currentIndex)
        } else {
            finishRound()
        }
    }

    private func finishRound() {
        guard !hasSavedResult else { return }
        hasSavedResult = true

        let result = QuizResult(categoryID: categoryID, correct: correctCount, total: questions.count)
        let update = GamificationEngine.apply(result, to: gameStore.load())
        gameStore.save(update.state)

        var lines = [
            "Score: \(result.correct)/\(result.total)",
            "Points earned: +\(update.pointsEarned)",
            "Total points: \(update.state.points)",
            "Streak: \(update.state.streak) day\(update.state.streak == 1 ? "" : "s")"
        ]
        if !update.newBadges.isEmpty {
            lines.append("New badges: " + update.newBadges.map(\.title).joined(separator: ", "))
        }

        let alert = UIAlertController(title: "Quiz Complete!", message: lines.joined(separator: "\n"), preferredStyle: .alert)
        alert.addAction(UIAlertAction(title: "Back to Dashboard", style: .default) { [weak self] _ in
            self?.navigationController?.popViewController(animated: true)
        })
        present(alert, animated: true)
    }
}
