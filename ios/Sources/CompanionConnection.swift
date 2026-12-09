import Foundation
import Security
import SwiftUI

private struct PairingRecord: Codable {
    let id: UUID
    let label: String
    let pairedAt: String
}

private struct PairingResponse: Decodable {
    let id: UUID
    let label: String
    let pairedAt: String
    let token: String

    var record: PairingRecord {
        PairingRecord(id: id, label: label, pairedAt: pairedAt)
    }
}

private struct SavedPairing: Codable {
    let origin: URL
    let record: PairingRecord
    let token: String
}

private enum PairingError: LocalizedError {
    case invalidAddress
    case invalidCode
    case rejectedCode
    case revokedPairing
    case invalidResponse
    case keychain(OSStatus)

    var errorDescription: String? {
        switch self {
        case .invalidAddress: return "Enter the HTTPS address of your HDM server."
        case .invalidCode: return "Enter the 20-character pairing code from your HDM server."
        case .rejectedCode: return "The pairing code has expired or was already used. Get a new code from your HDM server."
        case .revokedPairing: return "The server revoked this pairing. Enter a new code to pair again."
        case .invalidResponse: return "The HDM server did not respond as expected."
        case .keychain: return "The iPhone could not access the saved pairing in Keychain."
        }
    }
}

private final class RejectRedirects: NSObject, URLSessionTaskDelegate {
    func urlSession(
        _ session: URLSession,
        task: URLSessionTask,
        willPerformHTTPRedirection response: HTTPURLResponse,
        newRequest request: URLRequest,
        completionHandler: @escaping (URLRequest?) -> Void
    ) {
        completionHandler(nil)
    }
}

private enum CompanionAPI {
    private struct Rejection: Decodable {
        let reason: String
    }

    static let session: URLSession = {
        let configuration = URLSessionConfiguration.ephemeral
        configuration.httpShouldSetCookies = false
        configuration.urlCredentialStorage = nil
        configuration.requestCachePolicy = .reloadIgnoringLocalCacheData
        configuration.timeoutIntervalForRequest = 12
        configuration.timeoutIntervalForResource = 20
        return URLSession(configuration: configuration, delegate: RejectRedirects(), delegateQueue: nil)
    }()

    static func origin(from input: String) throws -> URL {
        let input = input.trimmingCharacters(in: .whitespacesAndNewlines)
        guard let parts = URLComponents(string: input),
              parts.scheme?.lowercased() == "https",
              let host = parts.host, !host.isEmpty,
              parts.user == nil, parts.password == nil,
              parts.query == nil, parts.fragment == nil,
              parts.path.isEmpty || parts.path == "/",
              let url = parts.url else {
            throw PairingError.invalidAddress
        }
        return url
    }

    static func pair(origin: URL, code: String) async throws -> SavedPairing {
        let code = code.trimmingCharacters(in: .whitespacesAndNewlines).lowercased()
        guard code.utf8.count == 20, code.utf8.allSatisfy({ (48...57).contains($0) || (97...102).contains($0) }) else {
            throw PairingError.invalidCode
        }
        var request = URLRequest(url: endpoint(origin))
        request.httpMethod = "POST"
        request.setValue("application/json", forHTTPHeaderField: "Content-Type")
        request.httpBody = try JSONEncoder().encode(["code": code])
        let data = try await send(request, expect: 201)
        let response = try JSONDecoder().decode(PairingResponse.self, from: data)
        return SavedPairing(origin: origin, record: response.record, token: response.token)
    }

    static func verify(_ pairing: SavedPairing) async throws {
        let data = try await send(authorize(pairing, method: "GET"), expect: 200)
        let record = try JSONDecoder().decode(PairingRecord.self, from: data)
        guard record.id == pairing.record.id else { throw PairingError.invalidResponse }
    }

    static func revoke(_ pairing: SavedPairing) async throws {
        _ = try await send(authorize(pairing, method: "DELETE"), expect: 204)
    }

    private static func endpoint(_ origin: URL) -> URL {
        origin.appendingPathComponent("v1").appendingPathComponent("pairing")
    }

    private static func authorize(_ pairing: SavedPairing, method: String) -> URLRequest {
        var request = URLRequest(url: endpoint(pairing.origin))
        request.httpMethod = method
        request.setValue("Bearer \(pairing.token)", forHTTPHeaderField: "Authorization")
        return request
    }

    private static func send(_ request: URLRequest, expect: Int) async throws -> Data {
        let (data, response) = try await session.data(for: request)
        guard let response = response as? HTTPURLResponse else { throw PairingError.invalidResponse }
        if response.statusCode == 401, let rejection = try? JSONDecoder().decode(Rejection.self, from: data) {
            if rejection.reason == "invalid_code", expect == 201 { throw PairingError.rejectedCode }
            if rejection.reason == "invalid_pairing", expect != 201 { throw PairingError.revokedPairing }
        }
        guard response.statusCode == expect else { throw PairingError.invalidResponse }
        return data
    }
}

