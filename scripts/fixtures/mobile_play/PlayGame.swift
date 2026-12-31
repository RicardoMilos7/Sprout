import XCTest

/// Uses an exported game the way a person would and takes a picture after each
/// step. play_mobile_game.py gives the app and the places, and judges the pictures.
final class PlayGame: XCTestCase {
    func testPlay() throws {
        let given = ProcessInfo.processInfo.environment
        let app = XCUIApplication(bundleIdentifier: try XCTUnwrap(given["GAME_ID"]))
        let folder = URL(fileURLWithPath: try XCTUnwrap(given["GAME_PICTURES"]))
        // "x,y,seconds;x,y,seconds" with x and y as parts of the screen.
        let holds = try XCTUnwrap(given["GAME_HOLDS"]).split(separator: ";").map { hold in
            hold.split(separator: ",").compactMap { Double($0) }
        }
        let picture = { (name: String) throws in
            try XCUIScreen.main.screenshot().pngRepresentation.write(to: folder.appendingPathComponent("\(name).png"))
        }
        XCUIDevice.shared.orientation = .portrait
        app.launch()
        XCTAssertTrue(app.wait(for: .runningForeground, timeout: 60))
        // This is a new round, not the process Python used for coordinates.
        // Do not wait for an auto-playing game to run to completion.
        Thread.sleep(forTimeInterval: 0.2)
        try picture("start")
        for hold in holds {
            XCTAssertEqual(hold.count, 3)
            app.coordinate(withNormalizedOffset: CGVector(dx: hold[0], dy: hold[1])).press(forDuration: hold[2])
        }
        Thread.sleep(forTimeInterval: 0.25)
        try picture("held")
        XCUIDevice.shared.orientation = .landscapeLeft
        sleep(6)
        try picture("landscape")
        XCUIDevice.shared.orientation = .portrait
        sleep(5)
        try picture("portrait")
        XCUIDevice.shared.press(.home)
        sleep(5)
        try picture("home")
        app.activate()
        XCTAssertTrue(app.wait(for: .runningForeground, timeout: 60))
        sleep(4)
        try picture("resumed")
        app.terminate()
        XCTAssertTrue(app.wait(for: .notRunning, timeout: 30))
        app.launch()
        sleep(4)
        try picture("relaunched")
    }
}
