import Foundation

enum FaceTimeRecipient {
    static func url(for input: String) -> URL? {
        let value = input.trimmingCharacters(in: .whitespacesAndNewlines)
        guard !value.isEmpty, value.utf8.count <= 254 else { return nil }

        if value.contains("@") {
            // Limit the address to characters that remain literal in a FaceTime URL.
            let domainLabel = #"[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?"#
            let email = #"^[A-Za-z0-9][A-Za-z0-9._+-]{0,63}@"# + domainLabel + #"(?:\."# + domainLabel + #")+$"#
            guard value.range(of: email, options: .regularExpression) == value.startIndex..<value.endIndex else {
                return nil
            }
            return URL(string: "facetime:\(value)")
        }

        let separators = CharacterSet.whitespaces.union(CharacterSet(charactersIn: "().-"))
        let dialString = value.unicodeScalars.filter { !separators.contains($0) }
        let number = String(String.UnicodeScalarView(dialString))
        guard number.range(of: #"^\+?[0-9]{3,15}$"#, options: .regularExpression) == number.startIndex..<number.endIndex else {
            return nil
        }
        return URL(string: "facetime:\(number)")
    }
}
