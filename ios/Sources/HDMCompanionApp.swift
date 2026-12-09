import SwiftUI
import UIKit

@main
struct HDMCompanionApp: App {
    var body: some Scene {
        WindowGroup {
            ContentView()
        }
    }
}

struct DeviceSnapshot {
    let deviceType: String
    let systemName: String
    let systemVersion: String
    let battery: Int?

    @MainActor
    static func read() -> DeviceSnapshot {
        let device = UIDevice.current
        device.isBatteryMonitoringEnabled = true
        let level = device.batteryLevel
        let percentage = level >= 0 && level <= 1 ? Int((level * 100).rounded()) : nil
        return DeviceSnapshot(
            deviceType: device.model,
            systemName: device.systemName,
            systemVersion: device.systemVersion,
            battery: percentage
        )
    }

    var batteryText: String {
        battery.map { "\($0)%" } ?? "Unavailable"
    }

    var report: String {
        """
        HDM Companion — owner-approved device report
        Device type: \(deviceType)
        OS: \(systemName) \(systemVersion)
        Battery: \(batteryText)
        Connection: local only; no MDM enrollment verified.
        """
    }
}

@MainActor
struct ContentView: View {
    @State private var snapshot: DeviceSnapshot?

    var body: some View {
        NavigationStack {
            Form {
                Section("Device status") {
                    if let snapshot {
                        LabeledContent("Device type", value: snapshot.deviceType)
                        LabeledContent("System", value: "\(snapshot.systemName) \(snapshot.systemVersion)")
                        LabeledContent("Battery", value: snapshot.batteryText)
                        Button("Refresh device status") {
                            self.snapshot = DeviceSnapshot.read()
                        }
                        ShareLink(item: snapshot.report) {
                            Label("Review and share report", systemImage: "square.and.arrow.up")
                        }
                    } else {
                        Button("Read device status") {
                            snapshot = DeviceSnapshot.read()
                        }
                    }
                }

                Section("Management connection") {
                    Label("Local only", systemImage: "iphone")
                    LabeledContent("HDM server", value: "Not paired")
                    LabeledContent("Remote tasks", value: "Not connected")
                    Text("A future authenticated pairing flow will let you review requests from your HDM server. This version does not contact a server.")
                        .font(.footnote)
                        .foregroundStyle(.secondary)
                }

                Section("Remote support") {
                    Text("For screen assistance, use Apple's consent-based FaceTime remote control on supported devices. You decide when to allow or stop a session.")
                    Link("Apple remote support instructions", destination: URL(string: "https://support.apple.com/guide/iphone/request-give-remote-control-a-facetime-call-iph5d70f34a3/ios")!)
                }

                Section("Privacy and permissions") {
                    Text("This version reads only the device type, system version and battery level. A report leaves the app only through the share sheet you choose to use.")
                    Text("No background monitoring, location, photos, contacts, device identifiers, app installation or system-wide input control.")
                        .font(.footnote)
                        .foregroundStyle(.secondary)
                }
            }
            .navigationTitle("HDM Companion")
            .onAppear { snapshot = DeviceSnapshot.read() }
            .onDisappear { UIDevice.current.isBatteryMonitoringEnabled = false }
        }
    }
}
