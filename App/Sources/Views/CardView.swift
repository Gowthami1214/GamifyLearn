import UIKit

/// Rounded, optionally bordered and shadowed container. All values are set in the
/// storyboard's attributes inspector through `@IBInspectable` properties.
@IBDesignable
final class CardView: UIView {
    @IBInspectable var cornerRadius: CGFloat = 0 {
        didSet {
            layer.cornerRadius = cornerRadius
            layer.cornerCurve = .continuous
        }
    }

    @IBInspectable var borderWidth: CGFloat = 0 {
        didSet { layer.borderWidth = borderWidth }
    }

    @IBInspectable var borderColor: UIColor? {
        didSet { updateBorderColor() }
    }

    @IBInspectable var shadowOpacity: Float = 0 {
        didSet { layer.shadowOpacity = shadowOpacity }
    }

    @IBInspectable var shadowRadius: CGFloat = 0 {
        didSet { layer.shadowRadius = shadowRadius }
    }

    @IBInspectable var shadowOffsetY: CGFloat = 0 {
        didSet { layer.shadowOffset = CGSize(width: 0, height: shadowOffsetY) }
    }

    override func traitCollectionDidChange(_ previousTraitCollection: UITraitCollection?) {
        super.traitCollectionDidChange(previousTraitCollection)
        if traitCollection.hasDifferentColorAppearance(comparedTo: previousTraitCollection) {
            updateBorderColor()
        }
    }

    private func updateBorderColor() {
        layer.borderColor = borderColor?.resolvedColor(with: traitCollection).cgColor
    }
}