private enum PairingKeychain {
    static let item: [String: Any] = [
        kSecClass as String: kSecClassGenericPassword,
        kSecAttrService as String: "org.hdmproject.companion.pairing",
        kSecAttrAccount as String: "current",
    ]

    static func read() throws -> SavedPairing? {
        var query = item
        query[kSecReturnData as String] = true
        var result: CFTypeRef?
        let status = SecItemCopyMatching(query as CFDictionary, &result)
        if status == errSecItemNotFound { return nil }
        guard status == errSecSuccess, let data = result as? Data else { throw PairingError.keychain(status) }
        return try JSONDecoder().decode(SavedPairing.self, from: data)
    }

    static func save(_ pairing: SavedPairing) throws {
        let data = try JSONEncoder().encode(pairing)
        let attributes = [kSecValueData as String: data]
        let status = SecItemUpdate(item as CFDictionary, attributes as CFDictionary)
        if status == errSecSuccess { return }
        guard status == errSecItemNotFound else { throw PairingError.keychain(status) }
        var newItem = item
        newItem[kSecValueData as String] = data
        newItem[kSecAttrAccessible as String] = kSecAttrAccessibleWhenUnlockedThisDeviceOnly
        let addStatus = SecItemAdd(newItem as CFDictionary, nil)
        guard addStatus == errSecSuccess else { throw PairingError.keychain(addStatus) }
    }

    static func clear() throws {
        let status = SecItemDelete(item as CFDictionary)
        guard status == errSecSuccess || status == errSecItemNotFound else { throw PairingError.keychain(status) }
    }
}

@MainActor
struct CompanionPairingSection: View {
    @State private var pairing: SavedPairing?
    @State private var address = ""
    @State private var code = ""
    @State private var loaded = false
    @State private var busy = false
    @State private var verified = false
    @State private var confirmDisconnect = false
    @State private var feedback: String?

    var body: some View {
        Section("HDM server") {
            if !loaded {
                Button("Load saved pairing", action: loadPairing)
            } else if let pairing {
                LabeledContent("Device", value: pairing.record.label)
                LabeledContent("Server", value: pairing.origin.host ?? "")
                LabeledContent("Connection", value: verified ? "Verified" : "Paired")
                Button("Check connection") { run { try await check(pairing) } }
                Button("Disconnect", role: .destructive) { confirmDisconnect = true }
                    .confirmationDialog("Revoke this device’s pairing?", isPresented: $confirmDisconnect) {
                        Button("Disconnect", role: .destructive) { run { try await disconnect(pairing) } }
                        Button("Forget on this iPhone", role: .destructive) {
                            run {
                                try forget()
                                feedback = "Pairing removed from this iPhone. Revoke its credential on the HDM server."
                            }
                        }
                    } message: {
                        Text("If the server is offline, you can forget the pairing here and revoke its credential on the server separately.")
                    }
            } else {
                TextField("Server HTTPS address", text: $address)
                    .keyboardType(.URL)
                    .textInputAutocapitalization(.never)
                    .autocorrectionDisabled()
                SecureField("Pairing code", text: $code)
                    .textInputAutocapitalization(.never)
                    .autocorrectionDisabled()
                Button("Pair with HDM") { run { try await pair() } }
                    .disabled(address.isEmpty || code.isEmpty)
                Text("Enter the address and one-time code provided by the person who runs your HDM server.")
                    .font(.footnote)
                    .foregroundStyle(.secondary)
            }
            if busy { ProgressView() }
            if let feedback {
                Text(feedback)
                    .font(.footnote)
                    .foregroundStyle(.secondary)
            }
        }
        .disabled(busy)
        .onAppear { if !loaded { loadPairing() } }
    }

    private func loadPairing() {
        do {
            pairing = try PairingKeychain.read()
            address = pairing?.origin.absoluteString ?? ""
            loaded = true
            feedback = nil
        } catch {
            feedback = error.localizedDescription
        }
    }

    private func pair() async throws {
        let origin = try CompanionAPI.origin(from: address)
        let newPairing = try await CompanionAPI.pair(origin: origin, code: code)
        code = ""
        do {
            try PairingKeychain.save(newPairing)
        } catch {
            try? await CompanionAPI.revoke(newPairing)
            throw error
        }
        pairing = newPairing
        verified = true
    }

    private func check(_ pairing: SavedPairing) async throws {
        verified = false
        do {
            try await CompanionAPI.verify(pairing)
            verified = true
        } catch PairingError.revokedPairing {
            try forget()
            feedback = PairingError.revokedPairing.errorDescription
        }
    }

    private func disconnect(_ pairing: SavedPairing) async throws {
        do {
            try await CompanionAPI.revoke(pairing)
        } catch PairingError.revokedPairing {
            // The server has already removed the credential.
        }
        try forget()
        feedback = "Device disconnected."
    }

    private func forget() throws {
        try PairingKeychain.clear()
        pairing = nil
        verified = false
    }

    private func run(_ action: @escaping @MainActor () async throws -> Void) {
        busy = true
        feedback = nil
        Task {
            defer { busy = false }
            do {
                try await action()
            } catch {
                feedback = error.localizedDescription
            }
        }
    }
}
