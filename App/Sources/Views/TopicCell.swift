import UIKit
import GamifyLearnCore

/// Prototype cell designed in `Main.storyboard` (reuse identifier `TopicCell`).
final class TopicCell: UITableViewCell {
    static let reuseIdentifier = "TopicCell"

    @IBOutlet weak var iconTile: CardView!
    @IBOutlet weak var iconView: UIImageView!
    @IBOutlet weak var titleLabel: UILabel!
    @IBOutlet weak var detailLabel: UILabel!

    func configure(with topic: QuizTopic, bestScore: Int?) {
        titleLabel.text = topic.title
        detailLabel.text = bestScore.map { "Best: \($0)/5" } ?? "Not attempted yet"
        iconView.image = UIImage(systemName: topic.symbolName)
        iconTile.backgroundColor = UIColor(named: topic.colorName)

        isAccessibilityElement = true
        accessibilityLabel = "\(topic.title), \(detailLabel.text ?? "")"
        accessibilityTraits = .button
    }
}
