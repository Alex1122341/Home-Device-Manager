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
        Source: the device’s local status.
        """
    }
}

@MainActor
struct ContentView: View {
    @State private var snapshot: DeviceSnapshot?

    var body: some View {
        NavigationStack {
            Form {
                Section {
                    NavigationLink {
                        FaceTimeHelpView()
                    } label: {
                        Label("FaceTime 家庭协助", systemImage: "video")
                    }
                }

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

                CompanionPairingSection()

                Section("Privacy and permissions") {
                    Text("You decide when to pair, check the connection, or share a device report. Pairing does not send your battery level, system version, or a hardware identifier.")
                    Text("The contact picker shares only the phone number or email you select for FaceTime. HDM keeps that selection on this screen and does not send it to the server.")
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
