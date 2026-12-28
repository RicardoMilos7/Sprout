import XCTest

/// Uses the installed probe the way a person would. drive.py watches the screen
/// and the probe's own report meanwhile, so nothing is judged here.
final class ProbeTouch: XCTestCase {
    func testUse() {
        let app = XCUIApplication(bundleIdentifier: "org.sprout.spike")
        let middle = { app.coordinate(withNormalizedOffset: CGVector(dx: 0.5, dy: 0.5)) }
        app.activate()
        XCTAssertTrue(app.wait(for: .runningForeground, timeout: 60))
        sleep(4)
        middle().press(forDuration: 8)
        sleep(4)
        XCUIDevice.shared.orientation = .landscapeLeft
        sleep(8)
        XCUIDevice.shared.orientation = .portrait
        sleep(5)
        XCUIDevice.shared.press(.home)
        sleep(5)
        app.activate()
        XCTAssertTrue(app.wait(for: .runningForeground, timeout: 60))
        sleep(6)
        middle().press(forDuration: 8)
        sleep(4)
    }
}
