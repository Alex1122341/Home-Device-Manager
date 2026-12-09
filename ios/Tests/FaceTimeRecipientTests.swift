import Foundation

@main
enum FaceTimeRecipientTests {
    static func main() {
        let valid: [(String, String)] = [
            (" +1 (306) 555-0100 ", "facetime:+13065550100"),
            ("+86\u{00A0}138 0013 8000", "facetime:+8613800138000"),
            ("family+support@example.com", "facetime:family+support@example.com"),
        ]
        for (input, expected) in valid {
            precondition(FaceTimeRecipient.url(for: input)?.absoluteString == expected, "Valid recipient changed")
        }

        let invalid = [
            "", "++13065550100", "13065550100#123", "13065550100;ext=9",
            "facetime://+13065550100", "family@example.com?call=other", "family@example.com/path",
            "family%3Fname@example.com", "family@-example.com", "1202555010112345",
            "family\n@example.com",
        ]
        for input in invalid {
            precondition(FaceTimeRecipient.url(for: input) == nil, "Invalid or ambiguous dialing input accepted")
        }
        print("FaceTime recipient validation passed")
    }
}
