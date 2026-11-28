import UIKit
import GamifyLearnCore

final class DashboardViewController: UIViewController {
    static let showQuizSegueIdentifier = "ShowQuizSegue"

    @IBOutlet weak var statsLabel: UILabel!
    @IBOutlet weak var levelLabel: UILabel!
    @IBOutlet weak var xpProgressView: UIProgressView!
    @IBOutlet weak var badgesLabel: UILabel!
    @IBOutlet weak var topicsTableView: UITableView!

    var gameStore = GameStore()
    let topics = QuizTopic.all

    private(set) var state = GameState()
    private var selectedTopic: QuizTopic?

    override func viewDidLoad() {
        super.viewDidLoad()
        refreshDashboard(animated: false)
    }

    override func viewWillAppear(_ animated: Bool) {
        super.viewWillAppear(animated)
        refreshDashboard(animated: animated)
    }

    func refreshDashboard(animated: Bool = false) {
        state = gameStore.load()
        statsLabel.text = "Points: \(state.points)   Streak: \(state.streak)"
        levelLabel.text = "Level \(state.level)  |  \(state.xpInLevel)/\(GamificationEngine.pointsPerLevel) XP"
        badgesLabel.text = "Badges: \(state.badges.count)/\(Badge.allCases.count)"

        let progress = Float(state.xpInLevel) / Float(GamificationEngine.pointsPerLevel)
        xpProgressView.setProgress(progress, animated: animated && !UIAccessibility.isReduceMotionEnabled)
        xpProgressView.accessibilityLabel = "Level \(state.level) progress"
        xpProgressView.accessibilityValue = "\(state.xpInLevel) of \(GamificationEngine.pointsPerLevel) XP"

        topicsTableView.reloadData()
    }

    override func prepare(for segue: UIStoryboardSegue, sender: Any?) {
        super.prepare(for: segue, sender: sender)
        guard segue.identifier == Self.showQuizSegueIdentifier,
              let quiz = segue.destination as? QuizViewController,
              let topic = selectedTopic else { return }
        quiz.categoryID = topic.categoryID
        quiz.topicTitle = topic.title
    }
}

extension DashboardViewController: UITableViewDataSource, UITableViewDelegate {
    func tableView(_ tableView: UITableView, numberOfRowsInSection section: Int) -> Int {
        topics.count
    }

    func tableView(_ tableView: UITableView, cellForRowAt indexPath: IndexPath) -> UITableViewCell {
        let cell = tableView.dequeueReusableCell(withIdentifier: TopicCell.reuseIdentifier, for: indexPath)
        let topic = topics[indexPath.row]
        (cell as? TopicCell)?.configure(with: topic, bestScore: state.bestScores[topic.categoryID])
        return cell
    }

    func tableView(_ tableView: UITableView, didSelectRowAt indexPath: IndexPath) {
        tableView.deselectRow(at: indexPath, animated: true)
        guard navigationController?.topViewController === self else { return }
        selectedTopic = topics[indexPath.row]
        performSegue(withIdentifier: Self.showQuizSegueIdentifier, sender: self)
    }
}
