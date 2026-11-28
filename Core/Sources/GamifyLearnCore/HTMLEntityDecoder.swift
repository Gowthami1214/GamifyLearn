import Foundation

/// Pure-Swift decoder for the HTML entities used by the Open Trivia Database.
public enum HTMLEntityDecoder {
    static let maxEntityLength = 12

    static let namedEntities: [String: String] = [
        "quot": "\"", "amp": "&", "lt": "<", "gt": ">", "apos": "'", "nbsp": "\u{00A0}",
        "lsquo": "\u{2018}", "rsquo": "\u{2019}", "ldquo": "\u{201C}", "rdquo": "\u{201D}",
        "sbquo": "\u{201A}", "bdquo": "\u{201E}", "laquo": "\u{00AB}", "raquo": "\u{00BB}",
        "ndash": "\u{2013}", "mdash": "\u{2014}", "hellip": "\u{2026}", "bull": "\u{2022}",
        "prime": "\u{2032}", "Prime": "\u{2033}", "deg": "\u{00B0}", "plusmn": "\u{00B1}",
        "times": "\u{00D7}", "divide": "\u{00F7}", "micro": "\u{00B5}", "middot": "\u{00B7}",
        "copy": "\u{00A9}", "reg": "\u{00AE}", "trade": "\u{2122}", "sect": "\u{00A7}",
        "para": "\u{00B6}", "euro": "\u{20AC}", "pound": "\u{00A3}", "yen": "\u{00A5}",
        "cent": "\u{00A2}", "iexcl": "\u{00A1}", "iquest": "\u{00BF}", "shy": "\u{00AD}",
        "sup2": "\u{00B2}", "sup3": "\u{00B3}", "frac12": "\u{00BD}", "frac14": "\u{00BC}",
        "frac34": "\u{00BE}", "pi": "\u{03C0}", "Pi": "\u{03A0}", "alpha": "\u{03B1}",
        "beta": "\u{03B2}", "gamma": "\u{03B3}", "delta": "\u{03B4}", "Delta": "\u{0394}",
        "Omega": "\u{03A9}", "omega": "\u{03C9}", "sigma": "\u{03C3}", "Sigma": "\u{03A3}",
        "lambda": "\u{03BB}", "mu": "\u{03BC}", "theta": "\u{03B8}", "infin": "\u{221E}",
        "Agrave": "\u{00C0}", "Aacute": "\u{00C1}", "Acirc": "\u{00C2}", "Atilde": "\u{00C3}",
        "Auml": "\u{00C4}", "Aring": "\u{00C5}", "AElig": "\u{00C6}", "Ccedil": "\u{00C7}",
        "Egrave": "\u{00C8}", "Eacute": "\u{00C9}", "Ecirc": "\u{00CA}", "Euml": "\u{00CB}",
        "Igrave": "\u{00CC}", "Iacute": "\u{00CD}", "Icirc": "\u{00CE}", "Iuml": "\u{00CF}",
        "Ntilde": "\u{00D1}", "Ograve": "\u{00D2}", "Oacute": "\u{00D3}", "Ocirc": "\u{00D4}",
        "Otilde": "\u{00D5}", "Ouml": "\u{00D6}", "Oslash": "\u{00D8}", "Ugrave": "\u{00D9}",
        "Uacute": "\u{00DA}", "Ucirc": "\u{00DB}", "Uuml": "\u{00DC}", "Yacute": "\u{00DD}",
        "szlig": "\u{00DF}", "agrave": "\u{00E0}", "aacute": "\u{00E1}", "acirc": "\u{00E2}",
        "atilde": "\u{00E3}", "auml": "\u{00E4}", "aring": "\u{00E5}", "aelig": "\u{00E6}",
        "ccedil": "\u{00E7}", "egrave": "\u{00E8}", "eacute": "\u{00E9}", "ecirc": "\u{00EA}",
        "euml": "\u{00EB}", "igrave": "\u{00EC}", "iacute": "\u{00ED}", "icirc": "\u{00EE}",
        "iuml": "\u{00EF}", "ntilde": "\u{00F1}", "ograve": "\u{00F2}", "oacute": "\u{00F3}",
        "ocirc": "\u{00F4}", "otilde": "\u{00F5}", "ouml": "\u{00F6}", "oslash": "\u{00F8}",
        "ugrave": "\u{00F9}", "uacute": "\u{00FA}", "ucirc": "\u{00FB}", "uuml": "\u{00FC}",
        "yacute": "\u{00FD}", "yuml": "\u{00FF}", "Scaron": "\u{0160}", "scaron": "\u{0161}",
        "OElig": "\u{0152}", "oelig": "\u{0153}", "Yuml": "\u{0178}"
    ]

    /// Decodes named (`&quot;`) and numeric (`&#039;`, `&#x27;`) entities in a single pass.
    /// Unknown or malformed entities are left untouched.
    public static func decode(_ input: String) -> String {
        guard input.contains("&") else { return input }
        var output = ""
        output.reserveCapacity(input.count)
        var index = input.startIndex
        while index < input.endIndex {
            let character = input[index]
            if character == "&",
               let semicolon = input[index...].prefix(maxEntityLength).firstIndex(of: ";"),
               let decoded = decodeEntity(String(input[input.index(after: index)..<semicolon])) {
                output += decoded
                index = input.index(after: semicolon)
                continue
            }
            output.append(character)
            index = input.index(after: index)
        }
        return output
    }

    static func decodeEntity(_ entity: String) -> String? {
        guard entity.hasPrefix("#") else { return namedEntities[entity] }
        let body = entity.dropFirst()
        let value: UInt32?
        if let first = body.first, first == "x" || first == "X" {
            value = UInt32(body.dropFirst(), radix: 16)
        } else {
            value = UInt32(body, radix: 10)
        }
        guard let value, let scalar = Unicode.Scalar(value) else { return nil }
        return String(Character(scalar))
    }
}
