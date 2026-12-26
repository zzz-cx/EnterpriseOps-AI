package redact

import (
	"regexp"
	"strings"
)

const mask = "[REDACTED]"

var (
	secretPatterns = []*regexp.Regexp{
		// Private key blocks
		regexp.MustCompile(`(?s)-----BEGIN [A-Z0-9 ]*PRIVATE KEY-----.*?-----END [A-Z0-9 ]*PRIVATE KEY-----`),
		// Bearer / Basic auth headers
		regexp.MustCompile(`(?i)\b(Bearer|Basic)\s+[A-Za-z0-9\-._~+/]+=*`),
		// JWT tokens (header.payload.signature)
		regexp.MustCompile(`\beyJ[A-Za-z0-9_-]{8,}\.eyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\b`),
		// AWS / Aliyun / common AK prefixes
		regexp.MustCompile(`\b(AKIA|ASIA|LTAI)[0-9A-Za-z]{12,32}\b`),
		// OpenAI / SiliconFlow / GitHub / Slack style tokens
		regexp.MustCompile(`\b(sk-[A-Za-z0-9_-]{16,}|ghp_[A-Za-z0-9]{20,}|gho_[A-Za-z0-9]{20,}|xox[baprs]-[A-Za-z0-9-]{16,})\b`),
		// Key-value secrets in logs/configs: password=..., token: ..., api_key=..., secret=...
		regexp.MustCompile(`(?i)\b(password|passwd|pwd|secret|api[_-]?key|access[_-]?key|secret[_-]?key|private[_-]?key|auth[_-]?token|token)\s*([:=])\s*["']?([^\s"',;}{]+)["']?`),
		// Connection string credentials: scheme://user:pass@host
		regexp.MustCompile(`([a-zA-Z][a-zA-Z0-9+.-]*://[^:\s/@]+:)([^@\s/]+)(@)`),
	}

	sensitiveKeySubstrings = []string{
		"password", "passwd", "secret", "token", "api_key", "apikey",
		"access_key", "secret_key", "private_key", "authorization", "cookie",
	}

	errorLinePattern = regexp.MustCompile(`(?i)\b(error|err|fatal|panic|exception|traceback|oom|killed|failed|crash|timeout|refused|5\d\d)\b`)
)

// Text redacts sensitive credentials and tokens from free-form text.
func Text(in string) string {
	if in == "" {
		return in
	}
	out := in
	// Private key block
	out = secretPatterns[0].ReplaceAllString(out, mask)
	// Bearer / Basic
	out = secretPatterns[1].ReplaceAllString(out, "$1 "+mask)
	// JWT
	out = secretPatterns[2].ReplaceAllString(out, mask)
	// AK/SK prefixes
	out = secretPatterns[3].ReplaceAllString(out, mask)
	// API tokens
	out = secretPatterns[4].ReplaceAllString(out, mask)
	// Key=Value pairs
	out = secretPatterns[5].ReplaceAllString(out, "$1$2"+mask)
	// URL user:pass@
	out = secretPatterns[6].ReplaceAllString(out, "${1}"+mask+"${3}")
	return out
}

// Value recursively redacts strings and sensitive map keys in arbitrary JSON-like structures.
func Value(v any) any {
	switch t := v.(type) {
	case string:
		return Text(t)
	case map[string]any:
		out := make(map[string]any, len(t))
		for k, val := range t {
			if isSensitiveKey(k) {
				out[k] = mask
			} else {
				out[k] = Value(val)
			}
		}
		return out
	case []any:
		out := make([]any, len(t))
		for i, item := range t {
			out[i] = Value(item)
		}
		return out
	case []map[string]any:
		out := make([]map[string]any, len(t))
		for i, item := range t {
			if m, ok := Value(item).(map[string]any); ok {
				out[i] = m
			}
		}
		return out
	case []string:
		out := make([]string, len(t))
		for i, s := range t {
			out[i] = Text(s)
		}
		return out
	default:
		return v
	}
}

func isSensitiveKey(key string) bool {
	lk := strings.ToLower(key)
	for _, sub := range sensitiveKeySubstrings {
		if strings.Contains(lk, sub) {
			return true
		}
	}
	return false
}

// TrimResult holds bounded, redacted log output plus extracted error highlights.
type TrimResult struct {
	Logs           string   `json:"logs"`
	ErrorHighlights []string `json:"error_highlights"`
	TotalLines     int      `json:"total_lines"`
	Truncated      bool     `json:"truncated"`
}

// TrimLogs redacts secrets, extracts high-signal error lines, and bounds tail size
// to prevent LLM context explosion.
func TrimLogs(raw string, maxLines, maxBytes int) TrimResult {
	if maxLines <= 0 {
		maxLines = 120
	}
	if maxBytes <= 0 {
		maxBytes = 16 * 1024
	}
	cleaned := Text(raw)
	lines := strings.Split(strings.TrimRight(cleaned, "\n"), "\n")
	if len(lines) == 1 && lines[0] == "" {
		return TrimResult{}
	}
	total := len(lines)

	var highlights []string
	for _, line := range lines {
		if errorLinePattern.MatchString(line) {
			highlights = append(highlights, truncateLine(line, 400))
			if len(highlights) >= 30 {
				break
			}
		}
	}

	truncated := false
	tail := lines
	if len(tail) > maxLines {
		tail = tail[len(tail)-maxLines:]
		truncated = true
	}

	joined := strings.Join(tail, "\n")
	if len(joined) > maxBytes {
		joined = joined[len(joined)-maxBytes:]
		if idx := strings.IndexByte(joined, '\n'); idx >= 0 && idx+1 < len(joined) {
			joined = joined[idx+1:]
		}
		truncated = true
	}

	return TrimResult{
		Logs:            joined,
		ErrorHighlights: highlights,
		TotalLines:      total,
		Truncated:       truncated,
	}
}

func truncateLine(s string, maxLen int) string {
	if len(s) <= maxLen {
		return s
	}
	return s[:maxLen] + "...(truncated)"
}
