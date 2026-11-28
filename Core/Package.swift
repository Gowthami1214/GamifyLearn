// swift-tools-version:5.9
import PackageDescription

let package = Package(
    name: "GamifyLearnCore",
    platforms: [.iOS(.v15), .macOS(.v12)],
    products: [
        .library(name: "GamifyLearnCore", targets: ["GamifyLearnCore"])
    ],
    targets: [
        .target(name: "GamifyLearnCore", path: "Sources/GamifyLearnCore"),
        .testTarget(
            name: "GamifyLearnCoreTests",
            dependencies: ["GamifyLearnCore"],
            path: "Tests/GamifyLearnCoreTests"
        )
    ],
    swiftLanguageVersions: [.v5]
)
